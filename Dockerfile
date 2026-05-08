# Multi-stage Docker build for Coding DeepAgent OS
# Build stage
FROM python:3.11-slim-bookworm AS builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir --upgrade pip setuptools wheel && \
    pip install --no-cache-dir hatchling && \
    pip install --no-cache-dir --no-deps . && \
    pip install --no-cache-dir \
    deepagents>=0.4.0 \
    langchain>=0.3.0 \
    langchain-openai>=0.3.0 \
    langgraph>=0.3.0 \
    python-dotenv>=1.0.0 \
    pyyaml>=6.0 \
    rich>=13.0.0 \
    pydantic>=2.0.0 \
    httpx>=0.27.0

# Runtime stage
FROM python:3.11-slim-bookworm AS runtime

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY src/ ./src/
COPY skills/ ./skills/
COPY pyproject.toml .

# Create non-root user
RUN useradd --create-home --shell /bin/bash agent && \
    chown -R agent:agent /app
USER agent

# Mount points
VOLUME ["/app/skills", "/app/agent_output"]

# Environment
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Entry point
ENTRYPOINT ["python", "-m", "agent_os.main"]
CMD ["--interactive"]
