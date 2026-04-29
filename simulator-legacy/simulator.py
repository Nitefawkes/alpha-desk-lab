# Alpha Desk - Simulator Service

import os
import time
import pandas as pd
import redis
import json
import random

# --- Configuration from Environment Variables ---
# Core Redis and Stream settings
REDIS_URL_ENV = os.environ.get('REDIS_URL', 'redis://localhost:6379')
REDIS_STREAM_KEY_ENV = os.environ.get('REDIS_STREAM_KEY', 'historical-tx')

# Output directory and file basename
# Docker provides OUTPUT_DIR=/results. For local, default to a relative path.
OUTPUT_DIR_ENV = os.environ.get('OUTPUT_DIR', '../results') 
OUTPUT_BASENAME_ENV = os.environ.get('OUTPUT_BASENAME', 'sim_run')

# Simulator polling behavior
POLL_INTERVAL_SECONDS_ENV = int(os.environ.get('POLL_INTERVAL_SECONDS', '5'))
STREAM_READ_COUNT_ENV = int(os.environ.get('STREAM_READ_COUNT', '100'))
STREAM_BLOCK_MILLISECONDS_ENV = int(os.environ.get('STREAM_BLOCK_MILLISECONDS', '5000'))

# Strategy parameters from environment variables, with defaults
WHALE_THRESHOLD_ETH_ENV = float(os.environ.get('WHALE_THRESHOLD_ETH', '100'))
RANDOM_TRADE_PROB_ENV = float(os.environ.get('RANDOM_TRADE_PROB', '0.1'))

# Placeholder for other strategy parameters - can be expanded
STRATEGY_PARAMS_ENV = {
    "dummy_param": "dummy_value"
}

DEBUG_LOG_PATH = r"c:\Users\17577\Desktop\Projects\alpha-desk\.cursor\debug.log"

def _debug_log(payload):
    try:
        with open(DEBUG_LOG_PATH, "a", encoding="utf-8") as log_file:
            log_file.write(json.dumps(payload) + "\n")
    except Exception:
        pass

class Simulator:
    def __init__(self, redis_url, stream_key, output_dir, output_basename, 
                 poll_interval, stream_read_count, stream_block_ms, 
                 whale_threshold, random_prob, strategy_params):
        self.redis_client = redis.from_url(redis_url)
        self.stream_key = stream_key
        self.output_dir = output_dir
        self.output_basename = output_basename
        
        self.poll_interval = poll_interval
        self.stream_read_count = stream_read_count
        self.stream_block_ms = stream_block_ms
        
        self.whale_threshold = whale_threshold
        self.random_prob = random_prob
        self.strategy_params = strategy_params
        
        self.last_event_id = '0-0'
        self.trades_whale = []
        self.trades_random = []
        
        print(f"Simulator initialized. Reading from Redis stream '{self.stream_key}'.")
        print(f"Outputting results to directory '{self.output_dir}' with basename '{self.output_basename}'.")
        print(f"Whale threshold: {self.whale_threshold} ETH, Random trade prob: {self.random_prob}")
        print(f"Other strategy params: {self.strategy_params}")
        # region agent log
        _debug_log({"sessionId":"debug-session","runId":"run1","hypothesisId":"E","location":"simulator.py:71","message":"simulator_init","data":{"streamKey":self.stream_key,"outputDir":self.output_dir,"outputBasename":self.output_basename,"whaleThreshold":self.whale_threshold,"randomProb":self.random_prob},"timestamp":int(time.time()*1000)})
        # endregion

    def _connect_redis(self):
        try:
            self.redis_client.ping()
            print("Connected to Redis.")
        except redis.exceptions.ConnectionError as e:
            print(f"Error connecting to Redis: {e}")
            raise

    def _whale_watcher_strategy(self, event_data):
        try:
            value_wei = float(event_data.get('value', 0))
            value_eth = value_wei / 1e18
        except (ValueError, TypeError):
            value_eth = 0
        if value_eth >= self.whale_threshold:
            trade = {
                'entry_time': pd.to_datetime(int(event_data.get('timestamp', time.time())), unit='s'),
                'exit_time': pd.to_datetime(int(event_data.get('timestamp', time.time())) + 60, unit='s'),
                'asset': f"{event_data.get('chain', 'unk').upper()}_ASSET",
                'entry_price': value_eth,
                'exit_price': value_eth * 1.01, 
                'quantity': 1,
                'pnl': (value_eth * 1.01) - value_eth,
                'signal_event_hash': event_data.get('hash')
            }
            self.trades_whale.append(trade)
            # print(f"Whale watcher trade generated: {trade}") # Can be too verbose

    def _random_strategy(self, event_data):
        if random.random() < self.random_prob:
            try:
                value_wei = float(event_data.get('value', 0))
                value_eth = value_wei / 1e18
            except (ValueError, TypeError):
                value_eth = 0
            trade = {
                'entry_time': pd.to_datetime(int(event_data.get('timestamp', time.time())), unit='s'),
                'exit_time': pd.to_datetime(int(event_data.get('timestamp', time.time())) + 60, unit='s'),
                'asset': f"{event_data.get('chain', 'unk').upper()}_ASSET",
                'entry_price': value_eth,
                'exit_price': value_eth * 1.01,
                'quantity': 1,
                'pnl': (value_eth * 1.01) - value_eth,
                'signal_event_hash': event_data.get('hash')
            }
            self.trades_random.append(trade)
            # print(f"Random strategy trade generated: {trade}") # Can be too verbose

    def _process_event(self, event_data):
        # print(f"Processing event: {event_data.get('hash', 'N/A')}") # Can be too verbose
        self._whale_watcher_strategy(event_data)
        self._random_strategy(event_data)

    def run(self):
        self._connect_redis()
        print(f"Starting simulation. Polling stream '{self.stream_key}' every {self.poll_interval}s.")
        print(f"Reading with count={self.stream_read_count}, block_ms={self.stream_block_ms}")
        # region agent log
        _debug_log({"sessionId":"debug-session","runId":"run1","hypothesisId":"E","location":"simulator.py:127","message":"simulator_run_start","data":{"streamKey":self.stream_key,"lastEventId":self.last_event_id,"readCount":self.stream_read_count,"blockMs":self.stream_block_ms},"timestamp":int(time.time()*1000)})
        # endregion

        try:
            while True:
                response = self.redis_client.xread(
                    {self.stream_key: self.last_event_id},
                    count=self.stream_read_count,
                    block=self.stream_block_ms
                )

                if not response:
                    # print("No new events in stream, polling again...") # Can be too verbose
                    continue 

                stream_messages = response[0][1]
                if not stream_messages:
                    # print("Received response but no messages for stream, polling again...")
                    continue
                
                # print(f"Received {len(stream_messages)} new events.") # Can be too verbose
                for msg_id_bytes, event_data_raw in stream_messages:
                    event_data = {k.decode('utf-8'): v.decode('utf-8') for k, v in event_data_raw.items()}
                    self._process_event(event_data)
                    self.last_event_id = msg_id_bytes.decode('utf-8')
                
        except KeyboardInterrupt:
            print("Simulation stopped by user (KeyboardInterrupt).")
        except Exception as e:
            print(f"An error occurred during simulation: {e}")
        finally:
            self._save_results()
            print("Simulation finished.")

    def _save_results(self):
        if self.output_dir and not os.path.exists(self.output_dir):
            try:
                os.makedirs(self.output_dir)
                print(f"Created output directory: {self.output_dir}")
            except OSError as e:
                print(f"Error creating directory {self.output_dir}: {e}")
                # Fallback to current directory if desired, or just fail
                # For now, we'll let it fail if specific dir creation fails

        output_path_whale = os.path.join(self.output_dir, f"{self.output_basename}_whale.csv")
        output_path_random = os.path.join(self.output_dir, f"{self.output_basename}_random.csv")
        baseline_dashboard_path = os.path.join(self.output_dir, "baseline_pnl.csv")
        baseline_written = False
        
        common_columns = ['entry_time', 'exit_time', 'asset', 'entry_price', 'exit_price', 'quantity', 'pnl', 'signal_event_hash']
        if not self.trades_whale:
            print("No trades were generated by whale watcher strategy.")
            df_whale = pd.DataFrame(columns=common_columns)
        else:
            df_whale = pd.DataFrame(self.trades_whale)
        try:
            df_whale.to_csv(output_path_whale, index=False)
            print(f"Whale watcher results saved to {output_path_whale}")
            
            # If output_dir is '/results' (Docker context), also save whale results as baseline_pnl.csv for dashboard
            if self.output_dir == "/results":
                try:
                    df_whale.to_csv(baseline_dashboard_path, index=False)
                    print(f"Whale results also saved to {baseline_dashboard_path} for dashboard compatibility.")
                    baseline_written = True
                except IOError as e_dash:
                    print(f"Error saving whale results to {baseline_dashboard_path} for dashboard: {e_dash}")

        except IOError as e:
            print(f"Error saving whale watcher results to {output_path_whale}: {e}")

        if not self.trades_random:
            print("No trades were generated by random strategy.")
            df_random = pd.DataFrame(columns=common_columns)
        else:
            df_random = pd.DataFrame(self.trades_random)
        try:
            df_random.to_csv(output_path_random, index=False)
            print(f"Random strategy results saved to {output_path_random}")
        except IOError as e:
            print(f"Error saving random strategy results to {output_path_random}: {e}")
        # region agent log
        _debug_log({"sessionId":"debug-session","runId":"run1","hypothesisId":"A","location":"simulator.py:214","message":"simulator_results_saved","data":{"outputDir":self.output_dir,"outputBasename":self.output_basename,"whaleRows":len(df_whale),"randomRows":len(df_random),"whaleColumns":list(df_whale.columns),"randomColumns":list(df_random.columns),"baselinePath":baseline_dashboard_path,"baselineWritten":baseline_written},"timestamp":int(time.time()*1000)})
        # endregion

def main():
    print("Initializing Alpha Desk Simulator...")
    sim = Simulator(
        redis_url=REDIS_URL_ENV,
        stream_key=REDIS_STREAM_KEY_ENV,
        output_dir=OUTPUT_DIR_ENV,
        output_basename=OUTPUT_BASENAME_ENV,
        poll_interval=POLL_INTERVAL_SECONDS_ENV,
        stream_read_count=STREAM_READ_COUNT_ENV,
        stream_block_ms=STREAM_BLOCK_MILLISECONDS_ENV,
        whale_threshold=WHALE_THRESHOLD_ETH_ENV,
        random_prob=RANDOM_TRADE_PROB_ENV,
        strategy_params=STRATEGY_PARAMS_ENV
    )
    sim.run()

if __name__ == "__main__":
    main() 