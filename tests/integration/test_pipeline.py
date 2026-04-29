import pytest
import subprocess
import time
import os
import docker
import redis
import requests
import pandas as pd
import logging
import json

# --- Configuration ---
DOCKER_COMPOSE_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../infra/docker-compose.yml'))
PROJECT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
RESULTS_CSV_PATH = os.path.join(PROJECT_DIR, 'results', 'baseline_pnl.csv')
METRICS_API_URL = "http://localhost:3000/api/metrics"
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6380")
REDIS_STREAM_KEY = os.environ.get("REDIS_STREAM_KEY", "historical-tx")

# Service names from docker-compose
INDEXER_SERVICE = "indexer"
SIMULATOR_SERVICE = "simulator"
METRICS_DASHBOARD_SERVICE = "metrics-dashboard"

WAIT_TIMEOUT_SECONDS = 300 # Max time to wait for services/processes
CHECK_INTERVAL_SECONDS = 5

# Expected results (adjust based on dummy data/strategy)
# These are placeholders - real values depend heavily on the 30 days of data used
EXPECTED_MIN_TRADES = 1 
EXPECTED_MAX_DRAWDOWN_MAX = 100.0 # % 
EXPECTED_PNL_SANITY_MIN = -10000 # Arbitrary large negative number
EXPECTED_PNL_SANITY_MAX = 100000 # Arbitrary large positive number

# --- Logging ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

DEBUG_LOG_PATH = r"c:\Users\17577\Desktop\Projects\alpha-desk\.cursor\debug.log"

def debug_log(payload):
    try:
        with open(DEBUG_LOG_PATH, "a", encoding="utf-8") as log_file:
            log_file.write(json.dumps(payload) + "\n")
    except Exception:
        pass

# --- Fixtures ---
@pytest.fixture(scope="module")
def docker_client():
    try:
        client = docker.from_env()
        client.ping() # Verify connection
        logger.info("Docker client connected.")
        return client
    except Exception as e:
        pytest.fail(f"Failed to connect to Docker: {e}")

@pytest.fixture(scope="module", autouse=True)
def manage_docker_compose(docker_client):
    logger.info(f"Starting Docker Compose: {DOCKER_COMPOSE_FILE}")
    # region agent log
    debug_log({"sessionId":"debug-session","runId":"run1","hypothesisId":"F","location":"test_pipeline.py:46","message":"compose_setup_start","data":{"composeFile":DOCKER_COMPOSE_FILE,"projectDir":PROJECT_DIR},"timestamp":int(time.time()*1000)})
    # endregion
    # Ensure directories exist before mounting volumes
    os.makedirs(os.path.join(PROJECT_DIR, 'data'), exist_ok=True)
    os.makedirs(os.path.join(PROJECT_DIR, 'results'), exist_ok=True)
    # Clean previous results if they exist
    if os.path.exists(RESULTS_CSV_PATH):
        logger.info(f"Removing previous results file: {RESULTS_CSV_PATH}")
        os.remove(RESULTS_CSV_PATH)
        
    # Bring up services
    try:
        # Best-effort cleanup for prior runs and orphans
        subprocess.run(["docker-compose", "-f", DOCKER_COMPOSE_FILE, "down", "--remove-orphans", "--volumes"], cwd=PROJECT_DIR, capture_output=True, text=True)
        # Use subprocess for better control and output capture if needed
        # Build images first if necessary - use --no-cache to avoid stale layers
        logger.info("Building Docker images (no-cache)...")
        build_process = subprocess.run(["docker-compose", "-f", DOCKER_COMPOSE_FILE, "build", "--no-cache"], cwd=PROJECT_DIR, capture_output=True, text=True, check=True)
        logger.info("Build complete.")
        logger.debug(build_process.stdout)
        
        logger.info("Starting services with docker-compose up -d...")
        up_process = subprocess.run(["docker-compose", "-f", DOCKER_COMPOSE_FILE, "up", "-d"], cwd=PROJECT_DIR, capture_output=True, text=True, check=True)
        logger.info("docker-compose up -d command finished.")
        logger.debug(up_process.stdout)
        # Wait a bit for services to potentially start
        time.sleep(15) 
    except subprocess.CalledProcessError as e:
        logger.error(f"Docker Compose command failed: {e}")
        logger.error(f"Stderr: {e.stderr}")
        logger.error(f"Stdout: {e.stdout}")
        # region agent log
        debug_log({"sessionId":"debug-session","runId":"run1","hypothesisId":"F","location":"test_pipeline.py:81","message":"compose_setup_failed","data":{"error":str(e),"stderr":e.stderr,"stdout":e.stdout},"timestamp":int(time.time()*1000)})
        # endregion
        pytest.fail(f"Docker Compose command failed: {e}")
    except Exception as e:
         pytest.fail(f"Error during docker-compose setup: {e}")

    yield # Run tests

    logger.info("Tearing down Docker Compose environment...")
    try:
        down_process = subprocess.run(["docker-compose", "-f", DOCKER_COMPOSE_FILE, "down", "--volumes"], cwd=PROJECT_DIR, capture_output=True, text=True, check=True)
        logger.info("Docker Compose down completed.")
        logger.debug(down_process.stdout)
    except subprocess.CalledProcessError as e:
         logger.error(f"Docker Compose down command failed: {e}")
         logger.error(f"Stderr: {e.stderr}")
    except Exception as e:
         logger.error(f"Error during docker-compose teardown: {e}")

# --- Helper Functions ---
def wait_for_container_exit(docker_client, container_name, timeout=WAIT_TIMEOUT_SECONDS):
    logger.info(f"Waiting for container '{container_name}' to exit (timeout: {timeout}s)...")
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            container = docker_client.containers.get(container_name)
            if container.status == 'exited':
                exit_code = container.attrs['State']['ExitCode']
                logger.info(f"Container '{container_name}' exited with code {exit_code}.")
                return exit_code == 0 # Return True if exited successfully
        except docker.errors.NotFound:
            logger.info(f"Container '{container_name}' not found or already removed. Assuming exited.")
            return True # Assume success if it's gone
        except Exception as e:
            logger.warning(f"Error checking container {container_name} status: {e}")
        
        time.sleep(CHECK_INTERVAL_SECONDS)
        
    logger.error(f"Timeout waiting for container '{container_name}' to exit.")
    try:
        container = docker_client.containers.get(container_name)
        log_tail = container.logs(tail=50).decode("utf-8", errors="replace")
    except Exception as e:
        log_tail = f"unable to fetch logs: {e}"
    # region agent log
    debug_log({"sessionId":"debug-session","runId":"run1","hypothesisId":"G","location":"test_pipeline.py:123","message":"container_exit_timeout","data":{"containerName":container_name,"logTail":log_tail},"timestamp":int(time.time()*1000)})
    # endregion
    return False

def wait_for_api(url, timeout=WAIT_TIMEOUT_SECONDS):
    logger.info(f"Waiting for API at {url} (timeout: {timeout}s)...")
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            response = requests.get(url, timeout=5) # Short timeout for individual requests
            if response.status_code == 200:
                logger.info(f"API at {url} is up!")
                return True
            else:
                logger.debug(f"API at {url} returned status {response.status_code}. Retrying...")
        except requests.exceptions.ConnectionError:
            logger.debug(f"API at {url} not reachable yet. Retrying...")
        except Exception as e:
             logger.warning(f"Error checking API {url}: {e}")
             
        time.sleep(CHECK_INTERVAL_SECONDS)
        
    logger.error(f"Timeout waiting for API at {url}.")
    return False

# --- Tests ---
def test_pipeline_execution(docker_client):
    """Tests the end-to-end execution of the backtesting pipeline."""
    
    # 1. Wait for Indexer to complete
    logger.info("--- Waiting for Indexer ---")
    indexer_success = wait_for_container_exit(docker_client, INDEXER_SERVICE)
    assert indexer_success, f"Indexer container '{INDEXER_SERVICE}' did not exit successfully."
    
    # Check if Redis stream has data (basic check)
    try:
        r = redis.Redis.from_url(REDIS_URL)
        stream_len = r.xlen(REDIS_STREAM_KEY)
        logger.info(f"Redis stream '{REDIS_STREAM_KEY}' has {stream_len} messages after indexer.")
        assert stream_len > 0, "Redis stream should have messages after indexer runs."
    except Exception as e:
        pytest.fail(f"Failed to check Redis stream: {e}")

    # 2. Wait for Simulator to complete
    logger.info("--- Waiting for Simulator ---")
    simulator_success = wait_for_container_exit(docker_client, SIMULATOR_SERVICE)
    assert simulator_success, f"Simulator container '{SIMULATOR_SERVICE}' did not exit successfully."
    
    # 3. Check for Results CSV
    logger.info("--- Checking for Results CSV ---")
    assert os.path.exists(RESULTS_CSV_PATH), f"Results CSV file not found at {RESULTS_CSV_PATH}"
    
    try:
        results_df = pd.read_csv(RESULTS_CSV_PATH)
        logger.info(f"Results CSV loaded. Shape: {results_df.shape}")
        # region agent log
        with open(r"c:\Users\17577\Desktop\Projects\alpha-desk\.cursor\debug.log", "a", encoding="utf-8") as log_file:
            log_file.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"A","location":"test_pipeline.py:170","message":"results_csv_loaded","data":{"resultsCsvPath":RESULTS_CSV_PATH,"rowCount":len(results_df),"columns":list(results_df.columns)},"timestamp":int(time.time()*1000)}) + "\n")
        # endregion
        assert not results_df.empty, "Results CSV should not be empty."
        assert 'cumulative_pnl' in results_df.columns, "CSV must contain 'cumulative_pnl' column."
        logger.info(f"Results DF Info:\n{results_df.info()}")
        logger.info(f"Results DF Head:\n{results_df.head().to_string()}")
    except Exception as e:
        pytest.fail(f"Failed to read or validate results CSV: {e}")

    # 4. Wait for Metrics Dashboard API
    logger.info("--- Waiting for Metrics API ---")
    api_success = wait_for_api(METRICS_API_URL)
    assert api_success, f"Metrics API at {METRICS_API_URL} did not become available."
    
    # 5. Fetch and Validate Metrics from API
    logger.info("--- Fetching and Validating Metrics ---")
    try:
        response = requests.get(METRICS_API_URL)
        response.raise_for_status() # Raise exception for bad status codes
        metrics = response.json()
        logger.info(f"Metrics received from API: {metrics}")
        # region agent log
        with open(r"c:\Users\17577\Desktop\Projects\alpha-desk\.cursor\debug.log", "a", encoding="utf-8") as log_file:
            log_file.write(json.dumps({"sessionId":"debug-session","runId":"run1","hypothesisId":"C","location":"test_pipeline.py:190","message":"metrics_api_response","data":{"metrics":metrics},"timestamp":int(time.time()*1000)}) + "\n")
        # endregion
        
        # Basic Sanity Checks (adjust thresholds as needed)
        assert 'total_trades' in metrics
        assert metrics['total_trades'] >= EXPECTED_MIN_TRADES, f"Expected at least {EXPECTED_MIN_TRADES} trades, got {metrics['total_trades']}"
        
        assert 'win_rate_percentage' in metrics
        assert 0 <= metrics['win_rate_percentage'] <= 100
        
        assert 'average_pnl_per_trade' in metrics
        # Hard to set bounds without knowing data

        assert 'cumulative_pnl' in metrics
        final_pnl = metrics['cumulative_pnl']
        assert EXPECTED_PNL_SANITY_MIN <= final_pnl <= EXPECTED_PNL_SANITY_MAX, \
               f"Final PnL ({final_pnl}) outside expected sanity range ({EXPECTED_PNL_SANITY_MIN} to {EXPECTED_PNL_SANITY_MAX})"

        assert 'max_drawdown_percentage' in metrics
        assert 0 <= metrics['max_drawdown_percentage'] <= EXPECTED_MAX_DRAWDOWN_MAX
        
        logger.info("Metrics basic validation passed.")
        
    except requests.exceptions.RequestException as e:
        pytest.fail(f"Failed to fetch metrics from API: {e}")
    except Exception as e:
        pytest.fail(f"Failed to parse or validate metrics JSON: {e}")

# Example usage: Run with `pytest tests/integration/test_pipeline.py` from the project root 