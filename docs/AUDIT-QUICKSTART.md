# Audit MVP Quickstart Guide

This quickstart guide will help you bootstrap and run the end-to-end Audit MVP (Static Analysis → AI Explanation → Report Service → UI) locally using Docker Compose.

## Prerequisites

- Git
- Docker & Docker Compose
- Make sure you have a valid `.env` at the repo root (copy from `.env.sample` and fill in OpenAI API key)

## 1. Clone the Repository

```bash
git clone https://github.com/your-org/alpha-desk.git
cd alpha-desk
```

## 2. Prepare Environment Variables

```bash
cp .env.sample .env
# Edit .env to add your OPENAI_API_KEY and other variables as needed
```

## 3. Start the Audit Pipeline

All audit-related services (Redis, Slither, Mythril, AI Explainer, Report Service, Sentinel UI, Pushgateway, Prometheus) are orchestrated via `docker-compose.audit.yml`.

```bash
cd infra
docker compose -f docker-compose.audit.yml up -d --build
```

The services will spin up and run analyses on sample contracts located in `data/contracts`.

## 4. Verify Health and Report

- **Health**: `curl http://localhost:4000/health` should return `OK`.
- **Report UI**: Visit http://localhost:4000/report to view the generated HTML audit report.

## 5. Check Metrics and Observability

- **Pushgateway Metrics**: `curl http://localhost:9091/metrics` should show Prometheus metrics from the analyzers.
- **Prometheus UI**: Visit http://localhost:9090 to query and explore metrics.

## 6. Run Smoke Tests

From the repo root, run:

```bash
pytest tests/integration/test_audit_pipeline.py tests/integration/test_metrics_pushgateway.py -q
```

## 7. Tear Down

To stop and remove containers:

```bash
docker compose -f docker-compose.audit.yml down
``` 