import json
import time
import subprocess
import sys

import redis
import timeout_decorator
from prometheus_client import CollectorRegistry, Counter, Summary, push_to_gateway

from config import (
    REDIS_URL,
    SLITHER_QUEUE,
    PRIORITY_SLITHER_QUEUE,
    MYTHRIL_QUEUE,
    PRIORITY_MYTHRIL_QUEUE,
    ANALYZER_STREAM,
    TASK_TIMEOUT,
    PUSHGATEWAY_URL,
)

# Metrics setup
registry = CollectorRegistry()
analysis_requests = Counter('analysis_requests_total', 'Total analysis tasks processed', ['analyzer'], registry=registry)
analysis_failures = Counter('analysis_failures_total', 'Total analysis failures', ['analyzer'], registry=registry)
analysis_duration = Summary('analysis_duration_seconds', 'Analysis duration per task', ['analyzer'], registry=registry)

def analyze_contract(analyzer_type, contract_path):
    if analyzer_type == 'slither':
        cmd = ['slither', contract_path, '--json', '-']
    elif analyzer_type == 'mythril':
        cmd = ['myth', 'analyze', contract_path, '--output', 'json']
    else:
        raise ValueError(f"Unknown analyzer type: {analyzer_type}")
    proc = subprocess.run(cmd, capture_output=True, check=True, text=True)
    return json.loads(proc.stdout)

def store_results(r, task_data, results):
    payload = {
        'contract_id': task_data.get('contract_id'),
        'analyzer': task_data.get('analyzer'),
        'results': json.dumps(results),
        'timestamp': int(time.time()),
    }
    r.xadd(ANALYZER_STREAM, payload)

def worker_main(analyzer_type):
    queue_key = SLITHER_QUEUE if analyzer_type == 'slither' else MYTHRIL_QUEUE
    priority_key = PRIORITY_SLITHER_QUEUE if analyzer_type == 'slither' else PRIORITY_MYTHRIL_QUEUE
    r = redis.from_url(REDIS_URL)

    print(f"Starting {analyzer_type} worker. Queues: {priority_key}, {queue_key}")
    while True:
        task = r.blpop([priority_key, queue_key], timeout=5)
        if not task:
            continue
        _, raw = task
        try:
            task_data = json.loads(raw)
        except json.JSONDecodeError as e:
            print(f"Failed to parse task JSON: {e}")
            continue

        analysis_requests.labels(analyzer=analyzer_type).inc()
        try:
            with analysis_duration.labels(analyzer=analyzer_type).time():
                with timeout_decorator.timeout(task_data.get('timeout', TASK_TIMEOUT)):
                    results = analyze_contract(analyzer_type, task_data['path'])
            store_results(r, task_data, results)
            print(f"Task completed for {task_data['path']}")
        except timeout_decorator.TimeoutError:
            analysis_failures.labels(analyzer=analyzer_type).inc()
            print(f"Task timed out for {task_data['path']}")
        except Exception as e:
            analysis_failures.labels(analyzer=analyzer_type).inc()
            print(f"Error processing task for {task_data['path']}: {e}")
        finally:
            try:
                push_to_gateway(PUSHGATEWAY_URL, job=f'parallel-analyzer-{analyzer_type}', registry=registry)
            except Exception as e:
                print(f"Failed to push metrics: {e}")

if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] not in ['slither', 'mythril']:
        print("Usage: python3 worker.py [slither|mythril]")
        sys.exit(1)
    worker_main(sys.argv[1]) 