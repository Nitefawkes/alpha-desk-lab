import os
import json
import asyncio
import argparse
import logging
import pandas as pd
from datetime import datetime, timedelta
from web3 import Web3
from dotenv import load_dotenv
import redis.asyncio as redis
import matplotlib.pyplot as plt
from typing import Dict, List, Any, Optional, Tuple

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("backtester.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Redis connection
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

class Backtester:
    """
    Backtester for Alpha Desk trading strategies
    """
    def __init__(self, config_path: str):
        """
        Initialize the backtester
        
        Args:
            config_path: Path to backtest configuration file
        """
        # Load configuration
        with open(config_path, 'r') as f:
            self.config = json.load(f)
        
        logger.info(f"Loaded backtest configuration: {self.config['name']}")
        
        # Initialize web3 connections
        self.web3_connections = {}
        for network_name, rpc_url in self.config.get("rpc_urls", {}).items():
            if rpc_url:
                network_id = self._get_network_id(network_name)
                self.web3_connections[network_id] = Web3(Web3.HTTPProvider(rpc_url))
                logger.info(f"Initialized Web3 connection for {network_name}")
        
        # Initialize results storage
        self.results = {
            "alerts": [],
            "classifications": [],
            "actions": [],
            "trades": [],
            "portfolio": {
                "initial_balance": self.config.get("initial_balance_usd", 10000),
                "final_balance": self.config.get("initial_balance_usd", 10000),
                "trades": 0,
                "win_rate": 0,
                "profit_loss": 0,
                "sharpe_ratio": 0,
                "max_drawdown": 0,
                "daily_returns": []
            }
        }
    
    def _get_network_id(self, network_name: str) -> int:
        """
        Convert network name to ID
        """
        network_map = {
            "ethereum": 1,
            "arbitrum": 42161,
            "bsc": 56
        }
        return network_map.get(network_name.lower(), 1)
    
    async def _fetch_historical_blocks(self, start_block: int, end_block: int, network_id: int) -> List[Dict[str, Any]]:
        """
        Fetch historical blocks for replay
        """
        logger.info(f"Fetching blocks {start_block} to {end_block} on network {network_id}")
        
        # This is a placeholder - in a real implementation:
        # 1. Use Tenderly, Alchemy, or similar service to fetch historical blocks
        # 2. Or use a local archive node to query the data
        
        # For now, we'll simulate blocks with random data
        blocks = []
        web3 = self.web3_connections.get(network_id)
        
        if not web3:
            logger.error(f"No Web3 connection for network {network_id}")
            return blocks
        
        # In a real implementation, we would fetch actual historical blocks
        # Here we're just simulating with the current block as a placeholder
        try:
            latest_block = web3.eth.get_block('latest')
            
            # Simulate blocks by modifying the latest block data
            for i in range(start_block, end_block + 1):
                simulated_block = dict(latest_block)
                simulated_block['number'] = i
                simulated_block['timestamp'] = int(datetime.now().timestamp()) - (end_block - i) * 15
                blocks.append(simulated_block)
                
                # Add some progress indication
                if (i - start_block) % 100 == 0:
                    logger.info(f"Fetched {i - start_block} of {end_block - start_block} blocks")
            
            return blocks
        
        except Exception as e:
            logger.error(f"Error fetching blocks: {str(e)}")
            return blocks
    
    async def _replay_block(self, block: Dict[str, Any], network_id: int) -> List[Dict[str, Any]]:
        """
        Replay a single block through Alpha Desk pipeline
        """
        # In a real implementation, this would:
        # 1. Process the block and transactions through Forta bot handlers
        # 2. Generate alerts based on the bot logic
        # 3. Pass these alerts through the pipeline
        
        # For now, we'll generate simulated alerts at random intervals
        alerts = []
        
        # Every ~20 blocks, simulate an alert
        if block['number'] % 20 == 0:
            alert = {
                "id": f"sim-alert-{block['number']}",
                "timestamp": block['timestamp'],
                "block_number": block['number'],
                "network": network_id,
                "source": "backtest-simulator",
                "type": "whale-movement" if block['number'] % 50 == 0 else "new-pool",
                "severity": "info",
                "name": f"Simulated Alert {block['number']}",
                "description": f"Simulated alert for block {block['number']}",
                "metadata": {
                    "value_usd": 500000 + (block['number'] % 1000) * 1000,
                    "token_address": f"0x{block['number']:040x}",
                    "direction": "buy" if block['number'] % 3 != 0 else "sell",
                    "transaction_hash": f"0x{block['number']:064x}"
                }
            }
            alerts.append(alert)
        
        return alerts
    
    async def _process_alert(self, alert: Dict[str, Any]) -> Dict[str, Any]:
        """
        Simulate alert processing through the AI Ranker
        """
        # Simulated classification
        # In a real implementation, this would call the actual AI Ranker logic
        
        classification = {
            "alert_id": alert["id"],
            "ml_classification": "HIGH_OPPORTUNITY" if alert["metadata"]["value_usd"] > 800000 else "LOW_OPPORTUNITY",
            "ml_confidence": 0.7 + (alert["metadata"]["value_usd"] % 300000) / 1000000,
            "heuristic_classification": "HIGH_OPPORTUNITY" if "buy" in alert["metadata"]["direction"] else "LOW_OPPORTUNITY",
            "heuristic_confidence": 0.65 + (alert["metadata"]["value_usd"] % 500000) / 1000000,
            "llm_classification": "HIGH_OPPORTUNITY" if alert["metadata"]["value_usd"] > 700000 and "buy" in alert["metadata"]["direction"] else "LOW_OPPORTUNITY",
            "llm_reasoning": "Large value movement in buy direction indicates potential profit opportunity",
            "final_classification": "HIGH_OPPORTUNITY" if alert["metadata"]["value_usd"] > 750000 and "buy" in alert["metadata"]["direction"] else "LOW_OPPORTUNITY",
            "processing_time_ms": 350 + (alert["metadata"]["value_usd"] % 100),
            "timestamp": alert["timestamp"]
        }
        
        # For "HIGH_OPPORTUNITY" alerts, simulate rule matching and action generation
        if classification["final_classification"] == "HIGH_OPPORTUNITY":
            action = {
                "id": f"action-{alert['id']}",
                "alertId": alert["id"],
                "ruleId": "rule:whale-buy" if "whale" in alert["type"] else "rule:new-pool-high-conf",
                "type": "TRADE",
                "direction": "SAME" if "whale" in alert["type"] else "BUY",
                "sizeUsd": min(1000 + (alert["metadata"]["value_usd"] % 1000), 2000),
                "maxSlippage": 0.5,
                "ttlSeconds": 300,
                "timestamp": alert["timestamp"]
            }
            
            # Add the simulated action to results
            self.results["actions"].append(action)
            
            # Simulate trade execution
            trade_result = await self._simulate_trade(action, alert)
            
            # Add the simulated trade to results
            self.results["trades"].append(trade_result)
            
            # Update portfolio with trade result
            if trade_result["status"] == "COMPLETED":
                self.results["portfolio"]["trades"] += 1
                
                # Simple P&L simulation for backtest
                profit_percent = 0.02 if alert["metadata"]["direction"] == "buy" else -0.01
                profit_usd = action["sizeUsd"] * profit_percent
                
                # Update portfolio balance
                self.results["portfolio"]["profit_loss"] += profit_usd
                self.results["portfolio"]["final_balance"] += profit_usd
                
                # Add to daily returns for Sharpe calculation
                trade_date = datetime.fromtimestamp(alert["timestamp"]).strftime("%Y-%m-%d")
                self.results["portfolio"]["daily_returns"].append({
                    "date": trade_date,
                    "return": profit_percent
                })
        
        return classification
    
    async def _simulate_trade(self, action: Dict[str, Any], alert: Dict[str, Any]) -> Dict[str, Any]:
        """
        Simulate trade execution
        """
        # Simulated trade result
        # In a real implementation, this would simulate market conditions more accurately
        
        # 90% of trades succeed, 10% fail (e.g., due to slippage, gas issues, etc.)
        success = (int(action["id"][-1], 16) % 10) != 0
        
        trade_result = {
            "action_id": action["id"],
            "alert_id": alert["id"],
            "network_id": alert["network"],
            "direction": action["direction"] if action["direction"] != "SAME" else alert["metadata"]["direction"],
            "size_usd": action["sizeUsd"],
            "token_address": alert["metadata"]["token_address"],
            "timestamp": action["timestamp"],
            "status": "COMPLETED" if success else "FAILED",
            "tx_hash": f"0x{action['id'][-8:]:064x}" if success else None,
            "execution_time_ms": 1500 + (action["sizeUsd"] % 100),
            "slippage_percent": 0.2 + (action["sizeUsd"] % 10) / 100 if success else None,
            "gas_cost_usd": 5 + (action["sizeUsd"] % 10) / 2 if success else None
        }
        
        if not success:
            trade_result["error"] = "Simulation: Transaction reverted due to price movement"
        
        return trade_result
    
    async def run(self) -> Dict[str, Any]:
        """
        Run the backtest
        """
        logger.info(f"Starting backtest: {self.config['name']}")
        start_time = datetime.now()
        
        # Iterate through each network in the configuration
        for network_config in self.config.get("networks", []):
            network_id = self._get_network_id(network_config["name"])
            start_block = network_config["start_block"]
            end_block = network_config["end_block"]
            
            logger.info(f"Processing network {network_config['name']} (ID: {network_id})")
            
            # Fetch historical blocks
            blocks = await self._fetch_historical_blocks(start_block, end_block, network_id)
            
            # Process each block
            for block in blocks:
                # Replay block and generate alerts
                alerts = await self._replay_block(block, network_id)
                
                # Store and process alerts
                for alert in alerts:
                    self.results["alerts"].append(alert)
                    
                    # Process alert through AI Ranker
                    classification = await self._process_alert(alert)
                    self.results["classifications"].append(classification)
        
        # Calculate performance metrics
        self._calculate_performance_metrics()
        
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        logger.info(f"Backtest completed in {duration:.2f} seconds")
        logger.info(f"Processed {len(self.results['alerts'])} alerts")
        logger.info(f"Generated {len(self.results['actions'])} actions")
        logger.info(f"Simulated {len(self.results['trades'])} trades")
        logger.info(f"Final P&L: ${self.results['portfolio']['profit_loss']:.2f}")
        
        return self.results
    
    def _calculate_performance_metrics(self) -> None:
        """
        Calculate performance metrics for the backtest
        """
        trades = self.results["trades"]
        
        # Win rate
        successful_trades = [t for t in trades if t["status"] == "COMPLETED"]
        profitable_trades = [t for t in successful_trades if self.results["portfolio"]["profit_loss"] > 0]
        
        if successful_trades:
            self.results["portfolio"]["win_rate"] = len(profitable_trades) / len(successful_trades)
        
        # Group returns by day for drawdown and Sharpe calculation
        daily_returns_df = pd.DataFrame(self.results["portfolio"]["daily_returns"])
        if not daily_returns_df.empty:
            # Aggregate multiple trades in the same day
            daily_returns_df = daily_returns_df.groupby("date")["return"].sum().reset_index()
            
            # Calculate drawdown
            cumulative_returns = (1 + daily_returns_df["return"]).cumprod()
            peak = cumulative_returns.expanding().max()
            drawdown = (cumulative_returns / peak) - 1
            self.results["portfolio"]["max_drawdown"] = drawdown.min()
            
            # Calculate Sharpe ratio (simplified, assuming risk-free rate of 0)
            if len(daily_returns_df) > 1:
                sharpe = daily_returns_df["return"].mean() / daily_returns_df["return"].std() * (252 ** 0.5)  # Annualized
                self.results["portfolio"]["sharpe_ratio"] = sharpe
    
    def save_results(self, output_path: str) -> None:
        """
        Save backtest results to a file
        """
        with open(output_path, 'w') as f:
            json.dump(self.results, f, indent=2)
        
        logger.info(f"Saved results to {output_path}")
    
    def plot_results(self, output_path: str = None) -> None:
        """
        Plot backtest results
        """
        daily_returns_df = pd.DataFrame(self.results["portfolio"]["daily_returns"])
        
        if daily_returns_df.empty:
            logger.warning("No trade data available for plotting")
            return
        
        # Aggregate multiple trades in the same day
        daily_returns_df = daily_returns_df.groupby("date")["return"].sum().reset_index()
        daily_returns_df["date"] = pd.to_datetime(daily_returns_df["date"])
        daily_returns_df = daily_returns_df.sort_values("date")
        
        # Calculate cumulative returns
        daily_returns_df["cumulative_return"] = (1 + daily_returns_df["return"]).cumprod() - 1
        
        # Create plot
        plt.figure(figsize=(12, 8))
        
        # Plot cumulative returns
        plt.subplot(2, 1, 1)
        plt.plot(daily_returns_df["date"], daily_returns_df["cumulative_return"] * 100)
        plt.title("Cumulative Returns (%)")
        plt.grid(True)
        
        # Plot daily returns
        plt.subplot(2, 1, 2)
        plt.bar(daily_returns_df["date"], daily_returns_df["return"] * 100)
        plt.title("Daily Returns (%)")
        plt.grid(True)
        
        plt.tight_layout()
        
        if output_path:
            plt.savefig(output_path)
            logger.info(f"Saved plot to {output_path}")
        else:
            plt.show()

async def main():
    """
    Main entry point for backtester
    """
    parser = argparse.ArgumentParser(description="Alpha Desk Backtester")
    parser.add_argument("--config", type=str, required=True, help="Path to backtest configuration file")
    parser.add_argument("--output", type=str, default="backtest_results.json", help="Path to save results")
    parser.add_argument("--plot", type=str, default=None, help="Path to save performance plot")
    
    args = parser.parse_args()
    
    # Create and run backtester
    backtester = Backtester(args.config)
    results = await backtester.run()
    
    # Save results
    backtester.save_results(args.output)
    
    # Plot results if requested
    if args.plot:
        backtester.plot_results(args.plot)
    else:
        backtester.plot_results()

if __name__ == "__main__":
    asyncio.run(main())