# Alpha Desk System Architecture

## Overview

Alpha Desk is a multi-chain trading system designed to detect and exploit on-chain opportunities via a pipeline of detection, analysis, and automated execution. The system follows a modular microservices architecture with asynchronous communication via Redis streams.

## System Components

![System Architecture](https://mermaid.ink/img/pako:eNqNk11r2zAUhv_KQTcbJHGctknpTWnXwUa3MbJdtLtJfOzIiixhSV5IQv77ZDtpPmi3qzj2eY7enPdI9yRXCklGJuoNbBzSSBmpELgzX57Mj6f5dLrYGZDZRKP3RqGvK4WtdrA2aFrgbZwFhSNXDdp1fVsXy6LDnY3uD92_wNJu1oHNJ-ej-bSYj0_oYeZQ-tIbbHHtW-NQXPdXVPO1c-jJvttU0YcRyBtweIqq9F2v4FJhbe-aGGPKB_wgGCkzTzMeN7MsYeI5fH01mmT5cjEdlfNLWC7Gc-AzWFxfwbfFPJ8ui39uDx8vRmTtUTrwz7-19a7CU7HpbnmQUqNXJe5e7o8dGW3QaQRl7PdHkNdQo6-xB1YoFMa2-7Gb8lKjP53kcZSPi1P6v7e4_d9PZkv8EM0_Oxtf3oBzHlzQBbXbRzSbZ6PAYGvsKajnlDmBQRQi9kFb2AUnwyOtPVIa5NvjlpFVtLI4kgyDDlDrskEb5GOHAXJf4oZktEgpz4JIBfeBJpTzLM6SrAg5DdK4ICV6bxWOexvbQGmYBiHNGEtCTsMiDI-k8IbwlAdBQuMoobyg72QHzmgzIbljQRBGYZSyLErSVEyIfJRW2-A5S3CnaVJkWeZpOCFxcB9hHgVxEHORRvRgyqZTKEF_YFokmT9NtT2kcYRFGkZckiOhYpCkCc85E4LFCc_fy-8_7TbUMg)

### 1. Forta Bots
- **Whale Watcher Bot**: TypeScript-based detector monitoring ETH, Arbitrum, and BSC for large swap transactions
- **Flash Pool Hunter Bot**: Python-based detector identifying new pools with significant TVL, including rug risk assessment

### 2. Core Services
- **Ingest API**: FastAPI service receiving alerts from bots and other sources, writing to Redis
- **AI Ranker**: LangChain-based classification system combining GPT, SmartLLM, and heuristics
- **Rule Engine**: Node.js decision engine applying rules to alerts and generating action signals
- **Action Layer**: Python execution service handling trade construction and submission
- **Indexer (Sprint 1)**: TypeScript service reading historical block JSON files and pushing normalized `TransactionEvent` data to Redis (`historical-tx` stream).
- **Simulator (Sprint 1)**: Python (Pandas) service reading from `historical-tx`, applying a dummy strategy, and outputting P&L to a CSV file.
- **Metrics Dashboard (Sprint 1)**: Next.js web application reading the P&L CSV and displaying key performance metrics.

### 3. Data Flow
1. Forta bots detect on-chain events and send alerts to the Ingest API
2. Ingest API validates and normalizes data, then publishes to `alerts:stream`
3. AI Ranker subscribes to `alerts:stream`, classifies alerts, and publishes to `classifications:stream`
4. Rule Engine subscribes to `classifications:stream`, applies trading rules, and publishes to `actions:stream`
5. Action Layer subscribes to `actions:stream` and executes trades via RPC or Flashbots

## Sequence Diagram (Alert to Trade)

```mermaid
sequenceDiagram
    participant Bots as Forta Bots
    participant Ingest as Ingest API
    participant AI as AI Ranker
    participant Rules as Rule Engine
    participant Action as Action Layer
    participant Chain as Blockchain

    Bots->>Ingest: Alert (HTTP)
    Ingest->>Redis: Write to alerts:stream
    AI->>Redis: Read from alerts:stream
    AI->>AI: Classify alert
    AI->>Redis: Write to classifications:stream
    Rules->>Redis: Read from classifications:stream
    Rules->>Rules: Apply rules & risk mgmt
    Rules->>Redis: Write to actions:stream
    Action->>Redis: Read from actions:stream
    Action->>Action: Build transaction
    alt Execution Mode
        Action->>Chain: Submit via RPC/Flashbots
        Chain-->>Action: Transaction result
        Action->>Redis: Store result
    else Signals-Only Mode
        Action->>Redis: Store simulation
    end
    Action->>Slack/Telegram: Send notification
```

## Sequence Diagram (Sprint 1 - Backtesting Pipeline)

```mermaid
sequenceDiagram
    participant Script as dumpBlocks.js
    participant Anvil as Anvil Fork
    participant FS as Filesystem (data/blocks)
    participant Indexer as Indexer Service
    participant Redis as Redis (historical-tx)
    participant Simulator as Simulator Service
    participant Results as Filesystem (results/)
    participant Dashboard as Metrics Dashboard
    participant User as User/Developer

    User->>Anvil: Start Fork (ETH, ARB, BSC)
    User->>Script: Run dumpBlocks.js --chain <chain> --days 30
    loop Fetch Blocks
        Script->>Anvil: provider.getBlockWithTransactions(blockNum)
        Anvil-->>Script: Block Data
        Script->>FS: Write block data to <chain>/<date>.json
    end
    Note over Script, FS: Repeat for ETH, ARB, BSC
    
    User->>Indexer: Start Service (Docker)
    loop Read Block Files
        Indexer->>FS: Read <chain>/<date>.json
        Indexer->>Indexer: Normalize Transactions
        Indexer->>Redis: XADD TransactionEvent to historical-tx
    end
    Indexer->>User: Log Completion/Exit
    
    User->>Simulator: Start Service (Docker)
    loop Read Transaction Stream
        Simulator->>Redis: XREAD from historical-tx
        Redis-->>Simulator: TransactionEvent Batch
        Simulator->>Simulator: Apply Dummy Strategy
        Simulator->>Simulator: Record Trades (Entry/Exit)
    end
    Note over Simulator: Loop continues until stream ends or timeout
    Simulator->>Results: Write baseline_pnl.csv
    Simulator->>User: Log Completion/Exit
    
    User->>Dashboard: Start Service (Docker)
    User->>Dashboard: Access http://localhost:3000
    Dashboard->>Results: Read baseline_pnl.csv
    Dashboard->>Dashboard: Calculate Metrics
    Dashboard-->>User: Display Metrics Page
    
    User->>Dashboard: Access /api/metrics
    Dashboard->>Results: Read baseline_pnl.csv
    Dashboard->>Dashboard: Calculate Metrics
    Dashboard-->>User: Return Metrics JSON

```

## Technology Stack

- **Languages**: TypeScript, Python, JavaScript
- **Messaging**: Redis Streams
- **API**: FastAPI
- **AI**: LangChain, OpenAI API, XGBoost
- **Blockchain Interaction**: Web3.js, Web3.py, ethers.js
- **Infrastructure**: Docker, Kubernetes (optional)
- **Monitoring**: Custom dashboard, Slack/Telegram notifications

## Security Considerations

1. **Key Management**: Private keys stored securely in environment variables or secrets management
2. **Circuit Breakers**: Automatic shutdown on unusual conditions
3. **Risk Management**: Per-token and portfolio-wide exposure limits
4. **Simulation Mode**: Trading strategies tested in a non-executing mode
5. **Audit Logs**: All actions and trades logged for compliance

## Future Expansions

1. **Additional Chains**: Expansion to other EVM chains (Optimism, Base, etc.)
2. **Enhanced ML Models**: Additional models for specific opportunity types
3. **Portfolio Management**: Dynamic position sizing and risk balancing
4. **Community Integration**: API access for whitelisted partners
5. **ERC-4626 Vault**: Tokenized strategy for external capital