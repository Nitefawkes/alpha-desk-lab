# Platform End-to-End Evaluation

Evaluate the Alpha Desk platform end to end, identify runtime failures, and fix them with log-backed evidence.

## Completed Tasks

- [x] Review project documentation and test expectations
- [x] Add runtime instrumentation for pipeline validation
- [x] Add docker build ignores to fix context errors
- [x] Expand dockerignore node_modules patterns
- [x] Fix indexer Dockerfile monorepo paths
- [x] Add zod dependency for indexer build
- [x] Avoid Redis host port conflicts for tests
- [x] Ensure compose cleanup before tests
- [x] Force no-cache Docker build to avoid stale layers (log evidence: dist/indexer.js missing)
- [x] Add missing REDIS_STREAM_KEY variable to test

## In Progress Tasks

- [ ] Verify indexer container starts correctly after no-cache rebuild

## Future Tasks

- [ ] Fix confirmed issues with log proof
- [ ] Verify fixes with post-fix logs
- [ ] Remove debug instrumentation after confirmation
- [ ] Update status and task docs with outcomes

## Implementation Plan

Instrument the backtesting pipeline (indexer → simulator → metrics API) and run integration tests to collect runtime evidence. Analyze logs against hypotheses, then implement targeted fixes and verify with post-fix logs before removing instrumentation.

### Relevant Files

- `services/indexer/src/indexer.ts` - Indexer ingestion flow and Redis writes
- `simulator/simulator.py` - Stream consumption and results CSV output
- `services/metrics-dashboard/src/lib/calculateMetrics.ts` - Metrics computation from CSV
- `services/metrics-dashboard/src/pages/api/metrics.ts` - Metrics API endpoint
- `tests/integration/test_pipeline.py` - Backtesting pipeline integration test
- `tests/integration/test_audit_pipeline.py` - Audit pipeline integration test
- `tests/integration/test_metrics_pushgateway.py` - Metrics/pushgateway integration test
- `docs/status.md` - Project status updates
