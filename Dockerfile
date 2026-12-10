
FROM python:3.11-slim

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Copy dependency files and README
COPY pyproject.toml uv.lock README.md ./

# Install dependencies
RUN uv sync --frozen --no-dev --no-install-project

# Copy application source
COPY src/ ./src/

# Install the application
RUN uv sync --frozen --no-dev

# Activate virtual environment
ENV PATH="/app/.venv/bin:$PATH"

# Application port
EXPOSE 8000

# Start FastAPI
CMD ["uvicorn", "capstone.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
