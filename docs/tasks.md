# Development Tasks

## Short-Term Roadmap (Sprint Focus: Backtesting & Core Enhancements)

1.  **Finalize and Test `Indexer` Service:**
    *   **Goal:** Ensure reliable ingestion of historical block data for all supported chains (ETH, ARB, BSC) into Redis.
    *   **Status:** To Do
    *   **Details:** Review `services/indexer/src/`, add comprehensive tests, and verify data integrity in `historical-tx` Redis stream.

2.  **Enhance `Simulator` with Basic Strategy Parameters:**
    *   **Goal:** Allow the `Simulator` to take simple strategy parameters (e.g., entry/exit thresholds for a specific metric) instead of just a "dummy strategy."
    *   **Status:** To Do
    *   **Details:** Modify the Python simulator in `services/simulator/` to accept configuration for a basic, configurable trading strategy.

3.  **Improve `Metrics Dashboard` Display:**
    *   **Goal:** Display more than just P&L; add key trading metrics (e.g., win rate, Sharpe ratio, max drawdown).
    *   **Status:** To Do
    *   **Details:** Update the Next.js app in `services/metrics-dashboard/src/` to calculate and display these additional metrics from the `baseline_pnl.csv`.

4.  **Implement Data Validation in `Ingest API`:**
    *   **Goal:** Ensure data coming from Forta bots (and potentially other sources) is clean and conforms to expected schemas before hitting Redis.
    *   **Status:** To Do
    *   **Details:** Add Pydantic models or similar validation to the `services/ingest-api/`.

5.  **Develop a Simple "Whale Watcher" Strategy in `Simulator`:**
    *   **Goal:** Implement a first real (but simple) strategy in the simulator based on the `whale_watcher` bot's likely output.
    *   **Status:** To Do
    *   **Details:** Create a new strategy module within the `services/simulator/` that reacts to large swap events from the (simulated) `historical-tx` stream.

6.  **Add Basic Logging to All Core Services:**
    *   **Goal:** Improve observability of the `ingest-api`, `ai-ranker`, `rule-engine`, and `action-layer`.
    *   **Status:** To Do
    *   **Details:** Integrate a simple, consistent logging framework (e.g., Python's `logging`, Node.js's `winston` or `pino`) into each service.

7.  **Integrate `flash_pool_hunter` Data into `Simulator`:**
    *   **Goal:** Begin simulating strategies based on new pool detection.
    *   **Status:** To Do
    *   **Details:** Adapt the `Indexer` (or a new historical data import script) to include data relevant to `flash_pool_hunter` (new pools, TVL changes) and update the `Simulator` to process this.

8.  **Create `docs/tasks.md` and `docs/status.md`:**
    *   **Goal:** Formalize task tracking and status reporting as per development rules.
    *   **Status:** Done (this task!)
    *   **Details:** These files are essential for project management.

9.  **Set up Basic CI Checks (Linting, Unit Tests):**
    *   **Goal:** Ensure code quality and prevent regressions early.
    *   **Status:** To Do
    *   **Details:** Review `infra/github-workflows/` and ensure workflows exist (or create them) to run linters and unit tests for Python and TypeScript components on PRs.

10. **Document Environment Variables for Core Services:**
    *   **Goal:** Make it easier for developers to set up and run individual services locally.
    *   **Status:** To Do
    *   **Details:** Create/update `README.md` files within each of the key services (`ingest-api`, `ai-ranker`, `rule-engine`, `action-layer`, `indexer`, `simulator`) detailing their specific required environment variables, referencing the main `.env.sample`. 