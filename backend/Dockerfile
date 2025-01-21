# Build stage
FROM python:3.11.9-slim AS builder

# Install build dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    python3-dev \
    cmake \
    build-essential

# Create and activate virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install wheel first
RUN pip install --no-cache-dir wheel

# Copy requirements and install dependencies
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Final stage
FROM python:3.11.9-slim

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install runtime dependencies only
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libsm6 \
    libxext6 \
    libgl1-mesa-glx \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy application files
COPY setup.py .
COPY README.md .
COPY src ./src
COPY backend ./backend

# Create downloads directory
RUN mkdir -p backend/downloads

# Set environment variables
ENV PYTHONPATH=/app
ENV FLASK_APP=backend/app.py

# Install the package
RUN pip install -e .

# Expose port
EXPOSE 8888

# Run the application
CMD ["python", "backend/app.py"]