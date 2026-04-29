import pytest
import pandas as pd
from unittest.mock import MagicMock, call
import os
from ..simulator import Simulator, WHALE_THRESHOLD_ETH, RANDOM_TRADE_PROB

@pytest.fixture
def simulator_instance(mocker):
    """Provides a Simulator instance with mocked Redis."""
    mocker.patch('redis.from_url') # Mock Redis connection
    sim = Simulator(redis_url='mock_url', stream_key='mock_key', output_path='mock_path.csv', strategy_params={})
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
        'value': str(WHALE_THRESHOLD_ETH * 1e18) # Exactly at threshold
    }
    simulator_instance._whale_watcher_strategy(event_data)
    assert len(simulator_instance.trades_whale) == 1
    trade = simulator_instance.trades_whale[0]
    assert trade['signal_event_hash'] == '0x123'
    assert trade['entry_price'] == WHALE_THRESHOLD_ETH

def test_whale_watcher_no_trade_when_value_below_threshold(simulator_instance):
    event_data = {
        'hash': '0x124',
        'timestamp': '1678886400',
        'chain': 'eth',
        'value': str((WHALE_THRESHOLD_ETH - 1) * 1e18)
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
    assert len(simulator_instance.trades_whale) == 0 # Should not trade if value is missing

def test_whale_watcher_handles_invalid_value(simulator_instance):
    event_data = {
        'hash': '0x126',
        'timestamp': '1678886400',
        'chain': 'eth',
        'value': 'not_a_number'
    }
    simulator_instance._whale_watcher_strategy(event_data)
    assert len(simulator_instance.trades_whale) == 0 # Should not trade if value is invalid

# --- Tests for _random_strategy --- 

def test_random_strategy_trade_when_random_below_prob(simulator_instance, mocker):
    mocker.patch('random.random', return_value=RANDOM_TRADE_PROB - 0.01) # Ensure trade
    event_data = {
        'hash': '0x201',
        'timestamp': '1678886400',
        'chain': 'eth',
        'value': str(1 * 1e18) # Dummy value for price calculation
    }
    simulator_instance._random_strategy(event_data)
    assert len(simulator_instance.trades_random) == 1
    trade = simulator_instance.trades_random[0]
    assert trade['signal_event_hash'] == '0x201'
    assert trade['entry_price'] == 1

def test_random_strategy_no_trade_when_random_above_prob(simulator_instance, mocker):
    mocker.patch('random.random', return_value=RANDOM_TRADE_PROB + 0.01) # Ensure no trade
    event_data = {
        'hash': '0x202',
        'timestamp': '1678886400',
        'chain': 'eth',
        'value': '1000000000000000000'
    }
    simulator_instance._random_strategy(event_data)
    assert len(simulator_instance.trades_random) == 0

def test_random_strategy_handles_missing_value_for_price(simulator_instance, mocker):
    mocker.patch('random.random', return_value=RANDOM_TRADE_PROB - 0.01) # Ensure trade attempt
    event_data = {
        'hash': '0x203',
        'timestamp': '1678886400',
        'chain': 'eth'
        # 'value' is missing
    }
    simulator_instance._random_strategy(event_data)
    assert len(simulator_instance.trades_random) == 1
    assert simulator_instance.trades_random[0]['entry_price'] == 0 # Default to 0 if value missing

# --- Tests for _process_event --- 

def test_process_event_calls_both_strategies(simulator_instance, mocker):
    # Spy on the strategy methods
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
def populated_simulator(simulator_instance):
    """Provides a Simulator instance with some sample trades."""
    simulator_instance.trades_whale = [
        {'entry_time': pd.Timestamp('2023-01-01 00:00:00'), 'exit_time': pd.Timestamp('2023-01-01 00:01:00'), 'asset': 'ETH_ASSET', 'entry_price': 100, 'exit_price': 101, 'quantity': 1, 'pnl': 1, 'signal_event_hash': '0xa1'},
    ]
    simulator_instance.trades_random = [
        {'entry_time': pd.Timestamp('2023-01-01 00:02:00'), 'exit_time': pd.Timestamp('2023-01-01 00:03:00'), 'asset': 'ETH_ASSET', 'entry_price': 10, 'exit_price': 10.1, 'quantity': 1, 'pnl': 0.1, 'signal_event_hash': '0xb1'},
    ]
    return simulator_instance

def test_save_results_creates_directories_and_files(populated_simulator, mocker):
    mock_to_csv = mocker.patch('pandas.DataFrame.to_csv')
    mocker.patch('os.path.exists', return_value=False) # Simulate directory does not exist
    mock_makedirs = mocker.patch('os.makedirs')

    populated_simulator.output_path = 'results/test_output.csv' # Use a nested path
    populated_simulator._save_results()

    # Check directory creation (once for each unique dir if paths were different, here it's the same base)
    # In our current setup, both _whale.csv and _random.csv will be in the same 'results' dir.
    mock_makedirs.assert_any_call(os.path.dirname('results/test_output_whale.csv'))
    # If the dir is the same, makedirs would only be called once effectively if not for separate path strings
    # Let's verify it was called for the random path too, assuming the logic tries for both
    mock_makedirs.assert_any_call(os.path.dirname('results/test_output_random.csv'))

    expected_path_whale = 'results/test_output_whale.csv'
    expected_path_random = 'results/test_output_random.csv'

    # Check that to_csv was called for both dataframes with correct paths
    # Need to check calls based on the dataframe content or order if mock_to_csv is a single mock
    # For simplicity, checking call_args_list might be more robust if order is not guaranteed
    
    # Assertions for whale
    call_whale_args = None
    for c_args in mock_to_csv.call_args_list:
        df_arg = c_args.args[0]
        path_arg = c_args.args[1]
        if path_arg == expected_path_whale and len(df_arg) == 1 and df_arg.iloc[0]['signal_event_hash'] == '0xa1':
            call_whale_args = c_args
            break
    assert call_whale_args is not None, "to_csv not called correctly for whale trades"
    assert call_whale_args.kwargs['index'] == False

    # Assertions for random
    call_random_args = None
    for c_args in mock_to_csv.call_args_list:
        df_arg = c_args.args[0]
        path_arg = c_args.args[1]
        if path_arg == expected_path_random and len(df_arg) == 1 and df_arg.iloc[0]['signal_event_hash'] == '0xb1':
            call_random_args = c_args
            break
    assert call_random_args is not None, "to_csv not called correctly for random trades"
    assert call_random_args.kwargs['index'] == False

def test_save_results_handles_empty_trades(simulator_instance, mocker):
    mock_to_csv = mocker.patch('pandas.DataFrame.to_csv')
    mocker.patch('os.path.exists', return_value=True) # Simulate directory exists
    mock_makedirs = mocker.patch('os.makedirs')

    # simulator_instance has empty trades_whale and trades_random by default from fixture
    simulator_instance.output_path = 'results/empty_output.csv'
    simulator_instance._save_results()

    mock_makedirs.assert_not_called() # Directory exists, so makedirs shouldn't be called

    expected_path_whale = 'results/empty_output_whale.csv'
    expected_path_random = 'results/empty_output_random.csv'
    expected_columns = ['entry_time', 'exit_time', 'asset', 'entry_price', 'exit_price', 'quantity', 'pnl', 'signal_event_hash']

    # Check that to_csv was called for empty whale df
    call_whale_args = None
    for c_args in mock_to_csv.call_args_list:
        df_arg, path_arg = c_args.args[0], c_args.args[1]
        if path_arg == expected_path_whale and df_arg.empty and list(df_arg.columns) == expected_columns:
            call_whale_args = c_args
            break
    assert call_whale_args is not None, "to_csv not called correctly for empty whale trades"

    # Check that to_csv was called for empty random df
    call_random_args = None
    for c_args in mock_to_csv.call_args_list:
        df_arg, path_arg = c_args.args[0], c_args.args[1]
        if path_arg == expected_path_random and df_arg.empty and list(df_arg.columns) == expected_columns:
            call_random_args = c_args
            break
    assert call_random_args is not None, "to_csv not called correctly for empty random trades"

def test_save_results_correct_filenames(simulator_instance, mocker):
    mock_to_csv = mocker.patch('pandas.DataFrame.to_csv')
    mocker.patch('os.path.exists', return_value=True)
    mocker.patch('os.makedirs')

    simulator_instance.output_path = './test_sim_results.csv' # Root level path
    simulator_instance._save_results()

    expected_path_whale = './test_sim_results_whale.csv'
    expected_path_random = './test_sim_results_random.csv'
    
    paths_called = [c_args.args[1] for c_args in mock_to_csv.call_args_list]
    assert expected_path_whale in paths_called
    assert expected_path_random in paths_called 