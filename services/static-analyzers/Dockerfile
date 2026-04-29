# --- stage: extract solc from official image
FROM ethereum/solc:stable AS solc

# --- stage: runtime
FROM python:3.9-slim

# 1. System deps for build tools
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      build-essential \
      python3-dev \
      python3-distutils \
      python3-setuptools \
      libssl-dev \
      libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# 2. Copy solc binary from solc stage
COPY --from=solc /usr/bin/solc /usr/bin/solc

# 3. Upgrade pip
RUN pip install --upgrade pip setuptools wheel

# 4. Slither CLI
RUN pip install --no-cache-dir slither-analyzer

# 5. Redis tools for local testing
RUN apt-get update && \
    apt-get install -y --no-install-recommends redis-tools && \
    rm -rf /var/lib/apt/lists/*

# 6. Copy analyzer code
WORKDIR /app/slither-mythril
COPY . .

# 7. Install Python requirements
RUN pip install --no-cache-dir -r requirements.txt

# 8. Entrypoint
CMD ["python3", "static_analyzers.py"] 