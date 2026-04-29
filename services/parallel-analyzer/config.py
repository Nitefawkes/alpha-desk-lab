import os
from dotenv import load_dotenv

# Load environment variables from .env file if present
load_dotenv()

# Redis configuration
REDIS_URL = os.getenv('REDIS_URL', 'redis://localhost:6379')
ANALYSIS_QUEUE = os.getenv('ANALYSIS_QUEUE', 'analysis_queue')
PRIORITY_QUEUE = os.getenv('PRIORITY_QUEUE', 'priority_analysis_queue')

# Contract and task settings
CONTRACTS_DIR = os.getenv('CONTRACTS_DIR', 'contracts')
TASK_TIMEOUT = int(os.getenv('TASK_TIMEOUT', '300'))

# Results stream and monitoring
ANALYZER_STREAM = os.getenv('ANALYZER_STREAM', 'audit-findings')
PUSHGATEWAY_URL = os.getenv('PUSHGATEWAY_URL', 'http://pushgateway:9091')

# Add queue names for slither and mythril
SLITHER_QUEUE = os.getenv('SLITHER_QUEUE', 'slither_analysis_queue')
PRIORITY_SLITHER_QUEUE = os.getenv('PRIORITY_SLITHER_QUEUE', 'priority_slither_analysis_queue')
MYTHRIL_QUEUE = os.getenv('MYTHRIL_QUEUE', 'mythril_analysis_queue')
PRIORITY_MYTHRIL_QUEUE = os.getenv('PRIORITY_MYTHRIL_QUEUE', 'priority_mythril_analysis_queue')

# Cache settings
CACHE_TTL = int(os.getenv('CACHE_TTL', '3600')) 