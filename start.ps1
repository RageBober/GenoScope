# ============================================================================
# BioForge - Complete Setup and Launch Script
# ============================================================================
# This script handles full installation, configuration, and startup of BioForge
# Run with: .\start.ps1
# Options:
#   -SkipChecks    Skip dependency verification
#   -BackendOnly   Start only backend services
#   -FrontendOnly  Start only frontend
#   -Install       Only install dependencies, don't start
# ============================================================================

param(
    [switch]$SkipChecks,
    [switch]$BackendOnly,
    [switch]$FrontendOnly,
    [switch]$Install,
    [switch]$Help
)

$ErrorActionPreference = "Stop"
$ProjectRoot = $PSScriptRoot
$LogFile = Join-Path $ProjectRoot "logs\startup.log"

# ============================================================================
# CONFIGURATION
# ============================================================================

$Config = @{
    PythonMinVersion = "3.11"
    NodeMinVersion = "18.0"
    RequiredWSLDistro = "Ubuntu"
    BackendPort = 8001  # Changed from 8000 (often used by other services)
    FrontendPort = 3001  # Changed from 3000 (often used by Grafana, etc.)
    RedisPort = 6379
}

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

function Write-Step {
    param([string]$Message, [string]$Status = "INFO")
    $timestamp = Get-Date -Format "HH:mm:ss"
    $color = switch ($Status) {
        "OK"      { "Green" }
        "SKIP"    { "Yellow" }
        "FAIL"    { "Red" }
        "WARN"    { "DarkYellow" }
        "INFO"    { "Cyan" }
        default   { "White" }
    }
    $symbol = switch ($Status) {
        "OK"      { "[OK]" }
        "SKIP"    { "[SKIP]" }
        "FAIL"    { "[FAIL]" }
        "WARN"    { "[WARN]" }
        "INFO"    { "[..]" }
        default   { "[..]" }
    }
    Write-Host "$timestamp $symbol " -NoNewline -ForegroundColor $color
    Write-Host $Message
    
    # Log to file
    $logDir = Split-Path $LogFile -Parent
    if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }
    "$timestamp [$Status] $Message" | Out-File -Append -FilePath $LogFile
}

function Write-Header {
    param([string]$Title)
    Write-Host ""
    Write-Host ("=" * 60) -ForegroundColor Magenta
    Write-Host "  $Title" -ForegroundColor Magenta
    Write-Host ("=" * 60) -ForegroundColor Magenta
}

function Test-Command {
    param([string]$Command)
    $null = Get-Command $Command -ErrorAction SilentlyContinue
    return $?
}

function Test-PortInUse {
    param([int]$Port)
    $connection = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue
    return $null -ne $connection
}

function Stop-ProcessOnPort {
    param([int]$Port)
    $connections = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue
    foreach ($conn in $connections) {
        $process = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
        if ($process) {
            Write-Step "Stopping $($process.ProcessName) on port $Port" "WARN"
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        }
    }
}

function Wait-ForPort {
    param([int]$Port, [int]$TimeoutSeconds = 30)
    $elapsed = 0
    while ($elapsed -lt $TimeoutSeconds) {
        if (Test-PortInUse -Port $Port) { return $true }
        Start-Sleep -Seconds 1
        $elapsed++
    }
    return $false
}

# ============================================================================
# PHASE 1: SYSTEM REQUIREMENTS CHECK
# ============================================================================

function Test-SystemRequirements {
    Write-Header "Phase 1: System Requirements"
    $allPassed = $true
    
    # Check Windows version
    $osVersion = [System.Environment]::OSVersion.Version
    if ($osVersion.Major -ge 10) {
        Write-Step "Windows $($osVersion.Major).$($osVersion.Minor)" "OK"
    } else {
        Write-Step "Windows 10+ required (found $($osVersion.Major))" "FAIL"
        $allPassed = $false
    }
    
    # Check PowerShell version
    if ($PSVersionTable.PSVersion.Major -ge 5) {
        Write-Step "PowerShell $($PSVersionTable.PSVersion)" "OK"
    } else {
        Write-Step "PowerShell 5+ required" "FAIL"
        $allPassed = $false
    }
    
    # Check available memory
    $memory = Get-CimInstance Win32_ComputerSystem | Select-Object -ExpandProperty TotalPhysicalMemory
    $memoryGB = [math]::Round($memory / 1GB, 1)
    if ($memoryGB -ge 8) {
        Write-Step "RAM: ${memoryGB}GB" "OK"
    } else {
        Write-Step "RAM: ${memoryGB}GB (8GB+ recommended)" "WARN"
    }
    
    # Check available disk space
    $drive = Get-PSDrive -Name (Split-Path $ProjectRoot -Qualifier).TrimEnd(':')
    $freeGB = [math]::Round($drive.Free / 1GB, 1)
    if ($freeGB -ge 10) {
        Write-Step "Disk space: ${freeGB}GB free" "OK"
    } else {
        Write-Step "Disk space: ${freeGB}GB (10GB+ recommended)" "WARN"
    }
    
    return $allPassed
}

# ============================================================================
# PHASE 2: DEVELOPMENT TOOLS
# ============================================================================

function Install-DevelopmentTools {
    Write-Header "Phase 2: Development Tools"
    
    # --- Python ---
    if (Test-Command "python") {
        $pyVersion = (python --version 2>&1) -replace "Python ", ""
        $pyMajorMinor = ($pyVersion -split '\.')[0..1] -join '.'
        if ([version]$pyMajorMinor -ge [version]$Config.PythonMinVersion) {
            Write-Step "Python $pyVersion" "OK"
        } else {
            Write-Step "Python $pyVersion found, but $($Config.PythonMinVersion)+ required" "FAIL"
            return $false
        }
    } else {
        Write-Step "Python not found. Please install Python $($Config.PythonMinVersion)+" "FAIL"
        Write-Host "  Download: https://www.python.org/downloads/" -ForegroundColor Yellow
        return $false
    }
    
    # --- UV Package Manager ---
    if (Test-Command "uv") {
        $uvVersion = (uv --version 2>&1) -replace "uv ", ""
        Write-Step "uv $uvVersion" "OK"
    } else {
        Write-Step "Installing uv package manager..." "INFO"
        try {
            Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
            $env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"
            Write-Step "uv installed" "OK"
        } catch {
            Write-Step "Failed to install uv: $_" "FAIL"
            return $false
        }
    }
    
    # --- Node.js ---
    if (Test-Command "node") {
        $nodeVersion = (node --version) -replace "v", ""
        $nodeMajor = ($nodeVersion -split '\.')[0]
        if ([int]$nodeMajor -ge 18) {
            Write-Step "Node.js $nodeVersion" "OK"
        } else {
            Write-Step "Node.js $nodeVersion found, but 18+ required" "FAIL"
            return $false
        }
    } else {
        Write-Step "Node.js not found. Please install Node.js 18+" "FAIL"
        Write-Host "  Download: https://nodejs.org/" -ForegroundColor Yellow
        return $false
    }
    
    # --- Rust ---
    if (Test-Command "cargo") {
        $rustVersion = (rustc --version 2>&1) -replace "rustc ", "" -replace " \(.*", ""
        Write-Step "Rust $rustVersion" "OK"
    } else {
        Write-Step "Rust not found - Rust core will be skipped" "WARN"
    }
    
    # --- Git ---
    if (Test-Command "git") {
        $gitVersion = (git --version) -replace "git version ", ""
        Write-Step "Git $gitVersion" "OK"
    } else {
        Write-Step "Git not found" "WARN"
    }
    
    return $true
}

# ============================================================================
# PHASE 3: WSL AND BIOINFORMATICS TOOLS
# ============================================================================

function Install-WSLTools {
    Write-Header "Phase 3: WSL & Bioinformatics Tools"
    
    # Temporarily allow errors for WSL checks
    $ErrorActionPreference = "Continue"
    
    # Check WSL
    try {
        $wslTest = wsl -d Ubuntu -- echo "OK" 2>&1 | Out-String
        if ($wslTest -match "OK") {
            Write-Step "WSL2 Ubuntu" "OK"
        } else {
            Write-Step "WSL2 Ubuntu not found or not running" "FAIL"
            Write-Host "  Install with: wsl --install -d Ubuntu" -ForegroundColor Yellow
            $ErrorActionPreference = "Stop"
            return $false
        }
    } catch {
        Write-Step "WSL2 check failed: $_" "FAIL"
        $ErrorActionPreference = "Stop"
        return $false
    }
    
    # Check if Miniforge installed in WSL
    $condaCheck = wsl -d Ubuntu -- bash -c "test -f ~/miniforge3/bin/conda && echo exists" 2>&1 | Out-String
    if ($condaCheck -match "exists") {
        Write-Step "Miniforge (in WSL)" "OK"
    } else {
        Write-Step "Installing Miniforge in WSL..." "INFO"
        wsl -d Ubuntu -- bash -c "curl -L -O https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh && bash Miniforge3-Linux-x86_64.sh -b -p ~/miniforge3 && rm Miniforge3-Linux-x86_64.sh" 2>&1 | Out-Null
        Write-Step "Miniforge installed" "OK"
    }
    
    # Check bioinformatics tools
    $tools = @("bwa-mem2", "samtools", "bcftools", "fastp", "tabix")
    $missingTools = @()
    
    foreach ($tool in $tools) {
        $toolCheck = wsl -d Ubuntu -- bash -c "source ~/miniforge3/bin/activate && which $tool 2>/dev/null" 2>&1 | Out-String
        if ($toolCheck -match "/") {
            Write-Step "$tool" "OK"
        } else {
            $missingTools += $tool
        }
    }
    
    if ($missingTools.Count -gt 0) {
        Write-Step "Installing missing tools: $($missingTools -join ', ')..." "INFO"
        $toolList = $missingTools -join " "
        wsl -d Ubuntu -- bash -c "source ~/miniforge3/bin/activate && conda install -y -c bioconda -c conda-forge $toolList" 2>&1 | Out-Null
        Write-Step "Bioinformatics tools installed" "OK"
    }
    
    $ErrorActionPreference = "Stop"
    return $true
}

# ============================================================================
# PHASE 4: PYTHON DEPENDENCIES
# ============================================================================

function Install-PythonDependencies {
    Write-Header "Phase 4: Python Dependencies"
    
    Push-Location $ProjectRoot
    
    # Check if venv exists
    $venvPath = Join-Path $ProjectRoot ".venv"
    if (Test-Path $venvPath) {
        Write-Step "Virtual environment exists" "OK"
    } else {
        Write-Step "Creating virtual environment..." "INFO"
        uv venv
        Write-Step "Virtual environment created" "OK"
    }
    
    # Sync dependencies
    Write-Step "Syncing Python dependencies..." "INFO"
    $ErrorActionPreference = "Continue"
    $syncResult = & uv sync --all-extras 2>&1
    $ErrorActionPreference = "Stop"
    Write-Step "Python dependencies installed" "OK"
    
    # Check bioforge_core
    $coreCheck = uv run python -c "import bioforge_core; print(bioforge_core.__version__)" 2>&1 | Select-Object -Last 1
    if ($coreCheck -match "^\d+\.\d+") {
        Write-Step "bioforge_core $coreCheck" "OK"
    } else {
        if (Test-Command "cargo") {
            Write-Step "Building bioforge_core (Rust)..." "INFO"
            Push-Location (Join-Path $ProjectRoot "bioforge_core")
            uv run maturin develop --release 2>&1 | Out-Null
            Pop-Location
            Write-Step "bioforge_core built" "OK"
        } else {
            Write-Step "bioforge_core not available (Rust not installed)" "WARN"
        }
    }
    
    Pop-Location
    return $true
}

# ============================================================================
# PHASE 5: FRONTEND DEPENDENCIES
# ============================================================================

function Install-FrontendDependencies {
    Write-Header "Phase 5: Frontend Dependencies"
    
    $frontendPath = Join-Path $ProjectRoot "frontend"
    
    if (-not (Test-Path $frontendPath)) {
        Write-Step "Frontend directory not found" "WARN"
        return $true
    }
    
    Push-Location $frontendPath
    
    # Check node_modules
    $nodeModules = Join-Path $frontendPath "node_modules"
    if (Test-Path $nodeModules) {
        $packageJson = Get-Content (Join-Path $frontendPath "package.json") | ConvertFrom-Json
        Write-Step "node_modules exists ($($packageJson.name))" "OK"
    } else {
        Write-Step "Installing npm dependencies..." "INFO"
        npm install 2>&1 | Out-Null
        Write-Step "npm dependencies installed" "OK"
    }
    
    Pop-Location
    return $true
}

# ============================================================================
# PHASE 6: DATABASE & SERVICES
# ============================================================================

function Start-Services {
    Write-Header "Phase 6: Database & Services"
    
    # --- Redis ---
    if (Test-PortInUse -Port $Config.RedisPort) {
        Write-Step "Redis already running on port $($Config.RedisPort)" "OK"
    } else {
        # Try to start Redis via WSL
        Write-Step "Starting Redis via WSL..." "INFO"
        $ErrorActionPreference = "Continue"
        $redisCheck = wsl -d Ubuntu -- bash -c "which redis-server 2>/dev/null" 2>&1 | Out-String
        if ($redisCheck -match "redis-server") {
            Start-Process wsl -ArgumentList "-d", "Ubuntu", "--", "redis-server", "--daemonize", "yes" -WindowStyle Hidden
            Start-Sleep -Seconds 2
            if (Test-PortInUse -Port $Config.RedisPort) {
                Write-Step "Redis started" "OK"
            } else {
                Write-Step "Redis failed to start" "WARN"
            }
        } else {
            Write-Step "Redis not installed in WSL. Installing..." "INFO"
            wsl -d Ubuntu -- bash -c "sudo apt-get update && sudo apt-get install -y redis-server" 2>&1 | Out-Null
            Start-Process wsl -ArgumentList "-d", "Ubuntu", "--", "redis-server", "--daemonize", "yes" -WindowStyle Hidden
            Start-Sleep -Seconds 2
            Write-Step "Redis installed and started" "OK"
        }
        $ErrorActionPreference = "Stop"
    }
    
    # --- Database: PostgreSQL ---
    # Check if PostgreSQL is running
    $pgPort = 5432
    if (Test-PortInUse -Port $pgPort) {
        Write-Step "PostgreSQL running on port $pgPort" "OK"
    } else {
        # Try to start via WSL
        $ErrorActionPreference = "Continue"
        $pgCheck = wsl -d Ubuntu -- bash -c "which psql 2>/dev/null" 2>&1 | Out-String
        if ($pgCheck -match "psql") {
            Write-Step "Starting PostgreSQL via WSL..." "INFO"
            wsl -d Ubuntu -- bash -c "sudo service postgresql start" 2>&1 | Out-Null
            Start-Sleep -Seconds 2
            if (Test-PortInUse -Port $pgPort) {
                Write-Step "PostgreSQL started" "OK"
            } else {
                Write-Step "PostgreSQL not running - install or start manually" "WARN"
                Write-Host "  WSL: sudo apt install postgresql && sudo service postgresql start" -ForegroundColor Yellow
                Write-Host "  Or use Docker: docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=bioforge postgres" -ForegroundColor Yellow
            }
        } else {
            Write-Step "PostgreSQL not installed" "WARN"
            Write-Host "  Install in WSL: sudo apt install postgresql" -ForegroundColor Yellow
            Write-Host "  Or use Docker: docker-compose up -d postgres" -ForegroundColor Yellow
        }
        $ErrorActionPreference = "Stop"
    }
    
    # Ensure data directories exist
    $dataDir = Join-Path -Path $ProjectRoot -ChildPath "data"
    if (-not (Test-Path $dataDir)) {
        New-Item -ItemType Directory -Path $dataDir -Force | Out-Null
        Write-Step "Created data directory" "INFO"
    }
    
    return $true
}

# ============================================================================
# PHASE 7: START APPLICATION
# ============================================================================

function Start-Backend {
    Write-Header "Phase 7: Backend Server"
    
    if (Test-PortInUse -Port $Config.BackendPort) {
        Write-Step "Backend already running on port $($Config.BackendPort)" "SKIP"
        return $true
    }
    
    Push-Location $ProjectRoot
    
    Write-Step "Starting FastAPI backend on port $($Config.BackendPort)..." "INFO"
    
    # Start in new window
    $startScript = @"
cd "$ProjectRoot"
.\.venv\Scripts\Activate.ps1
uvicorn bioforge.api.app:app --host 0.0.0.0 --port $($Config.BackendPort) --reload
"@
    
    $encodedScript = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($startScript))
    Start-Process powershell -ArgumentList "-NoExit", "-EncodedCommand", $encodedScript
    
    # Wait for backend to start
    if (Wait-ForPort -Port $Config.BackendPort -TimeoutSeconds 30) {
        Write-Step "Backend running at http://localhost:$($Config.BackendPort)" "OK"
        Write-Step "API docs at http://localhost:$($Config.BackendPort)/docs" "INFO"
    } else {
        Write-Step "Backend failed to start within 30 seconds" "FAIL"
        return $false
    }
    
    Pop-Location
    return $true
}

function Start-Frontend {
    Write-Header "Phase 8: Frontend Server"
    
    $frontendPath = Join-Path $ProjectRoot "frontend"
    
    if (-not (Test-Path $frontendPath)) {
        Write-Step "Frontend directory not found" "SKIP"
        return $true
    }
    
    if (Test-PortInUse -Port $Config.FrontendPort) {
        Write-Step "Frontend already running on port $($Config.FrontendPort)" "SKIP"
        return $true
    }
    
    Write-Step "Starting React frontend on port $($Config.FrontendPort)..." "INFO"
    
    $startScript = @"
cd "$frontendPath"
`$env:PORT = "$($Config.FrontendPort)"
`$env:REACT_APP_API_URL = "http://localhost:$($Config.BackendPort)/api/v1"
npm start
"@
    
    $encodedScript = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($startScript))
    Start-Process powershell -ArgumentList "-NoExit", "-EncodedCommand", $encodedScript
    
    # Wait for frontend to start
    if (Wait-ForPort -Port $Config.FrontendPort -TimeoutSeconds 60) {
        Write-Step "Frontend running at http://localhost:$($Config.FrontendPort)" "OK"
    } else {
        Write-Step "Frontend may take longer to compile..." "WARN"
    }
    
    return $true
}

function Start-Worker {
    Write-Step "Starting ARQ worker..." "INFO"
    
    $startScript = @"
cd "$ProjectRoot"
.\.venv\Scripts\Activate.ps1
python -m bioforge.workers.main
"@
    
    $encodedScript = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($startScript))
    Start-Process powershell -ArgumentList "-NoExit", "-EncodedCommand", $encodedScript
    
    Write-Step "ARQ worker started" "OK"
}

# ============================================================================
# MAIN EXECUTION
# ============================================================================

function Show-Help {
    Write-Host @"

BioForge Startup Script
=======================

Usage: .\start.ps1 [options]

Options:
  -Help          Show this help message
  -SkipChecks    Skip dependency verification
  -BackendOnly   Start only backend services
  -FrontendOnly  Start only frontend
  -Install       Only install dependencies, do not start services

Examples:
  .\start.ps1                    # Full setup and start
  .\start.ps1 -Install           # Only install dependencies
  .\start.ps1 -BackendOnly       # Start only API server
  .\start.ps1 -SkipChecks        # Quick start (skip checks)

"@
}

function Show-Summary {
    Write-Host ""
    Write-Host ("=" * 60) -ForegroundColor Green
    Write-Host "  BioForge is running!" -ForegroundColor Green
    Write-Host ("=" * 60) -ForegroundColor Green
    Write-Host ""
    Write-Host "  Frontend:  " -NoNewline; Write-Host "http://localhost:$($Config.FrontendPort)" -ForegroundColor Cyan
    Write-Host "  Backend:   " -NoNewline; Write-Host "http://localhost:$($Config.BackendPort)" -ForegroundColor Cyan
    Write-Host "  API Docs:  " -NoNewline; Write-Host "http://localhost:$($Config.BackendPort)/docs" -ForegroundColor Cyan
    Write-Host "  Health:    " -NoNewline; Write-Host "http://localhost:$($Config.BackendPort)/health/ready" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  Press Ctrl+C in terminal windows to stop services" -ForegroundColor Yellow
    Write-Host ""
}

# --- Entry Point ---

if ($Help) {
    Show-Help
    exit 0
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "                                                            " -ForegroundColor Cyan
Write-Host "    BIOFORGE - Genomic Analysis Platform v0.1.0             " -ForegroundColor Cyan
Write-Host "                                                            " -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

$startTime = Get-Date

try {
    if (-not $SkipChecks) {
        # Phase 1: System requirements
        if (-not (Test-SystemRequirements)) {
            Write-Host "System requirements not met. Exiting." -ForegroundColor Red
            exit 1
        }
        
        # Phase 2: Development tools
        if (-not (Install-DevelopmentTools)) {
            Write-Host "Development tools setup failed. Exiting." -ForegroundColor Red
            exit 1
        }
        
        # Phase 3: WSL and bioinformatics tools
        Install-WSLTools | Out-Null
        
        # Phase 4: Python dependencies
        if (-not (Install-PythonDependencies)) {
            Write-Host "Python setup failed. Exiting." -ForegroundColor Red
            exit 1
        }
        
        # Phase 5: Frontend dependencies
        if (-not $BackendOnly) {
            Install-FrontendDependencies | Out-Null
        }
    }
    
    if ($Install) {
        Write-Host ""
        Write-Host "Installation complete! Run .\start.ps1 to start services." -ForegroundColor Green
        exit 0
    }
    
    # Phase 6: Start services
    Start-Services | Out-Null
    
    # Phase 7: Start backend
    if (-not $FrontendOnly) {
        if (-not (Start-Backend)) {
            Write-Host "Backend startup failed. Check logs." -ForegroundColor Red
            exit 1
        }
        Start-Worker
    }
    
    # Phase 8: Start frontend
    if (-not $BackendOnly) {
        Start-Frontend | Out-Null
    }
    
    $elapsed = (Get-Date) - $startTime
    Write-Host ""
    Write-Step "Total startup time: $([math]::Round($elapsed.TotalSeconds, 1))s" "INFO"
    
    Show-Summary
    
} catch {
    Write-Host ""
    Write-Host "Error: $_" -ForegroundColor Red
    Write-Host $_.ScriptStackTrace -ForegroundColor DarkRed
    exit 1
}
