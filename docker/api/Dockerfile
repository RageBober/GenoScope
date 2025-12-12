# BioForge API Server Dockerfile
FROM python:3.12-slim

LABEL maintainer="BioForge Team"
LABEL description="BioForge API Server"

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    build-essential \
    libpq-dev \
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

# Build and install Rust core (requires Rust)
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
ENV PATH="/root/.cargo/bin:${PATH}"
RUN cd bioforge_core && pip install maturin && maturin develop --release

# Create data directories
RUN mkdir -p /data/uploads /data/results /data/references

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health/live || exit 1

# Run API server
CMD ["uvicorn", "bioforge.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
