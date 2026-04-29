# Alpha Desk - Simulator Service

import os
import time
import pandas as pd
import redis
import json
import random

# --- Configuration ---
REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379')
REDIS_STREAM_KEY = os.environ.get('REDIS_STREAM_KEY', 'historical-tx')
OUTPUT_CSV_PATH = os.environ.get('OUTPUT_CSV_PATH', '../../results/baseline_pnl.csv') # Relative to services/simulator/
POLL_INTERVAL_SECONDS = int(os.environ.get('POLL_INTERVAL_SECONDS', '5'))
STREAM_READ_COUNT = int(os.environ.get('STREAM_READ_COUNT', '100'))
STREAM_BLOCK_MILLISECONDS = int(os.environ.get('STREAM_BLOCK_MILLISECONDS', '5000')) # Wait 5s for new messages

# --- Whale Watcher Strategy Config ---
WHALE_THRESHOLD_ETH = 100  # Hardcoded for now; TODO: make configurable
# --- Random Strategy Config ---
RANDOM_TRADE_PROB = 0.1  # 10% chance per event

# Placeholder for strategy parameters - to be enhanced
STRATEGY_PARAMS = {
    "dummy_param": "dummy_value"
}

class Simulator:
    def __init__(self, redis_url, stream_key, output_path, strategy_params):
        self.redis_client = redis.from_url(redis_url)
        self.stream_key = stream_key
        self.output_path = output_path
        self.strategy_params = strategy_params
        self.last_event_id = '0-0' # Start reading from the beginning of the stream
        self.trades_whale = []
        self.trades_random = []
        print(f"Simulator initialized. Reading from Redis stream '{stream_key}'. Outputting to '{output_path}'.")
        print(f"Strategy parameters: {strategy_params}")

    def _connect_redis(self):
        try:
            self.redis_client.ping()
            print("Connected to Redis.")
        except redis.exceptions.ConnectionError as e:
            print(f"Error connecting to Redis: {e}")
            # Potentially retry or exit
            raise

    def _whale_watcher_strategy(self, event_data):
        """Generate a trade if value (ETH) >= WHALE_THRESHOLD_ETH."""
        try:
            value_wei = float(event_data.get('value', 0))
            value_eth = value_wei / 1e18
        except (ValueError, TypeError):
            value_eth = 0
        if value_eth >= WHALE_THRESHOLD_ETH:
            trade = {
                'entry_time': pd.to_datetime(int(event_data.get('timestamp', time.time())), unit='s'),
                'exit_time': pd.to_datetime(int(event_data.get('timestamp', time.time())) + 60, unit='s'), # Exit 1 min later
                'asset': f"{event_data.get('chain', 'unk').upper()}_ASSET",
                'entry_price': value_eth,
                'exit_price': value_eth * 1.01, # Dummy 1% profit
                'quantity': 1,
                'pnl': (value_eth * 1.01) - value_eth,
                'signal_event_hash': event_data.get('hash')
            }
            self.trades_whale.append(trade)
            print(f"Whale watcher trade generated: {trade}")

    def _random_strategy(self, event_data):
        """Generate a trade with a fixed probability per event (A/B test baseline)."""
        if random.random() < RANDOM_TRADE_PROB:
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
                'exit_price': value_eth * 1.01, # Dummy 1% profit
                'quantity': 1,
                'pnl': (value_eth * 1.01) - value_eth,
                'signal_event_hash': event_data.get('hash')
            }
            self.trades_random.append(trade)
            print(f"Random strategy trade generated: {trade}")

    def _process_event(self, event_data):
        """A/B test: run both whale watcher and random strategies."""
        print(f"Processing event: {event_data.get('hash', 'N/A')}")
        self._whale_watcher_strategy(event_data)
        self._random_strategy(event_data)

    def run(self):
        self._connect_redis()
        print(f"Starting simulation. Polling stream '{self.stream_key}' every {POLL_INTERVAL_SECONDS}s.")
        print(f"Reading with count={STREAM_READ_COUNT}, block_ms={STREAM_BLOCK_MILLISECONDS}")

        try:
            while True:
                # XREAD from Redis stream
                # BLOCK <milliseconds> COUNT <count> STREAMS <key> <id>
                response = self.redis_client.xread(
                    {self.stream_key: self.last_event_id},
                    count=STREAM_READ_COUNT,
                    block=STREAM_BLOCK_MILLISECONDS
                )

                if not response: # Timeout, no new messages
                    print("No new events in stream, polling again...")
                    # Check if we should stop (e.g., a signal or after a certain idle time)
                    # For now, it runs indefinitely if stream is empty
                    continue 

                stream_messages = response[0][1] # Messages for our key
                if not stream_messages:
                    print("Received response but no messages for stream, polling again...")
                    continue
                
                print(f"Received {len(stream_messages)} new events.")
                for msg_id, event_data_raw in stream_messages:
                    # Decode event data (assuming it's stored as flat key-value pairs)
                    # Convert bytes to string for keys and values
                    event_data = {k.decode('utf-8'): v.decode('utf-8') for k, v in event_data_raw.items()}
                    self._process_event(event_data)
                    self.last_event_id = msg_id.decode('utf-8')
                
                # Optional: Save intermediate results or check for stop condition

        except KeyboardInterrupt:
            print("Simulation stopped by user (KeyboardInterrupt).")
        except Exception as e:
            print(f"An error occurred during simulation: {e}")
        finally:
            self._save_results()
            print("Simulation finished.")

    def _save_results(self):
        # Save whale watcher results
        if not self.trades_whale:
            print("No trades were generated by whale watcher strategy.")
            df_whale = pd.DataFrame(columns=['entry_time', 'exit_time', 'asset', 'entry_price', 'exit_price', 'quantity', 'pnl', 'signal_event_hash'])
        else:
            df_whale = pd.DataFrame(self.trades_whale)
        output_path_whale = self.output_path.replace('.csv', '_whale.csv')
        output_dir_whale = os.path.dirname(output_path_whale)
        if output_dir_whale and not os.path.exists(output_dir_whale):
            os.makedirs(output_dir_whale)
            print(f"Created output directory: {output_dir_whale}")
        df_whale.to_csv(output_path_whale, index=False)
        print(f"Whale watcher results saved to {output_path_whale}")

        # Save random strategy results
        if not self.trades_random:
            print("No trades were generated by random strategy.")
            df_random = pd.DataFrame(columns=['entry_time', 'exit_time', 'asset', 'entry_price', 'exit_price', 'quantity', 'pnl', 'signal_event_hash'])
        else:
            df_random = pd.DataFrame(self.trades_random)
        output_path_random = self.output_path.replace('.csv', '_random.csv')
        output_dir_random = os.path.dirname(output_path_random)
        if output_dir_random and not os.path.exists(output_dir_random):
            os.makedirs(output_dir_random)
            print(f"Created output directory: {output_dir_random}")
        df_random.to_csv(output_path_random, index=False)
        print(f"Random strategy results saved to {output_path_random}")

def main():
    print("Initializing Alpha Desk Simulator...")
    # TODO: Load strategy_params from a config file or command-line arguments
    sim = Simulator(
        redis_url=REDIS_URL,
        stream_key=REDIS_STREAM_KEY,
        output_path=OUTPUT_CSV_PATH,
        strategy_params=STRATEGY_PARAMS
    )
    sim.run()

if __name__ == "__main__":
    main() 