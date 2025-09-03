# Streamlit Reconciliation App - Dockerfile
FROM python:3.12-slim

# Prevents Python from writing .pyc files and buffering STDOUT/ERR
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8501

# System deps (optional but useful)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first (better caching)
COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy app code
COPY . .

# Expose default Streamlit port
EXPOSE 8501

# Start Streamlit, binding to 0.0.0.0 and PORT provided by the platform
CMD ["streamlit", "run", "app.py", "--server.address", "0.0.0.0", "--server.port", "${PORT}"]
