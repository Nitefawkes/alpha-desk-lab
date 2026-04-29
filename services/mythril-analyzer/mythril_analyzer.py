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
mythril_requests = Counter('mythril_analysis_requests_total', 'Total Mythril analysis requests', registry=registry)
mythril_cache_hits = Counter('mythril_cache_hits_total', 'Total Mythril cache hits', registry=registry)
mythril_findings_published = Counter('mythril_findings_published_total', 'Total Mythril findings published', registry=registry)
mythril_analysis_duration = Summary('mythril_analysis_duration_seconds', 'Mythril analysis duration per contract', registry=registry)

# Runs Mythril analysis on contracts
def run_mythril_analysis():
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
        mythril_requests.inc()
        file_path = os.path.join(CONTRACTS_DIR, fname)
        # Compute bytecode hash and check cache
        try:
            with open(file_path, 'rb') as f:
                file_hash = hashlib.sha256(f.read()).hexdigest()
            cache_key = f"cache:bytecode:{file_hash}"
            cached = r.get(cache_key)
            if cached:
                print(f"Using cached findings for {fname}")
                mythril_cache_hits.inc()
                try:
                    cached_findings = json.loads(cached)
                    findings.extend(cached_findings)
                except json.JSONDecodeError as e:
                    print(f"Failed to parse cached findings for {fname}: {e}")
                continue
        except Exception as e:
            print(f"Failed to compute cache key for {fname}: {e}")

        initial_len = len(findings)
        print(f"Running Mythril on {file_path}...")

        try:
            # Call Mythril to produce JSON output and measure duration
            with mythril_analysis_duration.time():
                proc = subprocess.run(['myth', 'analyze', file_path, '--output', 'json'],
                                    capture_output=True, text=True)

            # Check stderr for potential execution errors even if exit code is 0
            if proc.stderr and "Traceback" in proc.stderr:
                 print(f"Mythril execution error on {file_path}: {proc.stderr}")
                 # Decide if we should continue or skip based on error
                 # continue # Example: skip this file on error

            # Attempt to parse JSON even if there were warnings or non-zero exit code
            try:
                report = json.loads(proc.stdout)
            except json.JSONDecodeError:
                # If JSON parsing fails, print stdout/stderr for debugging
                print(f"Failed to parse Mythril JSON for {file_path}. stdout: '{proc.stdout[:500]}...', stderr: '{proc.stderr[:500]}...'")
                continue # Skip this file if output is not valid JSON

            # Normalize each issue
            if isinstance(report, list):
                # Handle cases where Mythril might output a list directly
                 report_data = report[0] if report else {}
            elif isinstance(report, dict):
                 report_data = report
            else:
                 print(f"Unexpected Mythril output format for {file_path}: {type(report)}")
                 continue

            for issue in report_data.get('issues', []):
                # Mythril's line number reporting can be inconsistent, sometimes missing
                line_no = 0 # Default if not found
                locations = issue.get('locations', [])
                if locations:
                    line_no = locations[0].get('line', 0)
                elif issue.get('lineno'): # Fallback
                    line_no = issue.get('lineno')

                finding = {
                    'issue_id': f"MYTHRIL:{issue.get('swc-id')}:{file_path}:{line_no}",
                    'tool': 'Mythril',
                    'file': file_path,
                    'line': line_no,
                    'description': issue.get('description', '').strip(),
                    'severity': issue.get('severity', 'MEDIUM').upper(),
                    'timestamp': int(time.time())
                }
                findings.append(finding)
            # Cache new findings for this file and record published count
            new_findings = findings[initial_len:]
            if new_findings:
                mythril_findings_published.inc(len(new_findings))
                try:
                    ttl = int(os.getenv('CACHE_TTL', '3600'))
                    r.setex(cache_key, ttl, json.dumps(new_findings))
                except Exception as e:
                    print(f"Failed to cache findings for {fname}: {e}")

        except FileNotFoundError:
             print(f"Error: Mythril command 'myth' not found. Is it installed and in PATH?")
             return # Stop analysis if Mythril isn't available
        except Exception as e:
            print(f"An unexpected error occurred during Mythril analysis for {file_path}: {e}")
            continue

    # Publish issues to Redis stream
    if findings:
        print(f"Publishing {len(findings)} Mythril findings to {OUTPUT_STREAM}...")
        for finding in findings:
            try:
                # Using dict directly for xadd
                r.xadd(OUTPUT_STREAM, {key: str(value) for key, value in finding.items()})
            except Exception as e:
                print(f"Failed to publish finding {finding.get('issue_id')} to Redis: {e}")
    else:
        print("No Mythril findings to publish.")

    print(f"Mythril analysis complete. Published {len(findings)} findings.")
    # Push metrics to Pushgateway
    try:
        pushgateway_url = os.getenv('PUSHGATEWAY_URL', 'http://pushgateway:9091')
        push_to_gateway(pushgateway_url, job='mythril-analyzer', registry=registry)
        print(f"Pushed Prometheus metrics to {pushgateway_url}")
    except Exception as e:
        print(f"Failed to push metrics: {e}")

if __name__ == '__main__':
    print("Starting mythril-analyzer...")
    run_mythril_analysis()
    print("Mythril-analyzer finished.") 