# BioForge Bioinformatics Tools Docker Image
# Contains all required tools for genomics pipeline

FROM ubuntu:22.04

LABEL maintainer="BioForge Team"
LABEL description="Bioinformatics tools for BioForge genomics platform"

# Prevent interactive prompts
ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=UTC

# Install system dependencies
RUN apt-get update && apt-get install -y \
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
    && rm -rf /var/lib/apt/lists/*

# Create tools directory
WORKDIR /tools

# ─────────────────────────────────────────────────────────────────────────────
# HTSLIB (required for samtools/bcftools)
# ─────────────────────────────────────────────────────────────────────────────
ARG HTSLIB_VERSION=1.21
RUN wget https://github.com/samtools/htslib/releases/download/${HTSLIB_VERSION}/htslib-${HTSLIB_VERSION}.tar.bz2 && \
    tar -xjf htslib-${HTSLIB_VERSION}.tar.bz2 && \
    cd htslib-${HTSLIB_VERSION} && \
    ./configure --prefix=/usr/local && \
    make -j$(nproc) && \
    make install && \
    cd .. && rm -rf htslib-${HTSLIB_VERSION}*

# ─────────────────────────────────────────────────────────────────────────────
# SAMTOOLS
# ─────────────────────────────────────────────────────────────────────────────
ARG SAMTOOLS_VERSION=1.21
RUN wget https://github.com/samtools/samtools/releases/download/${SAMTOOLS_VERSION}/samtools-${SAMTOOLS_VERSION}.tar.bz2 && \
    tar -xjf samtools-${SAMTOOLS_VERSION}.tar.bz2 && \
    cd samtools-${SAMTOOLS_VERSION} && \
    ./configure --prefix=/usr/local && \
    make -j$(nproc) && \
    make install && \
    cd .. && rm -rf samtools-${SAMTOOLS_VERSION}*

# ─────────────────────────────────────────────────────────────────────────────
# BCFTOOLS
# ─────────────────────────────────────────────────────────────────────────────
ARG BCFTOOLS_VERSION=1.21
RUN wget https://github.com/samtools/bcftools/releases/download/${BCFTOOLS_VERSION}/bcftools-${BCFTOOLS_VERSION}.tar.bz2 && \
    tar -xjf bcftools-${BCFTOOLS_VERSION}.tar.bz2 && \
    cd bcftools-${BCFTOOLS_VERSION} && \
    ./configure --prefix=/usr/local && \
    make -j$(nproc) && \
    make install && \
    cd .. && rm -rf bcftools-${BCFTOOLS_VERSION}*

# ─────────────────────────────────────────────────────────────────────────────
# BWA-MEM2 (faster than BWA for modern CPUs)
# ─────────────────────────────────────────────────────────────────────────────
ARG BWA_MEM2_VERSION=2.2.1
RUN wget https://github.com/bwa-mem2/bwa-mem2/releases/download/v${BWA_MEM2_VERSION}/bwa-mem2-${BWA_MEM2_VERSION}_x64-linux.tar.bz2 && \
    tar -xjf bwa-mem2-${BWA_MEM2_VERSION}_x64-linux.tar.bz2 && \
    cp bwa-mem2-${BWA_MEM2_VERSION}_x64-linux/bwa-mem2* /usr/local/bin/ && \
    rm -rf bwa-mem2-*

# ─────────────────────────────────────────────────────────────────────────────
# BWA (fallback aligner)
# ─────────────────────────────────────────────────────────────────────────────
ARG BWA_VERSION=0.7.18
RUN wget https://github.com/lh3/bwa/releases/download/v${BWA_VERSION}/bwa-${BWA_VERSION}.tar.bz2 && \
    tar -xjf bwa-${BWA_VERSION}.tar.bz2 && \
    cd bwa-${BWA_VERSION} && \
    make -j$(nproc) && \
    cp bwa /usr/local/bin/ && \
    cd .. && rm -rf bwa-${BWA_VERSION}*

# ─────────────────────────────────────────────────────────────────────────────
# FASTP (FASTQ QC and preprocessing)
# ─────────────────────────────────────────────────────────────────────────────
ARG FASTP_VERSION=0.23.4
RUN wget http://opengene.org/fastp/fastp.${FASTP_VERSION} -O /usr/local/bin/fastp && \
    chmod +x /usr/local/bin/fastp

# ─────────────────────────────────────────────────────────────────────────────
# GATK (Genome Analysis Toolkit)
# ─────────────────────────────────────────────────────────────────────────────
ARG GATK_VERSION=4.6.1.0
RUN wget https://github.com/broadinstitute/gatk/releases/download/${GATK_VERSION}/gatk-${GATK_VERSION}.zip && \
    unzip gatk-${GATK_VERSION}.zip && \
    mv gatk-${GATK_VERSION} /opt/gatk && \
    ln -s /opt/gatk/gatk /usr/local/bin/gatk && \
    rm gatk-${GATK_VERSION}.zip

# ─────────────────────────────────────────────────────────────────────────────
# MINIMAP2 (for long reads)
# ─────────────────────────────────────────────────────────────────────────────
ARG MINIMAP2_VERSION=2.28
RUN wget https://github.com/lh3/minimap2/releases/download/v${MINIMAP2_VERSION}/minimap2-${MINIMAP2_VERSION}_x64-linux.tar.bz2 && \
    tar -xjf minimap2-${MINIMAP2_VERSION}_x64-linux.tar.bz2 && \
    cp minimap2-${MINIMAP2_VERSION}_x64-linux/minimap2 /usr/local/bin/ && \
    rm -rf minimap2-*

# ─────────────────────────────────────────────────────────────────────────────
# VEP dependencies (Ensembl Variant Effect Predictor)
# ─────────────────────────────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y \
    cpanminus \
    libdbi-perl \
    libdbd-mysql-perl \
    libarchive-zip-perl \
    libjson-perl \
    && rm -rf /var/lib/apt/lists/*

# Set library path
ENV LD_LIBRARY_PATH=/usr/local/lib:$LD_LIBRARY_PATH

# Verify installations
RUN echo "=== Installed Tools ===" && \
    samtools --version | head -1 && \
    bcftools --version | head -1 && \
    bwa-mem2 version 2>&1 | head -1 && \
    bwa 2>&1 | head -3 && \
    fastp --version 2>&1 && \
    gatk --version | head -2 && \
    minimap2 --version && \
    tabix --version 2>&1 | head -1 && \
    echo "=== All tools installed successfully ==="

# Working directory for analysis
WORKDIR /data

# Default command
CMD ["bash"]
