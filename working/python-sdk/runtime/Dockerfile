# Use Python 3.11 slim base image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY runtime/requirements.in .
RUN pip install --no-cache-dir -r requirements.in

# Copy the main application
COPY runtime/main.py .

# Copy the tester directory with GCS helpers
COPY tester/ /app/tester/

# Create non-root user for security
RUN useradd -m -u 1000 sandbox && \
    chown -R 1000:1000 /app

# Switch to non-root user
USER 1000

# Expose the port
EXPOSE 8888

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8888/ || exit 1

# Run the application
CMD ["python3", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8888"]
