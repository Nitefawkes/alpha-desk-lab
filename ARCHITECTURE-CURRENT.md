# Alpha Desk Lab — Architecture (Current State, 2026-04-29)

> Replaces the May 2025 `docs/ARCHITECTURE.md`, which describes a much earlier monolithic structure. That doc is preserved as a historical artifact.

---

## Two product lines, one shared substrate

```
┌────────────────── ALPHA DESK LAB ──────────────────────┐
│                                                         │
│  ┌──── SECURITY-ANALYSIS LINE ───┐                      │
│  │                               │                      │
│  │  parallel-analyzer            │                      │
│  │   ├─ dispatcher  (Redis push) │                      │
│  │   ├─ workers                  │                      │
│  │   │   ├─ mythril worker       │ ←─ services/mythril-analyzer  (raw CLI)
│  │   │   └─ slither worker       │ ←─ services/static-analyzers  (raw CLI)
│  │   └─ aggregator (Redis pull)  │                      │
│  │           │                   │                      │
│  │           ▼                   │                      │
│  │     analysis_results          │                      │
│  │     (Redis hash)              │                      │
│  └───────────┬───────────────────┘                      │
│              │ shared Redis instance                    │
│  ┌───────────┴───────────────────┐                      │
│  │                               │                      │
│  │  BACKTEST RESEARCH LINE       │                      │
│  │                               │                      │
│  │  indexer                      │ ←─ ingests historical chain data
│  │    └─> historical-tx stream   │                      │
│  │              │                │                      │
│  │              ▼                │                      │
│  │        simulator              │ ←─ replays strategies, emits CSVs
│  │              │                │                      │
│  │              ▼                │                      │
│  │     metrics-dashboard         │ ←─ Next.js UI for results
│  │                               │                      │
│  │     report-service            │ ←─ formal report generation
│  │     ai-explainer              │ ←─ LLM narratives over results/findings
│  └───────────────────────────────┘                      │
│                                                         │
└─────────────────────────────────────────────────────────┘
                        ▲
                        │ Phase 5 (TBD): MCP tool wrappers
                        │
              ┌─────────┴──────────┐
              │   ALPHA DESK       │ ← consumes lab capabilities
              │   (origin/main)    │   on demand for trading decisions
              └────────────────────┘
```

Both lines share a single Redis instance for queues and result storage. Both produce results that can be exposed back to the trading platform via MCP tools (Phase 5).

---

## Why these two lines belong in one repo

They share:

- **Redis-as-queue idiom** — parallel-analyzer's `analysis_queue`/`priority_analysis_queue` and indexer's `historical-tx` stream both use Redis primitives the same way; one container compose stands them up.
- **Worker pattern** — both lines have container workers that pull from a queue, do bounded work, write results, retry on failure. Shared failure modes, shared metrics surfaces.
- **Integration-test harness** — `tests/integration/test_audit_pipeline.py` and `tests/integration/test_pipeline.py` both use the same compose-up + drive-traffic + assert-results pattern.
- **Operational sibling-hood** — both produce *artifacts the trading platform may consume*. They never make trading decisions themselves.

If they didn't share these, they'd be two repos. They do, so they share infrastructure.

---

## Service-by-service shape

### Security-analysis line

**parallel-analyzer** (`services/parallel-analyzer/`)

| File | Role |
|---|---|
| `dispatcher.py` | Receives "scan this contract" requests, enqueues to Redis (priority + standard queues) |
| `worker.py` | Pulls from queue; invokes either Mythril or Slither based on task metadata |
| `aggregator.py` | Pulls completed results, writes to durable hash for retrieval |
| `config.py` | Resource limits, queue keys, timeouts |

The full design is in `docs/PARALLEL-ANALYZER-DESIGN.md` (192 lines).

**mythril-analyzer** (`services/mythril-analyzer/`)
Standalone Mythril runner; wrapped by parallel-analyzer in production. Useful as a CLI for ad-hoc scans.

**static-analyzers** (`services/static-analyzers/`)
Standalone Slither runner; same relationship to parallel-analyzer.

**analyzer-examples** (`services/analyzer-examples/`)
Test fixtures; vulnerable contracts for analyzer regression testing.

### Backtest research line

**indexer** (`services/indexer/`, TypeScript)

| File | Role |
|---|---|
| `src/indexer.ts` | Main indexer loop; ingests transactions and emits to Redis stream |
| `src/redisService.ts` | Redis client + stream-write helpers |
| `src/schemas.ts` | Zod schemas for transaction validation |
| `src/interfaces.ts` | TypeScript types for ingest events |
| `src/indexer.spec.ts` | Unit tests |

Output: `historical-tx` Redis stream (consumable by simulator).

**simulator** (`services/simulator/`)
Reads `historical-tx` stream, runs configurable strategy, emits per-run CSV to `OUTPUT_DIR`. Supports strategy parameters via env vars (`WHALE_THRESHOLD_ETH`, `RANDOM_TRADE_PROB`, etc.).

**simulator-legacy** (`simulator-legacy/`, top-level)
Earlier env-var-config simulator; kept during in-progress refactor. **Deduplication decision pending** — these two should merge or one should be removed once differences are reviewed.

**metrics-dashboard** (`services/metrics-dashboard/`, Next.js)
Reads simulator CSV output, computes metrics (win rate, drawdown, Sharpe, etc.), serves a UI on `/api/metrics`.

**report-service** (`services/report-service/`)
Generates Markdown/PDF reports from backtest runs.

**ai-explainer** (`services/ai-explainer/`)
LLM wrapper. Two roles: (a) narrate analyzer findings into operator-readable explanations, (b) summarize backtest results.

---

## Bridge to alpha-desk (Phase 5, pending)

Lab capabilities surface to the trading platform via three proposed MCP tools, defined in `alpha-desk/services/mcp-tools/tools.py` (the trading platform's MCP tool registry):

```python
# Pseudocode — actual implementation pending Phase 5 spec

async def scan_contract(token_address: str, chain_id: int = 1) -> dict:
    """Run mythril + slither on a deployed token contract.
    Returns: {findings: [...], severity_max: str, safe_to_buy: bool}
    """
    # POST to parallel-analyzer dispatcher
    # Block-wait on result (with timeout)
    # Return aggregated findings

async def backtest_strategy(strategy_spec: dict) -> dict:
    """Run a strategy backtest against historical data.
    Returns: {pnl_usd: float, win_rate: float, max_drawdown: float, run_id: str}
    """
    # POST to simulator with strategy spec
    # Return summary metrics

async def explain_findings(findings: list, audience: str = "operator") -> str:
    """Turn raw analyzer findings into a narrative.
    Returns: human-readable string suitable for audit log.
    """
    # POST to ai-explainer
```

These tools become available to the relevant personas:
- `Risk Sentinel.allowed_tools += ["lab.scan_contract", "lab.explain_findings"]`
- `CURATOR.allowed_tools += ["lab.backtest_strategy"]`

The alpha-desk arming-policy primitive (sprite-dashboard's `arming_policy` table) gates these tools the same way it gates trading tools — operator-flippable, audit-logged.

---

## Open architectural questions

1. **Simulator dedup** — top-level `simulator-legacy/` vs `services/simulator/` need to converge.
2. **Indexer scope** — origin/main alpha-desk uses Forta + direct chain queries; do we need both? If yes, indexer's role becomes "deep historical replay only," distinct from Forta's "live alerting."
3. **AI Explainer vs persona LLMs** — origin/main personas already explain. Does the lab's ai-explainer become redundant, or does it specialize on analyzer-specific narrative (where personas lack domain depth)?
4. **MCP tool gating model** — is `lab.scan_contract` a single tool that runs both mythril + slither, or are they separate tools the persona composes? Latter is more flexible; former is simpler.
5. **Result caching** — parallel-analyzer scans are expensive (Mythril can take minutes). Does the lab maintain a contract-address→results cache that the trading platform reads first? Time-to-decision matters for trade execution.

These are explicitly **out of scope for Phase 2 (this spinout)** and **in scope for Phase 5 (MCP wiring spec)**.

---

*Last updated: 2026-04-29, at spinout from alpha-desk audit-fork-2026-04-29.*
