# Alpha Desk Operations Runbook

## System Setup

### Development Environment Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/your-org/alpha-desk.git
   cd alpha-desk
   ```

2. Create and configure environment variables:
   ```bash
   cp .env.sample .env
   # Edit .env with your API keys, RPC URLs, and configuration
   ```

3. Start the development stack:
   ```bash
   cd infra
   docker compose up -d --build
   ```

4. Access the monitoring tools:
   - Redis Commander: http://localhost:8081
   - API Documentation: http://localhost:8000/docs

### Production Deployment

#### Kubernetes Deployment

1. Configure Kubernetes secrets:
   ```bash
   kubectl create namespace alpha-desk
   kubectl create secret generic alpha-desk-secrets --from-env-file=.env -n alpha-desk
   ```

2. Deploy the application:
   ```bash
   cd infra/k8s
   kubectl apply -f deployment.yaml
   ```

3. Verify the deployment:
   ```bash
   kubectl get pods -n alpha-desk
   kubectl logs -f deployment/ingest-api -n alpha-desk
   ```

## Operational Procedures

### Monitoring

#### Health Checks

- API Health: `curl https://your-api-domain.com/health`
- Redis Status: Use Redis Commander or `redis-cli ping`
- Service Logs: `kubectl logs -f deployment/[service-name] -n alpha-desk`

#### Key Performance Indicators

- **Alerts Processed**: Monitor Redis stream length (`alerts:stream`)
- **Trades Executed**: Count from `trade_result:*` keys
- **AI Confidence Scores**: Average from `classification:*` keys
- **Response Times**: Tracked in the API logs

### Alert Handling

#### System Alerts

| Alert | Severity | Action |
|-------|----------|--------|
| Service Down | Critical | Restart service and check logs |
| High API Latency | Warning | Check system resources and scaling |
| Redis Memory High | Warning | Consider scaling Redis or cleanup |
| Failed Trades > 3 | Critical | Pause trading system (see Kill Switch) |

#### Common Issues

1. **Ingest API Not Receiving Alerts**
   - Check Forta bot deployment status
   - Verify network connectivity
   - Check API logs for rate limiting or errors

2. **AI Ranker Classification Issues**
   - Check OpenAI API connectivity
   - Verify model access and rate limits
   - Review ML model performance metrics

3. **Rule Engine Not Generating Actions**
   - Check if rule conditions match current market
   - Verify Redis stream connectivity
   - Review rule configurations

4. **Action Layer Not Executing**
   - Check RPC connectivity
   - Verify gas price settings
   - Check wallet balances

### Routine Tasks

#### Daily

- Review trade performance report
- Check wallet balances
- Verify service health

#### Weekly

- Review all trading rules and thresholds
- Update price feeds and oracles
- Backup Redis data

#### Monthly

- Rotate API keys
- Review ML model performance
- Test disaster recovery procedures

### Key Rotation

#### API Keys

1. Generate new API keys in the respective platforms:
   - Alchemy, Forta, OpenAI, etc.

2. Update Kubernetes secrets:
   ```bash
   kubectl create secret generic alpha-desk-secrets --from-env-file=.env -n alpha-desk --dry-run=client -o yaml | kubectl apply -f -
   ```

3. Restart affected services:
   ```bash
   kubectl rollout restart deployment/ai-ranker -n alpha-desk
   ```

#### Wallet Keys

1. Create a new wallet and fund it with the necessary assets

2. Update the `PRIVATE_KEY` environment variable:
   ```bash
   kubectl edit secret alpha-desk-secrets -n alpha-desk
   # Base64 encode the new private key and update the value
   ```

3. Restart the action layer:
   ```bash
   kubectl rollout restart deployment/action-layer -n alpha-desk
   ```

### Kill Switch Procedure

#### Immediate System Shutdown

1. Execute the kill switch command:
   ```bash
   ./scripts/kill-switch.sh
   ```
   This script will:
   - Set `EXECUTE_ENABLED=false` in all services
   - Cancel any pending transactions where possible
   - Send emergency notification to admins

2. Alternatively, scale down action components manually:
   ```bash
   kubectl scale deployment/action-layer --replicas=0 -n alpha-desk
   kubectl scale deployment/rule-engine --replicas=0 -n alpha-desk
   ```

#### System Recovery

1. Investigate and resolve the issue that triggered the kill switch

2. Update configuration as needed

3. Re-enable execution mode:
   ```bash
   kubectl set env deployment/action-layer EXECUTE_ENABLED=true -n alpha-desk
   kubectl set env deployment/rule-engine EXECUTE_ENABLED=true -n alpha-desk
   ```

4. Scale up components:
   ```bash
   kubectl scale deployment/action-layer --replicas=1 -n alpha-desk
   kubectl scale deployment/rule-engine --replicas=1 -n alpha-desk
   ```

5. Verify recovery:
   ```bash
   kubectl logs -f deployment/action-layer -n alpha-desk
   ```

## Appendix

### Important Endpoints

- Ingest API: https://api.your-domain.com/
- Health Check: https://api.your-domain.com/health
- API Documentation: https://api.your-domain.com/docs

### Notifications Configuration

- Slack Channel: #alpha-desk-alerts
- Telegram Bot: @AlphaDeskBot

### Contact Information

- Primary On-Call: primary@example.com
- Secondary On-Call: secondary@example.com
- Emergency Contact: emergency@example.com

## Audit MVP (Security Analysis) Quickstart

To boot up and test the full audit pipeline locally, follow these steps:

```bash
cd infra
docker compose -f docker-compose.audit.yml up -d --build
```

Then verify:
- Health endpoint: `curl http://localhost:4000/health` returns `OK`
- Report UI: http://localhost:4000/report
- Prometheus UI: http://localhost:9090

For detailed instructions, refer to [AUDIT-QUICKSTART.md](./AUDIT-QUICKSTART.md)