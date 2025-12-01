# Chat Service Dockerfile with isolated dependencies
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy only chat service requirements first (for caching)
COPY services/chat/requirements.txt /app/services/chat/requirements.txt

# Install chat-specific dependencies
RUN pip install --no-cache-dir -r /app/services/chat/requirements.txt

# Copy necessary code
COPY config.py /app/
COPY services/__init__.py /app/services/
COPY services/chat/ /app/services/chat/

# Set environment variables
ENV PYTHONPATH=/app
ENV CHAT_HOST=0.0.0.0
ENV CHAT_PORT=8004

# Expose port
EXPOSE 8004

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
  CMD python -c "import requests; requests.get('http://localhost:8004/api/v1/health')"

# Run the service
CMD ["python", "-m", "services.chat.main"]
