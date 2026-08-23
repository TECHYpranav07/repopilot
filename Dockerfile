# RepoPilot Minimal Dockerfile
FROM python:3.10-slim

# Install system dependencies (Git, Node.js/npm for GitHub MCP)
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    nodejs \
    npm \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python package dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

# Copy application source code
COPY src/ src/
COPY README.md .

EXPOSE 8000

ENV PYTHONUNBUFFERED=1 \
    API_PORT=8000 \
    API_HOST=0.0.0.0

CMD ["python", "-m", "uvicorn", "repopilot.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
