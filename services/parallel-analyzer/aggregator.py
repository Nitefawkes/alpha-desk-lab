import time
import json
import redis
from config import REDIS_URL, ANALYZER_STREAM


def aggregator_main():
    r = redis.from_url(REDIS_URL)
    last_id = '0-0'
    seen_issues = set()
    print(f"Starting aggregator for stream {ANALYZER_STREAM}...")
    while True:
        # Read new entries from stream
        entries = r.xread({ANALYZER_STREAM: last_id}, count=100, block=5000)
        if not entries:
            continue
        for stream_name, items in entries:
            for entry_id, data in items:
                last_id = entry_id
                # Decode byte keys/values
                record = {k.decode(): v.decode() for k, v in data.items()}
                issue_id = record.get('issue_id') or record.get('contract_id')
                # Deduplicate by issue_id
                if issue_id in seen_issues:
                    continue
                seen_issues.add(issue_id)
                # Process or store record (here we print or could extend)
                print(f"Aggregated finding: {json.dumps(record)}")
        time.sleep(1)


if __name__ == '__main__':
    aggregator_main() 