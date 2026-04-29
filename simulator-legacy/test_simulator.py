import pytest
import pandas as pd
from unittest.mock import MagicMock, call
import os
# Adjust import to reflect that test_simulator.py is in the same directory as simulator.py
# and assuming 'simulator' might be treated as a package or tests run from its parent.
from .simulator import Simulator 

# Default values for tests, mirroring those in simulator.py or for specific test conditions
TEST_REDIS_URL = 'redis://mock_redis:6379'
TEST_STREAM_KEY = 'test-stream'
TEST_OUTPUT_DIR = 'test_results' # For tests, use a specific test output dir
TEST_OUTPUT_BASENAME = 'test_sim_output'
TEST_POLL_INTERVAL = 1
TEST_STREAM_READ_COUNT = 10
TEST_STREAM_BLOCK_MS = 100
TEST_WHALE_THRESHOLD = 50.0 # Use a distinct value for testing
TEST_RANDOM_PROB = 0.5 # Use a distinct value for testing
TEST_STRATEGY_PARAMS = {"test_param": "test_value"}

@pytest.fixture
def simulator_instance(mocker):
    """Provides a Simulator instance with mocked Redis and specific test config."""
    mocker.patch('redis.from_url') # Mock Redis connection
    # Ensure os.makedirs is mocked for _save_results if it tries to create output_dir
    mocker.patch('os.makedirs', return_value=None) 
    mocker.patch('os.path.exists', return_value=True) # Assume dir exists unless specified otherwise

    sim = Simulator(
        redis_url=TEST_REDIS_URL,
        stream_key=TEST_STREAM_KEY,
        output_dir=TEST_OUTPUT_DIR,
        output_basename=TEST_OUTPUT_BASENAME,
        poll_interval=TEST_POLL_INTERVAL,
        stream_read_count=TEST_STREAM_READ_COUNT,
        stream_block_ms=TEST_STREAM_BLOCK_MS,
        whale_threshold=TEST_WHALE_THRESHOLD,
        random_prob=TEST_RANDOM_PROB,
        strategy_params=TEST_STRATEGY_PARAMS
    )
    # Reset trade lists for each test
    sim.trades_whale = []
    sim.trades_random = []
    return sim

# --- Tests for _whale_watcher_strategy --- 

def test_whale_watcher_trade_when_value_exceeds_threshold(simulator_instance):
    event_data = {
        'hash': '0x123',
        'timestamp': '1678886400',
        'chain': 'eth',
        'value': str(simulator_instance.whale_threshold * 1e18) # Use instance threshold
    }
    simulator_instance._whale_watcher_strategy(event_data)
    assert len(simulator_instance.trades_whale) == 1
    trade = simulator_instance.trades_whale[0]
    assert trade['signal_event_hash'] == '0x123'
    assert trade['entry_price'] == simulator_instance.whale_threshold

def test_whale_watcher_no_trade_when_value_below_threshold(simulator_instance):
    event_data = {
        'hash': '0x124',
        'timestamp': '1678886400',
        'chain': 'eth',
        'value': str((simulator_instance.whale_threshold - 1) * 1e18)
    }
    simulator_instance._whale_watcher_strategy(event_data)
    assert len(simulator_instance.trades_whale) == 0

def test_whale_watcher_handles_missing_value(simulator_instance):
    event_data = {
        'hash': '0x125',
        'timestamp': '1678886400',
        'chain': 'eth'
        # 'value' is missing
    }
    simulator_instance._whale_watcher_strategy(event_data)
    assert len(simulator_instance.trades_whale) == 0

def test_whale_watcher_handles_invalid_value(simulator_instance):
    event_data = {
        'hash': '0x126',
        'timestamp': '1678886400',
        'chain': 'eth',
        'value': 'not_a_number'
    }
    simulator_instance._whale_watcher_strategy(event_data)
    assert len(simulator_instance.trades_whale) == 0

# --- Tests for _random_strategy --- 

def test_random_strategy_trade_when_random_below_prob(simulator_instance, mocker):
    # Use simulator_instance.random_prob from the instance
    mocker.patch('random.random', return_value=simulator_instance.random_prob - 0.01) 
    event_data = {
        'hash': '0x201',
        'timestamp': '1678886400',
        'chain': 'eth',
        'value': str(1 * 1e18) 
    }
    simulator_instance._random_strategy(event_data)
    assert len(simulator_instance.trades_random) == 1
    trade = simulator_instance.trades_random[0]
    assert trade['signal_event_hash'] == '0x201'
    assert trade['entry_price'] == 1

def test_random_strategy_no_trade_when_random_above_prob(simulator_instance, mocker):
    mocker.patch('random.random', return_value=simulator_instance.random_prob + 0.01)
    event_data = {
        'hash': '0x202',
        'timestamp': '1678886400',
        'chain': 'eth',
        'value': '1000000000000000000'
    }
    simulator_instance._random_strategy(event_data)
    assert len(simulator_instance.trades_random) == 0

def test_random_strategy_handles_missing_value_for_price(simulator_instance, mocker):
    mocker.patch('random.random', return_value=simulator_instance.random_prob - 0.01)
    event_data = {
        'hash': '0x203',
        'timestamp': '1678886400',
        'chain': 'eth'
        # 'value' is missing
    }
    simulator_instance._random_strategy(event_data)
    assert len(simulator_instance.trades_random) == 1
    assert simulator_instance.trades_random[0]['entry_price'] == 0

# --- Tests for _process_event --- 

def test_process_event_calls_both_strategies(simulator_instance, mocker):
    spy_whale = mocker.spy(simulator_instance, '_whale_watcher_strategy')
    spy_random = mocker.spy(simulator_instance, '_random_strategy')
    event_data = {
        'hash': '0x301',
        'timestamp': '1678886400',
        'chain': 'eth',
        'value': str(1 * 1e18)
    }
    simulator_instance._process_event(event_data)
    spy_whale.assert_called_once_with(event_data)
    spy_random.assert_called_once_with(event_data)

# --- Tests for _save_results --- 

@pytest.fixture
def populated_simulator(simulator_instance): # simulator_instance is already configured with test paths
    simulator_instance.trades_whale = [
        {'entry_time': pd.Timestamp('2023-01-01 00:00:00'), 'exit_time': pd.Timestamp('2023-01-01 00:01:00'), 'asset': 'ETH_ASSET', 'entry_price': 100, 'exit_price': 101, 'quantity': 1, 'pnl': 1, 'signal_event_hash': '0xa1'},
    ]
    simulator_instance.trades_random = [
        {'entry_time': pd.Timestamp('2023-01-01 00:02:00'), 'exit_time': pd.Timestamp('2023-01-01 00:03:00'), 'asset': 'ETH_ASSET', 'entry_price': 10, 'exit_price': 10.1, 'quantity': 1, 'pnl': 0.1, 'signal_event_hash': '0xb1'},
    ]
    return simulator_instance

def test_save_results_creates_directories_and_files(populated_simulator, mocker):
    mock_to_csv = mocker.patch('pandas.DataFrame.to_csv')
    # Simulate directory does not exist for this specific test
    mocker.patch('os.path.exists', return_value=False) 
    mock_makedirs = mocker.patch('os.makedirs') # Ensure this is fresh for the test

    populated_simulator._save_results()

    # Check directory creation for the specific output_dir of the instance
    mock_makedirs.assert_any_call(populated_simulator.output_dir)
    # Since both files go to the same dir, one call to makedirs for that dir is enough
    # If output_dir was None or '', different assertions might be needed

    expected_path_whale = os.path.join(populated_simulator.output_dir, f"{populated_simulator.output_basename}_whale.csv")
    expected_path_random = os.path.join(populated_simulator.output_dir, f"{populated_simulator.output_basename}_random.csv")
    
    # Check calls to to_csv
    call_args_list = mock_to_csv.call_args_list
    
    whale_saved_correctly = any(
        c.args[1] == expected_path_whale and 
        not c.args[0].empty and 
        c.args[0].iloc[0]['signal_event_hash'] == '0xa1' and 
        c.kwargs['index'] == False 
        for c in call_args_list
    )
    assert whale_saved_correctly, "Whale trades CSV not saved correctly"

    random_saved_correctly = any(
        c.args[1] == expected_path_random and 
        not c.args[0].empty and 
        c.args[0].iloc[0]['signal_event_hash'] == '0xb1' and 
        c.kwargs['index'] == False 
        for c in call_args_list
    )
    assert random_saved_correctly, "Random trades CSV not saved correctly"

def test_save_results_handles_empty_trades(simulator_instance, mocker): # Uses base simulator_instance
    mock_to_csv = mocker.patch('pandas.DataFrame.to_csv')
    # For this test, explicitly set trades to empty if not already by fixture (it is)
    simulator_instance.trades_whale = []
    simulator_instance.trades_random = []
    
    # Simulate directory already exists
    mocker.patch('os.path.exists', return_value=True)
    mock_makedirs = mocker.patch('os.makedirs')

    simulator_instance._save_results()

    mock_makedirs.assert_not_called()

    expected_path_whale = os.path.join(simulator_instance.output_dir, f"{simulator_instance.output_basename}_whale.csv")
    expected_path_random = os.path.join(simulator_instance.output_dir, f"{simulator_instance.output_basename}_random.csv")
    expected_columns = ['entry_time', 'exit_time', 'asset', 'entry_price', 'exit_price', 'quantity', 'pnl', 'signal_event_hash']

    # Check that to_csv was called for empty whale df
    whale_empty_saved_correctly = any(
        c.args[1] == expected_path_whale and
        c.args[0].empty and
        list(c.args[0].columns) == expected_columns and
        c.kwargs['index'] == False
        for c in mock_to_csv.call_args_list
    )
    assert whale_empty_saved_correctly, "Empty whale trades CSV not saved correctly"

    # Check that to_csv was called for empty random df
    random_empty_saved_correctly = any(
        c.args[1] == expected_path_random and
        c.args[0].empty and
        list(c.args[0].columns) == expected_columns and
        c.kwargs['index'] == False
        for c in mock_to_csv.call_args_list
    )
    assert random_empty_saved_correctly, "Empty random trades CSV not saved correctly"

# test_save_results_correct_filenames can be removed or adapted if it's redundant
# The current tests for _save_results cover filename generation via os.path.join and basename logic. 