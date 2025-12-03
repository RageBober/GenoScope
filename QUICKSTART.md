# BioForge Quick Start

## One-Command Launch

```powershell
.\start.ps1
```

This single command will:
1. ✅ Check system requirements (Windows 10+, RAM, disk)
2. ✅ Verify Python 3.11+, Node.js 18+, uv, Rust
3. ✅ Setup WSL2 with bioinformatics tools
4. ✅ Install Python dependencies via uv
5. ✅ Install frontend npm packages
6. ✅ Build Rust core (bioforge_core)
7. ✅ Start Redis
8. ✅ Start FastAPI backend (port 8000)
9. ✅ Start React frontend (port 3000)
10. ✅ Start ARQ worker for pipeline jobs

## Options

```powershell
# Full setup and start (default)
.\start.ps1

# Only install dependencies, don't start services
.\start.ps1 -Install

# Skip dependency checks (fast restart)
.\start.ps1 -SkipChecks

# Start only backend (API server)
.\start.ps1 -BackendOnly

# Start only frontend (React)
.\start.ps1 -FrontendOnly

# Show help
.\start.ps1 -Help
```

## URLs After Startup

| Service | URL |
|---------|-----|
| **Frontend** | http://localhost:3001 |
| **Backend API** | http://localhost:8000 |
| **API Documentation** | http://localhost:8000/docs |
| **Health Check** | http://localhost:8000/health/ready |

## Prerequisites

The script will check for these automatically:

- **Windows 10/11** with WSL2
- **Python 3.11+** ([download](https://www.python.org/downloads/))
- **Node.js 18+** ([download](https://nodejs.org/))
- **WSL2 Ubuntu** (`wsl --install -d Ubuntu`)
- **Rust** (optional, for 100x faster QC) ([download](https://rustup.rs/))

## Troubleshooting

### "Python not found"
Install Python from https://www.python.org/downloads/ and add to PATH.

### "Node.js not found"
Install Node.js from https://nodejs.org/ and restart terminal.

### "WSL2 Ubuntu not found"
Run in PowerShell as Administrator:
```powershell
wsl --install -d Ubuntu
```

### Port already in use
The script handles this automatically, but you can manually kill:
```powershell
# Find process on port
Get-NetTCPConnection -LocalPort 8000
# Kill by PID
Stop-Process -Id <PID>
```

### Backend won't start
Check logs:
```powershell
Get-Content .\logs\startup.log -Tail 50
```

## Manual Start (Alternative)

If you prefer manual control:

```powershell
# Terminal 1: Backend
cd C:\Users\Compic\Documents\BioForge_edit_branch
.\.venv\Scripts\Activate.ps1
uvicorn bioforge.api.main:app --reload

# Terminal 2: Worker
.\.venv\Scripts\Activate.ps1
python -m bioforge.workers.main

# Terminal 3: Frontend
cd frontend
$env:PORT = "3001"
npm start

# Terminal 4: Redis (in WSL)
wsl -d Ubuntu -- redis-server
```

## Project Structure

```
BioForge_edit_branch/
├── start.ps1           # ← Run this!
├── src/bioforge/       # Python backend
├── frontend/           # React frontend
├── bioforge_core/      # Rust library
├── data/               # Samples, references, database
├── docs/               # Documentation
└── logs/               # Startup logs
```
