FROM mythril/myth:latest
USER root

# Install system dependencies and Python Redis client
RUN apt-get update && \
    apt-get install -y --no-install-recommends python3-pip && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip3 install --no-cache-dir -r requirements.txt

# Copy analyzer code and contracts
WORKDIR /app
COPY contracts ./contracts
COPY mythril_analyzer.py ./

# Set environment variable for contracts directory inside the container
ENV CONTRACTS_DIR=/app/contracts

# Run the Mythril analyzer script
CMD ["python3", "mythril_analyzer.py"] 