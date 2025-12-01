# BioForge Pipeline Tools Setup

## Bioinformatics Tools Status

Tools are installed in WSL2 Ubuntu via Miniforge/Bioconda:

| Tool | Version | Path |
|------|---------|------|
| bwa-mem2 | 2.2.1 | ~/miniforge3/bin/bwa-mem2 |
| samtools | 1.22.1 | ~/miniforge3/bin/samtools |
| bcftools | 1.22 | ~/miniforge3/bin/bcftools |
| fastp | 1.0.1 | ~/miniforge3/bin/fastp |
| tabix | 1.22.1 | ~/miniforge3/bin/tabix |

## Running the Pipeline

### Option 1: Run Worker in WSL (Recommended)

The bioinformatics tools are Linux binaries and work best in WSL.

```bash
# Open WSL terminal
wsl -d Ubuntu

# Navigate to project (Windows path auto-mounted)
cd /mnt/c/Users/Compic/Documents/BioForge_edit_branch

# Activate conda environment with tools
source ~/miniforge3/bin/activate

# Install Python dependencies
pip install -e .

# Start Redis (if not running)
redis-server --daemonize yes

# Run ARQ worker
python -m bioforge.workers.main
```

### Option 2: Docker Compose (Production)

```bash
docker-compose up -d
```

This starts:
- PostgreSQL database
- Redis queue
- BioForge API
- ARQ Worker (with all tools pre-installed)

### Option 3: Windows Batch Wrappers (Limited)

Batch files in `scripts/wsl-tools/` can call WSL tools from Windows,
but have limitations with complex arguments and file paths.

Add to PATH:
```powershell
$env:PATH += ";C:\Users\Compic\Documents\BioForge_edit_branch\scripts\wsl-tools"
```

## File Path Conversion

When running from Windows but processing in WSL:
- Windows: `C:\Users\Compic\data\sample.fastq`
- WSL: `/mnt/c/Users/Compic/data/sample.fastq`

The pipeline should auto-convert paths when `platform.system() == 'Windows'`.

## Verifying Installation

```bash
# In WSL
source ~/miniforge3/bin/activate
bwa-mem2 version
samtools --version
bcftools --version
fastp --version
```

## Installing Additional Tools

```bash
# GATK (large download ~500MB)
conda install -c bioconda gatk4

# DeepVariant (requires Docker or Singularity)
# See: https://github.com/google/deepvariant

# VEP for annotation
conda install -c bioconda ensembl-vep
```
