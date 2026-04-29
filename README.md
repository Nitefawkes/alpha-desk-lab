# Alpha Desk Lab

**Off-trading-floor research and validation lab for the Alpha Desk trading platform.**

A spinout from `alpha-desk` (audit-fork @ 2026-04-29) that contains the security-analysis and backtest research lines, separated from the live trading platform that now lives on [`alpha-desk@main`](https://github.com/Nitefawkes/alpha-desk).

The trading platform consumes capabilities from this lab via MCP tool wrappers (TBD — see "Integration with alpha-desk" below).

---

## What lives here

Two coherent product lines, fused in one repo because they share infrastructure (Redis queues, container patterns, integration test harness).

### Security-analysis line

| Service | Purpose |
|---|---|
| `services/mythril-analyzer/` | Mythril symbolic execution — finds reentrancy, integer overflow, etc. |
| `services/static-analyzers/` | Slither static analysis — fast complementary scan |
| `services/parallel-analyzer/` | Redis-queue dispatcher + workers + aggregator (productionizes the above) |
| `services/analyzer-examples/` | Test fixtures and demo contracts |

Use case: scan a token's contract before the trading platform allows a buy. Feeds into the platform's Risk Sentinel persona.

### Backtest research line

| Service | Purpose |
|---|---|
| `services/indexer/` | TypeScript blockchain indexer; populates Redis with historical transactions |
| `services/simulator/` | Trade strategy backtester; consumes indexer output, produces P&L CSVs |
| `simulator-legacy/` | Earlier env-var-config simulator variant; preserved during in-progress refactor |
| `services/metrics-dashboard/` | Next.js results UI for backtest runs |
| `services/report-service/` | Formal report generation from backtest outputs |
| `services/ai-explainer/` | LLM wrapper that turns analysis findings + backtest results into human-readable narratives |

Use case: validate trading strategies against historical data before live deployment. Feeds into the platform's CURATOR persona and any future learning loop.

---

## Status

This is a **fresh spinout** as of 2026-04-29. Current state:

- ✅ All audit-fork services preserved on `audit-fork-2026-04-29` branch in the alpha-desk repo
- ✅ Code copied here cleanly (no `node_modules`, no `.next`, no `__pycache__`)
- 🟡 `docker-compose.yml` for end-to-end lab orchestration: TODO (the alpha-desk compose at the time of fork mixed lab + trading services)
- 🟡 Simulator deduplication: top-level `simulator-legacy/` and `services/simulator/` are different variants; pick one or merge after review
- 🟡 May-2025 docs (`ARCHITECTURE.md`, `RUNBOOK.md`, `REGULATORY.md`, `AUDIT-QUICKSTART.md`) are historical artifacts; see `ARCHITECTURE-CURRENT.md` for the actual current shape
- ❌ MCP tool wrappers in `alpha-desk@main` so the trading platform can call lab capabilities: pending Phase 5 (separate spec)

---

## Integration with `alpha-desk` (Phase 5 — pending design)

The trading platform consumes lab capabilities via MCP tool wrappers added to `alpha-desk/services/mcp-tools/tools.py`. Initial proposed tools:

| MCP tool | Calls into lab service | Used by |
|---|---|---|
| `lab.scan_contract(token_address, chain_id)` | parallel-analyzer (mythril + slither) | Risk Sentinel persona |
| `lab.backtest_strategy(strategy_spec)` | simulator + indexer | CURATOR persona, learning loop |
| `lab.explain_findings(findings)` | ai-explainer | Risk Sentinel — narrative for audit trail |

This is **Phase 5** of the GAP-19 reconciliation arc. It needs its own brainstorm + design + implementation spec; not yet started.

---

## Origin and provenance

This repo is a clean snapshot of the audit-tooling and backtest-research work that diverged from `alpha-desk@main` during a 3-month parallel-development gap (Jan 2026 — Apr 2026). During that gap, `alpha-desk@main` evolved into the multi-persona trading platform; the work here was developed locally and never merged.

**Recoverable history:** the full git history of this snapshot (with all 39 file changes / 12,652 lines that were uncommitted at the time of fork) is preserved on the `audit-fork-2026-04-29` branch in the source [`alpha-desk` repository](https://github.com/Nitefawkes/alpha-desk).

---

## Quick reference: services and their entry points

```
services/
├── mythril-analyzer/      mythril_analyzer.py     (CLI wrapper)
├── static-analyzers/      static_analyzers.py     (Slither wrapper)
├── parallel-analyzer/     dispatcher.py + worker.py + aggregator.py
├── ai-explainer/          ai_explainer.py
├── indexer/               src/indexer.ts (TypeScript, Node)
├── simulator/             simulator.py
├── metrics-dashboard/     src/ (Next.js)
├── report-service/        report_service.py
└── analyzer-examples/     worker.py
simulator-legacy/          simulator.py + Dockerfile (older variant)
tests/integration/         pytest harness — backtest + audit pipeline integration tests
infra/k8s/                 parallel-analyzer.yaml (k8s manifest)
docs/                      design docs and historical artifacts
```

---

*This README is the source of truth for the lab as of 2026-04-29. Update as services land or get retired.*
