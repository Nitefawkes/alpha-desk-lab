FROM python:3.9-slim

# Set working directory
WORKDIR /app

# Install system dependencies including build tools
RUN apt-get update && \
    apt-get install -y --no-install-recommends build-essential && \
    rm -rf /var/lib/apt/lists/*

# Upgrade pip and setuptools
RUN pip install --upgrade pip setuptools

# Copy requirements file
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Install Slither separately to potentially avoid dependency conflicts
RUN pip install --no-cache-dir slither-analyzer

# Copy service code
COPY . .

# Command to run the service
CMD ["python", "parallel_analyzer.py"] 