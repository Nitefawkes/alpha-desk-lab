# Parallel Analyzer Architecture Design

## Overview
This document outlines a parallel execution architecture for smart contract static analysis, designed to scale efficiently with contract complexity and volume. The system transforms the current sequential analysis approach into a distributed, scalable worker model capable of running multiple analyses in parallel with appropriate resource management.

## Current Limitations
Our current implementation:
- Processes contracts sequentially in a single process
- Can't efficiently utilize multi-core systems
- Has no prioritization of contracts
- Handles large/complex contracts inefficiently (blocks other analyses)
- Has high latency for large repositories

## Proposed Architecture

![Architecture Diagram](https://mermaid.ink/img/pako:eNqNVE1v2zAM_SuETgtsy3Za5NIWa4GmaIb1sK0bgkOhCrIjzREqS54kB0mQ_z7Kjrt8AMNOCWK-9_jIR84JzzRBwXn9jRstqVYGm46-vp99-zn_uVx9HGXn52O0J0bpQ2cwlBY7Y3BnUHUouuZRUDpypcOHWnU10e2-G7FHtO59N-I_YOWe7sB2tOj9cnWxWJ4t4HxhURrSGmzxwXXGorheFM7h-8bDM3OQFNb0y__gIrxw27G4PBHPIbf_8MF9lVXu0SgttU3Bsizj1D74ZSdkEZPFxXJxNp_7_OD9z7sRuXeoDPqL7531rsazePBN19xWGr0u8f5i_i1VBnYGw-KQkDSavF2UNP2n21OoFEpj-3QRBHnmNIcC15QvT0-bBGlQMRJhLlKxPw1wG5hGFiRu-DLkhG7iBt4G3jbgbeBx7gZpXkQZiRLnGXM7-FS4QZJHIqLMDVK-o3tQ9KRTUjgRBTGPcpFkPM3zw6oTG1PvSY4mF-oLygfQWYL1HEWRZzEVLBVPpHZog1JJCzFXUZLxmDNKsyN7I8Kzo5NQRVGWJTHPjiRHLH54bqKP5DMuS-aCSxZlnLARnP7J9XeYuURQr4x5JPdcMGfr_xN_A_qqCLM)

### 1. Task Distribution System

**Components:**
- **Contract Queue**: A Redis list (`analysis_queue`) holds pending contract analysis tasks
- **Priority Queue**: Separate list (`priority_analysis_queue`) for high-priority contracts
- **Worker Pool**: Multiple instances of analyzer workers consuming from queues
- **Task Dispatcher**: Service that enqueues contracts with appropriate metadata

**Contract Processing Flow:**
```
Dispatcher → Priority Queue → Worker Pool → Results Collector
         └→ Standard Queue ↗
```

**Task Format (JSON):**
```json
{
  "contract_id": "uuid-string",
  "path": "/app/contracts/Example.sol",
  "hash": "sha256-hash-of-content",
  "priority": 1,
  "analyzer": "slither",
  "timestamp": 1621234567,
  "timeout": 300
}
```

### 2. Worker Architecture

**Worker Types:**
- **Slither Workers**: Optimized for Slither analysis
- **Mythril Workers**: Optimized for Mythril analysis (higher memory requirements)
- **Generic Workers**: Can run either analysis type based on queue state

**Worker Responsibilities:**
- Pull tasks from respective queues
- Process contracts with appropriate timeouts and resource limits
- Record results and metrics
- Handle retries for transient failures

**Worker Implementation (Python):**
```python
def worker_main(analyzer_type, redis_url):
    """Main worker function"""
    queue_key = f"{analyzer_type}_analysis_queue"
    r = redis.from_url(redis_url)
    
    while True:
        # Get task with timeout
        task = r.blpop(queue_key, timeout=5)
        if not task:
            continue
            
        task_data = json.loads(task[1])
        contract_path = task_data['path']
        
        # Process with timeout protection
        try:
            with timeout(task_data.get('timeout', 300)):
                results = analyze_contract(analyzer_type, contract_path)
                
            # Store results
            store_results(r, task_data, results)
            
        except TimeoutError:
            handle_timeout(r, task_data)
        except Exception as e:
            handle_error(r, task_data, e)
            
        # Update metrics
        update_metrics(analyzer_type, task_data, success=(results is not None))
```

### 3. Scaling and Resource Management

**Auto-scaling Strategy:**
- Scale worker count based on queue depth
- Set soft/hard limits on memory consumption per worker
- Separate scaling strategies for Slither (more workers, less memory) vs Mythril (fewer workers, more memory)

**Resource Controls:**
- CPU limits: 1-2 cores per worker
- Memory limits:
  - Slither: 2GB per worker
  - Mythril: 4-8GB per worker
- Execution timeout: Configurable per contract/complexity

**Kubernetes Horizontal Pod Autoscaler:**
```yaml
apiVersion: autoscaling/v2beta2
kind: HorizontalPodAutoscaler
metadata:
  name: mythril-analyzer
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: mythril-analyzer
  minReplicas: 1
  maxReplicas: 10
  metrics:
  - type: External
    external:
      metric:
        name: redis_list_length
        selector:
          matchLabels:
            queue: mythril_analysis_queue
      target:
        type: AverageValue
        averageValue: 2
```

### 4. Results Collection and Aggregation

**Results Management:**
- JSON-based results with standardized schema
- Redis Stream for real-time result publication
- Consolidated findings with deduplication logic
- Results tagged with metadata (worker ID, timing, etc.)

**Aggregator Service:**
- Consumes results from all workers
- Combines and normalizes findings
- Applies post-processing (deduplication, correlation)
- Generates final report

### 5. Monitoring and Observability

**Key Metrics:**
- Queue depth per analyzer type
- Analysis time distributions
- Success/failure rates
- Memory utilization profiles
- Contract complexity metrics

**Alerting:**
- Queue backlog thresholds
- High failure rates
- Worker starvation patterns
- Resource exhaustion warnings

## Implementation Plan

### Phase 1: Task Queue Infrastructure
1. Implement the Redis task queues
2. Create dispatcher service
3. Modify analyzer scripts to work as queue consumers
4. Add basic metrics and monitoring

### Phase 2: Worker Pool Management
1. Create container definitions with resource limits
2. Implement worker lifecycle management
3. Add retry logic and error handling
4. Develop auto-scaling based on queue depth

### Phase 3: Results Aggregation & Reporting
1. Build results collector service
2. Implement finding aggregation and correlation
3. Enhance reporting with analysis metadata
4. Add performance dashboards

## Testing Strategy

1. **Unit Tests:** For worker logic, timeout handling, and results processing
2. **Load Tests:** Simulate high-volume contract repositories
3. **Chaos Tests:** Inject worker failures to validate resilience
4. **Performance Benchmarks:** Compare with sequential execution

## Migration Strategy

1. Deploy new infrastructure alongside existing services
2. Add feature flag for parallel vs. sequential mode
3. Start with testing on non-critical contracts
4. Gradually increase parallel worker usage
5. Monitor and tune performance 