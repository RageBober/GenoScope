#!/bin/bash
# BioForge Bioinformatics Tools Installation Script for WSL/Linux
# Run: bash scripts/install_tools.sh

set -e

echo "========================================"
echo "BioForge Tools Installation"
echo "========================================"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if running as root
if [[ $EUID -eq 0 ]]; then
   echo -e "${RED}Don't run as root. Script will use sudo when needed.${NC}"
   exit 1
fi

# Detect OS
if [ -f /etc/os-release ]; then
    . /etc/os-release
    OS=$ID
else
    echo -e "${RED}Cannot detect OS${NC}"
    exit 1
fi

echo -e "${GREEN}Detected OS: $OS${NC}"

# ─────────────────────────────────────────────────────────────────────────────
# Install system dependencies
# ─────────────────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}[1/7] Installing system dependencies...${NC}"

if [[ "$OS" == "ubuntu" || "$OS" == "debian" ]]; then
    sudo apt-get update
    sudo apt-get install -y \
        build-essential \
        wget \
        curl \
        git \
        zlib1g-dev \
        libbz2-dev \
        liblzma-dev \
        libcurl4-openssl-dev \
        libssl-dev \
        libncurses5-dev \
        autoconf \
        automake \
        cmake \
        python3 \
        python3-pip \
        openjdk-17-jre-headless \
        unzip
elif [[ "$OS" == "fedora" || "$OS" == "centos" || "$OS" == "rhel" ]]; then
    sudo dnf install -y \
        gcc gcc-c++ make \
        wget curl git \
        zlib-devel bzip2-devel xz-devel \
        libcurl-devel openssl-devel ncurses-devel \
        autoconf automake cmake \
        python3 python3-pip \
        java-17-openjdk-headless \
        unzip
fi

# Create local bin directory
mkdir -p ~/.local/bin
export PATH="$HOME/.local/bin:$PATH"

# ─────────────────────────────────────────────────────────────────────────────
# Install htslib (required for samtools/bcftools)
# ─────────────────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}[2/7] Installing htslib...${NC}"

HTSLIB_VERSION="1.21"
cd /tmp
wget -q https://github.com/samtools/htslib/releases/download/${HTSLIB_VERSION}/htslib-${HTSLIB_VERSION}.tar.bz2
tar -xjf htslib-${HTSLIB_VERSION}.tar.bz2
cd htslib-${HTSLIB_VERSION}
./configure --prefix=$HOME/.local
make -j$(nproc)
make install
cd /tmp && rm -rf htslib-*

echo -e "${GREEN}htslib ${HTSLIB_VERSION} installed${NC}"

# ─────────────────────────────────────────────────────────────────────────────
# Install samtools
# ─────────────────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}[3/7] Installing samtools...${NC}"

SAMTOOLS_VERSION="1.21"
cd /tmp
wget -q https://github.com/samtools/samtools/releases/download/${SAMTOOLS_VERSION}/samtools-${SAMTOOLS_VERSION}.tar.bz2
tar -xjf samtools-${SAMTOOLS_VERSION}.tar.bz2
cd samtools-${SAMTOOLS_VERSION}
./configure --prefix=$HOME/.local --with-htslib=$HOME/.local
make -j$(nproc)
make install
cd /tmp && rm -rf samtools-*

echo -e "${GREEN}samtools ${SAMTOOLS_VERSION} installed${NC}"

# ─────────────────────────────────────────────────────────────────────────────
# Install bcftools
# ─────────────────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}[4/7] Installing bcftools...${NC}"

BCFTOOLS_VERSION="1.21"
cd /tmp
wget -q https://github.com/samtools/bcftools/releases/download/${BCFTOOLS_VERSION}/bcftools-${BCFTOOLS_VERSION}.tar.bz2
tar -xjf bcftools-${BCFTOOLS_VERSION}.tar.bz2
cd bcftools-${BCFTOOLS_VERSION}
./configure --prefix=$HOME/.local --with-htslib=$HOME/.local
make -j$(nproc)
make install
cd /tmp && rm -rf bcftools-*

echo -e "${GREEN}bcftools ${BCFTOOLS_VERSION} installed${NC}"

# ─────────────────────────────────────────────────────────────────────────────
# Install BWA-MEM2
# ─────────────────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}[5/7] Installing BWA-MEM2...${NC}"

BWA_MEM2_VERSION="2.2.1"
cd /tmp
wget -q https://github.com/bwa-mem2/bwa-mem2/releases/download/v${BWA_MEM2_VERSION}/bwa-mem2-${BWA_MEM2_VERSION}_x64-linux.tar.bz2
tar -xjf bwa-mem2-${BWA_MEM2_VERSION}_x64-linux.tar.bz2
cp bwa-mem2-${BWA_MEM2_VERSION}_x64-linux/bwa-mem2* $HOME/.local/bin/
rm -rf bwa-mem2-*

echo -e "${GREEN}BWA-MEM2 ${BWA_MEM2_VERSION} installed${NC}"

# ─────────────────────────────────────────────────────────────────────────────
# Install fastp
# ─────────────────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}[6/7] Installing fastp...${NC}"

FASTP_VERSION="0.23.4"
cd /tmp
wget -q http://opengene.org/fastp/fastp.${FASTP_VERSION} -O $HOME/.local/bin/fastp
chmod +x $HOME/.local/bin/fastp

echo -e "${GREEN}fastp ${FASTP_VERSION} installed${NC}"

# ─────────────────────────────────────────────────────────────────────────────
# Install GATK
# ─────────────────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}[7/7] Installing GATK...${NC}"

GATK_VERSION="4.6.1.0"
cd /tmp
wget -q https://github.com/broadinstitute/gatk/releases/download/${GATK_VERSION}/gatk-${GATK_VERSION}.zip
unzip -q gatk-${GATK_VERSION}.zip
mkdir -p $HOME/.local/opt
mv gatk-${GATK_VERSION} $HOME/.local/opt/gatk
ln -sf $HOME/.local/opt/gatk/gatk $HOME/.local/bin/gatk
rm gatk-${GATK_VERSION}.zip

echo -e "${GREEN}GATK ${GATK_VERSION} installed${NC}"

# ─────────────────────────────────────────────────────────────────────────────
# Setup PATH
# ─────────────────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}Setting up PATH...${NC}"

# Add to bashrc if not already there
if ! grep -q 'export PATH="$HOME/.local/bin:$PATH"' ~/.bashrc; then
    echo '' >> ~/.bashrc
    echo '# BioForge tools' >> ~/.bashrc
    echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
    echo 'export LD_LIBRARY_PATH="$HOME/.local/lib:$LD_LIBRARY_PATH"' >> ~/.bashrc
fi

# ─────────────────────────────────────────────────────────────────────────────
# Verify installation
# ─────────────────────────────────────────────────────────────────────────────
echo -e "\n${YELLOW}Verifying installation...${NC}"
echo "========================================"

export LD_LIBRARY_PATH="$HOME/.local/lib:$LD_LIBRARY_PATH"

echo -n "samtools: " && $HOME/.local/bin/samtools --version | head -1
echo -n "bcftools: " && $HOME/.local/bin/bcftools --version | head -1
echo -n "bwa-mem2: " && $HOME/.local/bin/bwa-mem2 version 2>&1 | head -1
echo -n "fastp: " && $HOME/.local/bin/fastp --version 2>&1
echo -n "gatk: " && $HOME/.local/bin/gatk --version 2>&1 | head -1
echo -n "tabix: " && $HOME/.local/bin/tabix --version 2>&1 | head -1

echo "========================================"
echo -e "${GREEN}Installation complete!${NC}"
echo ""
echo "Run 'source ~/.bashrc' or restart your terminal to use the tools."
echo ""
echo "To use from Windows, set this in .env:"
echo "  BIOFORGE_TOOLS_PATH=/home/\$(whoami)/.local/bin"
