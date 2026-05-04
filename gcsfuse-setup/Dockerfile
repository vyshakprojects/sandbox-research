# Use Python 3.11 slim base image
FROM python:3.11-slim

# Install gcsfuse and dependencies
RUN apt-get update && apt-get install -y \
    curl \
    ca-certificates \
    && \
    # Install gcsfuse
    curl -L https://github.com/GoogleCloudPlatform/gcsfuse/releases/latest/download/gcsfuse-linux-amd64 \
    -o /usr/local/bin/gcsfuse && \
    chmod +x /usr/local/bin/gcsfuse && \
    # Clean up
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the main application
COPY main.py .

# Create non-root user for security
RUN useradd -m -u 1000 sandbox && \
    chown -R 1000:1000 /app

# Create mount directories
RUN mkdir -p /mnt/gcs && chown 1000:1000 /mnt/gcs

# Switch to non-root user
USER 1000

# Expose the port
EXPOSE 8888

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8888/ || exit 1

# Run the application
CMD ["python3", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8888"]
