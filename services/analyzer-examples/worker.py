import os
import sys
import json
import time
import redis
import signal
import hashlib
import logging
import subprocess
from contextlib import contextmanager
from prometheus_client import Counter, Summary, Gauge, push_to_gateway

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger('analyzer-worker')

# Redis connection
REDIS_URL = os.getenv('REDIS_URL', 'redis://redis:6379')
PUSHGATEWAY_URL = os.getenv('PUSHGATEWAY_URL', 'http://pushgateway:9091')
CONTRACTS_DIR = os.getenv('CONTRACTS_DIR', '/app/contracts')
MAX_RETRY_COUNT = int(os.getenv('MAX_RETRY_COUNT', '3'))

# Prometheus metrics
requests_total = Counter('analyzer_requests_total', 'Total analysis requests processed', ['analyzer_type'])
cache_hits = Counter('analyzer_cache_hits_total', 'Total cache hits', ['analyzer_type'])
findings_published = Counter('analyzer_findings_published_total', 'Total findings published', ['analyzer_type'])
analysis_duration = Summary('analyzer_duration_seconds', 'Analysis duration per contract', ['analyzer_type'])
analysis_timeout_count = Counter('analyzer_timeout_total', 'Analysis timeout count', ['analyzer_type'])
analysis_error_count = Counter('analyzer_error_total', 'Analysis error count', ['analyzer_type', 'error_type'])
worker_busy = Gauge('analyzer_worker_busy', 'Worker busy status', ['analyzer_type', 'worker_id'])

# Queue names
SLITHER_QUEUE = 'slither_analysis_queue'
MYTHRIL_QUEUE = 'mythril_analysis_queue'
PRIORITY_SLITHER_QUEUE = 'priority_slither_queue'
PRIORITY_MYTHRIL_QUEUE = 'priority_mythril_queue'
RESULTS_STREAM = 'analysis_results'
OUTPUT_STREAM = 'audit-findings'  # Final stream for findings

# Error handling categories
ERROR_TYPES = {
    'timeout': 'Execution timeout exceeded',
    'parse_error': 'Failed to parse output',
    'execution_error': 'Execution error in analysis tool',
    'file_error': 'File access or manipulation error',
    'unknown': 'Unknown error'
}

class TimeoutException(Exception):
    pass

@contextmanager
def timeout(seconds):
    """Timeout context manager using SIGALRM"""
    def handler(signum, frame):
        raise TimeoutException("Analysis timed out")
    
    # Set the timeout handler
    signal.signal(signal.SIGALRM, handler)
    signal.alarm(seconds)
    
    try:
        yield
    finally:
        # Disable the alarm
        signal.alarm(0)

def cache_key_for_file(file_path):
    """Generate a cache key based on file hash"""
    try:
        with open(file_path, 'rb') as f:
            file_hash = hashlib.sha256(f.read()).hexdigest()
        return f"cache:bytecode:{file_hash}"
    except Exception as e:
        logger.error(f"Failed to generate cache key for {file_path}: {e}")
        return None

def analyze_with_slither(file_path, timeout_seconds=300):
    """Run Slither analysis on the contract"""
    logger.info(f"Running Slither on {file_path} (timeout: {timeout_seconds}s)")
    
    try:
        with timeout(timeout_seconds):
            proc = subprocess.run(
                ['slither', file_path, '--json', '-'], 
                capture_output=True, 
                check=True, 
                text=True
            )
        
        # Parse the Slither output
        report = json.loads(proc.stdout)
        
        # Extract findings
        findings = []
        for result in report.get('results', {}).get('detectors', []):
            for element in result.get('elements', []):
                finding = {
                    'issue_id': f"SLITHER:{result.get('check')}:{file_path}:{element.get('source_mapping', {}).get('lines', [0])[0]}",
                    'tool': 'Slither',
                    'file': file_path,
                    'line': element.get('source_mapping', {}).get('lines', [0])[0],
                    'description': result.get('description', '').strip(),
                    'severity': result.get('impact', 'MEDIUM').upper(),
                    'timestamp': int(time.time()),
                    'worker_id': os.getenv('WORKER_ID', 'unknown')
                }
                findings.append(finding)
        
        return findings
    
    except TimeoutException:
        analysis_timeout_count.labels(analyzer_type='slither').inc()
        logger.error(f"Slither analysis timed out after {timeout_seconds}s for {file_path}")
        raise
    
    except subprocess.CalledProcessError as e:
        analysis_error_count.labels(analyzer_type='slither', error_type='execution_error').inc()
        logger.error(f"Slither failed on {file_path}: {e.stderr}")
        raise
    
    except json.JSONDecodeError as e:
        analysis_error_count.labels(analyzer_type='slither', error_type='parse_error').inc()
        logger.error(f"Failed to parse Slither JSON for {file_path}: {e}")
        raise
    
    except Exception as e:
        analysis_error_count.labels(analyzer_type='slither', error_type='unknown').inc()
        logger.error(f"An unexpected error occurred during Slither analysis for {file_path}: {e}")
        raise

def analyze_with_mythril(file_path, timeout_seconds=600):
    """Run Mythril analysis on the contract"""
    logger.info(f"Running Mythril on {file_path} (timeout: {timeout_seconds}s)")
    
    try:
        with timeout(timeout_seconds):
            proc = subprocess.run(
                ['myth', 'analyze', file_path, '--output', 'json'],
                capture_output=True, 
                text=True
            )
        
        # Check stderr for potential execution errors
        if proc.stderr and "Traceback" in proc.stderr:
            logger.warning(f"Mythril execution warning for {file_path}: {proc.stderr}")
        
        # Parse Mythril output
        report = json.loads(proc.stdout)
        
        # Extract findings
        findings = []
        report_data = {}
        
        if isinstance(report, list):
            report_data = report[0] if report else {}
        elif isinstance(report, dict):
            report_data = report
        else:
            logger.error(f"Unexpected Mythril output format for {file_path}: {type(report)}")
            raise ValueError(f"Unexpected output format: {type(report)}")
        
        for issue in report_data.get('issues', []):
            # Mythril's line number reporting can be inconsistent
            line_no = 0
            locations = issue.get('locations', [])
            if locations:
                line_no = locations[0].get('line', 0)
            elif issue.get('lineno'):
                line_no = issue.get('lineno')

            finding = {
                'issue_id': f"MYTHRIL:{issue.get('swc-id')}:{file_path}:{line_no}",
                'tool': 'Mythril',
                'file': file_path,
                'line': line_no,
                'description': issue.get('description', '').strip(),
                'severity': issue.get('severity', 'MEDIUM').upper(),
                'timestamp': int(time.time()),
                'worker_id': os.getenv('WORKER_ID', 'unknown')
            }
            findings.append(finding)
        
        return findings
    
    except TimeoutException:
        analysis_timeout_count.labels(analyzer_type='mythril').inc()
        logger.error(f"Mythril analysis timed out after {timeout_seconds}s for {file_path}")
        raise
    
    except json.JSONDecodeError as e:
        analysis_error_count.labels(analyzer_type='mythril', error_type='parse_error').inc()
        logger.error(f"Failed to parse Mythril JSON for {file_path}: {e}")
        raise
    
    except Exception as e:
        analysis_error_count.labels(analyzer_type='mythril', error_type='unknown').inc()
        logger.error(f"An unexpected error occurred during Mythril analysis for {file_path}: {e}")
        raise

def store_results(r, task_data, findings):
    """Store analysis results in Redis"""
    contract_id = task_data.get('contract_id')
    analyzer_type = task_data.get('analyzer')
    
    if not findings:
        logger.info(f"No findings for contract {contract_id} with {analyzer_type}")
        return
    
    # Store findings in Redis stream
    for finding in findings:
        # Publish to analysis results stream
        result_id = r.xadd(
            RESULTS_STREAM, 
            {
                'contract_id': contract_id,
                'analyzer': analyzer_type,
                'finding': json.dumps(finding)
            }
        )
        
        # Also publish to the audit-findings stream for backward compatibility
        r.xadd(
            OUTPUT_STREAM,
            {key: str(value) for key, value in finding.items()}
        )
    
    # Update metrics
    findings_published.labels(analyzer_type=analyzer_type).inc(len(findings))
    
    # Cache results if we have a file hash
    if 'hash' in task_data:
        cache_key = f"cache:bytecode:{task_data['hash']}"
        ttl = int(os.getenv('CACHE_TTL', '3600'))
        try:
            r.setex(cache_key, ttl, json.dumps(findings))
            logger.debug(f"Cached {len(findings)} findings for {contract_id} (TTL: {ttl}s)")
        except Exception as e:
            logger.error(f"Failed to cache findings for {contract_id}: {e}")
    
    logger.info(f"Stored {len(findings)} findings for contract {contract_id} with {analyzer_type}")

def handle_task_failure(r, task_data, error_type, error_message):
    """Handle task failure - log and potentially requeue task"""
    contract_id = task_data.get('contract_id')
    analyzer_type = task_data.get('analyzer')
    retry_count = task_data.get('retry_count', 0)
    
    # Record failure metrics
    analysis_error_count.labels(analyzer_type=analyzer_type, error_type=error_type).inc()
    
    # Check if we should retry
    if retry_count < MAX_RETRY_COUNT and error_type != 'timeout':
        # Increment retry count and requeue
        task_data['retry_count'] = retry_count + 1
        task_data['last_error'] = error_message
        
        # Push back to appropriate queue, with delay based on retry count
        queue_key = f"{analyzer_type}_analysis_queue"
        r.rpush(queue_key, json.dumps(task_data))
        
        logger.warning(
            f"Requeued task for contract {contract_id} with {analyzer_type} "
            f"(retry {retry_count+1}/{MAX_RETRY_COUNT}): {error_message}"
        )
    else:
        # Record permanent failure
        failure_data = {
            'contract_id': contract_id,
            'analyzer': analyzer_type,
            'error_type': error_type,
            'error_message': error_message,
            'retry_count': retry_count,
            'timestamp': int(time.time()),
            'worker_id': os.getenv('WORKER_ID', 'unknown')
        }
        
        r.xadd('analysis_failures', failure_data)
        
        logger.error(
            f"Permanent failure for contract {contract_id} with {analyzer_type} "
            f"after {retry_count} retries: {error_message}"
        )

def worker_main(analyzer_type):
    """Main worker loop for processing analysis tasks"""
    worker_id = os.getenv('WORKER_ID', f"{analyzer_type}-{os.getpid()}")
    logger.info(f"Starting {analyzer_type} analyzer worker (ID: {worker_id})")
    
    # Connect to Redis
    r = redis.from_url(REDIS_URL)
    
    # Main queue and priority queue for this analyzer type
    main_queue = f"{analyzer_type}_analysis_queue" 
    priority_queue = f"priority_{analyzer_type}_queue"
    
    try:
        while True:
            # Set worker as not busy
            worker_busy.labels(analyzer_type=analyzer_type, worker_id=worker_id).set(0)
            
            # First try priority queue, then regular queue
            task = r.blpop([priority_queue, main_queue], timeout=5)
            
            if not task:
                # No task available, continue polling
                continue
            
            # Mark worker as busy
            worker_busy.labels(analyzer_type=analyzer_type, worker_id=worker_id).set(1)
            
            # Extract task data
            _, task_data_raw = task
            
            try:
                task_data = json.loads(task_data_raw)
                contract_id = task_data.get('contract_id', 'unknown')
                contract_path = task_data.get('path')
                timeout_sec = task_data.get('timeout', 600 if analyzer_type == 'mythril' else 300)
                
                logger.info(f"Processing {analyzer_type} task for contract {contract_id} at {contract_path}")
                
                # Increment the requests counter
                requests_total.labels(analyzer_type=analyzer_type).inc()
                
                # Check cache if we have a hash
                if 'hash' in task_data:
                    cache_key = f"cache:bytecode:{task_data['hash']}"
                    cached = r.get(cache_key)
                    
                    if cached:
                        logger.info(f"Cache hit for contract {contract_id}")
                        cache_hits.labels(analyzer_type=analyzer_type).inc()
                        
                        try:
                            cached_findings = json.loads(cached)
                            # Store cached findings directly
                            store_results(r, task_data, cached_findings)
                            continue
                        except json.JSONDecodeError as e:
                            logger.error(f"Failed to parse cached findings for {contract_id}: {e}")
                            # Fall through to actual analysis
                
                # Run appropriate analyzer with timeout
                results = None
                with analysis_duration.labels(analyzer_type=analyzer_type).time():
                    if analyzer_type == 'slither':
                        results = analyze_with_slither(contract_path, timeout_sec)
                    elif analyzer_type == 'mythril':
                        results = analyze_with_mythril(contract_path, timeout_sec)
                    else:
                        logger.error(f"Unknown analyzer type: {analyzer_type}")
                        continue
                
                # Store results
                store_results(r, task_data, results)
                
            except TimeoutException:
                handle_task_failure(
                    r, task_data, 'timeout', 
                    f"Analysis timed out after {timeout_sec}s"
                )
                
            except json.JSONDecodeError as e:
                handle_task_failure(
                    r, task_data, 'parse_error',
                    f"Failed to parse output: {str(e)}"
                )
                
            except Exception as e:
                handle_task_failure(
                    r, task_data, 'unknown',
                    f"Unexpected error: {str(e)}"
                )
                
            finally:
                # Try to push metrics to Pushgateway
                try:
                    push_to_gateway(
                        PUSHGATEWAY_URL,
                        job=f"{analyzer_type}_worker",
                        grouping_key={'instance': worker_id}
                    )
                except Exception as e:
                    logger.error(f"Failed to push metrics: {e}")
                
    except KeyboardInterrupt:
        logger.info("Worker shutting down gracefully...")
    except Exception as e:
        logger.error(f"Worker crashed with error: {e}")
        raise

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python worker.py [slither|mythril]")
        sys.exit(1)
    
    analyzer_type = sys.argv[1].lower()
    if analyzer_type not in ['slither', 'mythril']:
        print(f"Unknown analyzer type: {analyzer_type}")
        print("Usage: python worker.py [slither|mythril]")
        sys.exit(1)
    
    worker_main(analyzer_type) 