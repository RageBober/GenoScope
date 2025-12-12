# BioForge Worker Dockerfile
FROM python:3.12-slim

LABEL maintainer="BioForge Team"
LABEL description="BioForge Pipeline Worker"

# Install system dependencies + Docker CLI for exec into tools container
RUN apt-get update && apt-get install -y \
    curl \
    build-essential \
    libpq-dev \
    docker.io \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast package management
RUN pip install uv

# Create app directory
WORKDIR /app

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install Python dependencies
RUN uv pip install --system -e ".[dev]"

# Copy application code
COPY src/ ./src/
COPY bioforge_core/ ./bioforge_core/

# Build and install Rust core
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
ENV PATH="/root/.cargo/bin:${PATH}"
RUN cd bioforge_core && pip install maturin && maturin develop --release

# Create data directories
RUN mkdir -p /data/uploads /data/results /data/references /data/temp

# Run ARQ worker
CMD ["python", "-m", "arq", "bioforge.workers.main.WorkerSettings"]
