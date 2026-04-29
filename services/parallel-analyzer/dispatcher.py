import os
import json
import time
import uuid
import hashlib
import redis
from config import REDIS_URL, ANALYSIS_QUEUE, PRIORITY_QUEUE, CONTRACTS_DIR, TASK_TIMEOUT


class Dispatcher:
    def __init__(self):
        self.redis = redis.from_url(REDIS_URL)

    def dispatch(self):
        enqueued = 0
        # Walk through contracts directory to find .sol files
        for root, dirs, files in os.walk(CONTRACTS_DIR):
            for fname in files:
                if not fname.endswith('.sol'):
                    continue
                file_path = os.path.join(root, fname)
                # Compute file hash for cache key
                with open(file_path, 'rb') as f:
                    file_hash = hashlib.sha256(f.read()).hexdigest()
                task = {
                    'contract_id': str(uuid.uuid4()),
                    'path': file_path,
                    'hash': file_hash,
                    'priority': 1,
                    'analyzer': 'generic',
                    'timestamp': int(time.time()),
                    'timeout': TASK_TIMEOUT
                }
                # Enqueue into standard queue
                self.redis.rpush(ANALYSIS_QUEUE, json.dumps(task))
                enqueued += 1
                print(f"Enqueued task for {file_path}")
        print(f"Dispatch complete. Total tasks enqueued: {enqueued}")


if __name__ == '__main__':
    print("Starting dispatcher...")
    Dispatcher().dispatch()
    print("Dispatcher finished.") 