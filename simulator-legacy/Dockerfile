# Use an official Python runtime as a parent image
FROM python:3.10-slim

# Set environment variables for Python
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Set the working directory in the container
WORKDIR /app

# Copy requirements file and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy the simulator script into the container
COPY simulator.py .

# Default environment variables for the script (can be overridden by docker-compose)
ENV REDIS_URL="redis://redis:6379"
ENV REDIS_STREAM_KEY="historical-tx"
ENV OUTPUT_DIR="/results"
# Add any other environment variables your simulator.py might need as defaults
# e.g., WHALE_THRESHOLD_ETH=100 (if made configurable)
# e.g., RANDOM_TRADE_PROB=0.1 (if made configurable)

# Define the command to run the application
CMD ["python", "simulator.py"] 