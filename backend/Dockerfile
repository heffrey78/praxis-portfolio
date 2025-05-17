# Stage 1: Install dependencies
FROM python:3.11-slim as dependencies
WORKDIR /app

# Install system dependencies (if any package in requirements.txt needs them for compilation)
# Doing this in the dependency stage means it's also cached if requirements don't change.
RUN apt-get update && \
    apt-get install -y --no-install-recommends build-essential git && \
    rm -rf /var/lib/apt/lists/*

# Copy the locally generated requirements.txt file
COPY requirements.txt ./requirements.txt

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Stage 2: Final application image
FROM python:3.11-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# System dependencies like build-essential are often not needed in the final runtime image
# if all compilation happened in the 'dependencies' stage. 
# However, some packages might have runtime C dependencies, so for safety, 
# keeping a minimal set or re-evaluating what's truly needed can be done.
# For now, we'll omit re-installing build-essential here to keep the image slimmer.

# Copy installed packages from the 'dependencies' stage
# This ensures that the packages installed by pip in the first stage are available in the final stage.
COPY --from=dependencies /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
# Also copy executables that pip might place in /usr/local/bin (like uvicorn itself if not called via python -m)
COPY --from=dependencies /usr/local/bin /usr/local/bin

# Copy application code from the build context (./backend)
# This will include your src/ directory, pyproject.toml, pdm.lock etc.
# The key is that Python will find the packages installed in the common site-packages
# location from the base image, which was populated in the 'dependencies' stage.
COPY . .

# The CMD is specified in docker-compose.yml
