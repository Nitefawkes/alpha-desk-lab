import os
import redis
import json
import time
import subprocess
import hashlib
from prometheus_client import CollectorRegistry, Counter, Summary, push_to_gateway

REDIS_URL = os.getenv('REDIS_URL', 'redis://redis:6379')
OUTPUT_STREAM = 'audit-findings'
CONTRACTS_DIR = os.getenv('CONTRACTS_DIR', 'contracts')

# Prometheus metrics registry and definitions
registry = CollectorRegistry()
slither_requests = Counter('slither_analysis_requests_total', 'Total Slither analysis requests', registry=registry)
slither_cache_hits = Counter('slither_cache_hits_total', 'Total Slither cache hits', registry=registry)
slither_findings_published = Counter('slither_findings_published_total', 'Total Slither findings published', registry=registry)
slither_analysis_duration = Summary('slither_analysis_duration_seconds', 'Slither analysis duration per contract', registry=registry)

# Runs Slither analysis on contracts
def run_slither_analysis():
    r = redis.from_url(REDIS_URL)
    findings = []
    print(f"Analyzing contracts in: {CONTRACTS_DIR}")
    if not os.path.isdir(CONTRACTS_DIR):
        print(f"Error: Contracts directory '{CONTRACTS_DIR}' not found.")
        return

    for fname in os.listdir(CONTRACTS_DIR):
        if not fname.endswith('.sol'):
            continue
        # Increment total analysis requests
        slither_requests.inc()
        file_path = os.path.join(CONTRACTS_DIR, fname)
        # Compute hash for this contract and check cache
        try:
            with open(file_path, "rb") as f:
                file_hash = hashlib.sha256(f.read()).hexdigest()
            cache_key = f"cache:bytecode:{file_hash}"
            cached = r.get(cache_key)
            if cached:
                print(f"Using cached findings for {fname}")
                slither_cache_hits.inc()
                try:
                    cached_findings = json.loads(cached)
                    findings.extend(cached_findings)
                except json.JSONDecodeError as e:
                    print(f"Failed to parse cached findings for {fname}: {e}")
                continue
        except Exception as e:
            print(f"Failed to compute cache key for {fname}: {e}")

        initial_len = len(findings)
        print(f"Running Slither on {file_path}...")
        try:
            # Call Slither to produce JSON output and measure duration
            with slither_analysis_duration.time():
                proc = subprocess.run(['slither', file_path, '--json', '-'], capture_output=True, check=True, text=True)
            report = json.loads(proc.stdout)

            # Normalize each issue
            for result in report.get('results', {}).get('detectors', []):
                for element in result.get('elements', []):
                    finding = {
                        'issue_id': f"SLITHER:{result.get('check')}:{file_path}:{element.get('source_mapping', {}).get('lines', [0])[0]}",
                        'tool': 'Slither',
                        'file': file_path,
                        'line': element.get('source_mapping', {}).get('lines', [0])[0],
                        'description': result.get('description', '').strip(),
                        'severity': result.get('impact', 'MEDIUM').upper(),
                        'timestamp': int(time.time())
                    }
                    findings.append(finding)
            # Cache new findings for this file
            new_findings = findings[initial_len:]
            # Record published findings count
            if new_findings:
                slither_findings_published.inc(len(new_findings))
        except subprocess.CalledProcessError as e:
            print(f"Slither failed on {file_path}: {e.stderr}")
            continue
        except json.JSONDecodeError as e:
            print(f"Failed to parse Slither JSON for {file_path}: {e}")
            continue
        except Exception as e:
            print(f"An unexpected error occurred during Slither analysis for {file_path}: {e}")
            continue

    # Publish issues to Redis stream
    if findings:
        print(f"Publishing {len(findings)} Slither findings to {OUTPUT_STREAM}...")
        for finding in findings:
            try:
                flat_args = []
                for k, v in finding.items():
                    flat_args.extend([k, str(v)])
                r.xadd(OUTPUT_STREAM, {key: str(value) for key, value in finding.items()})
                # r.xadd(OUTPUT_STREAM, '*', *flat_args) # Original way, might fail if args > XADD_MAX_ARGS
            except Exception as e:
                print(f"Failed to publish finding {finding.get('issue_id')} to Redis: {e}")
    else:
        print("No Slither findings to publish.")

    print(f"Slither analysis complete. Published {len(findings)} findings.")
    # Push metrics to Pushgateway
    try:
        pushgateway_url = os.getenv('PUSHGATEWAY_URL', 'http://pushgateway:9091')
        push_to_gateway(pushgateway_url, job='static-analyzers', registry=registry)
        print(f"Pushed Prometheus metrics to {pushgateway_url}")
    except Exception as e:
        print(f"Failed to push metrics: {e}")

if __name__ == '__main__':
    print("Starting static-analyzers (Slither)...")
    run_slither_analysis()
    print("Static-analyzers (Slither) finished.") 