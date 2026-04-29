import fs from 'fs/promises';
import path from 'path';
import Papa from 'papaparse';

interface TradeData {
  entry_timestamp: number;
  exit_timestamp: number;
  entry_price: number;
  exit_price: number;
  pnl: number;
  cumulative_pnl: number;
  entry_hash: string;
  exit_hash: string;
  entry_datetime_utc?: string; // Optional from simulator
  exit_datetime_utc?: string; // Optional from simulator
}

interface CalculatedMetrics {
    total_trades: number;
    win_rate_percentage: number;
    average_pnl_per_trade: number;
    cumulative_pnl: number;
    max_drawdown_percentage: number;
    error?: string;
}

// Path to the results CSV - assuming it's mounted/accessible
// Docker volume mount will place results in /results inside the container
const CSV_PATH = process.env.RESULTS_CSV_PATH || '/results/baseline_pnl.csv'; 

async function calculateMetrics(): Promise<CalculatedMetrics> {
    try {
        await fs.access(CSV_PATH); // Check if file exists
    } catch (e) {
        console.warn(`Metrics CSV not found at ${CSV_PATH}`);
        // #region agent log
        fetch('http://127.0.0.1:7242/ingest/6c65a4d9-da9b-409a-9aa1-3cbcdea28dd0',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sessionId:'debug-session',runId:'run1',hypothesisId:'C',location:'calculateMetrics.ts:38',message:'metrics_csv_missing',data:{csvPath:CSV_PATH},timestamp:Date.now()})}).catch(()=>{});
        // #endregion
        return { 
            total_trades: 0, 
            win_rate_percentage: 0, 
            average_pnl_per_trade: 0,
            cumulative_pnl: 0,
            max_drawdown_percentage: 0,
            error: `Results file not found at ${CSV_PATH}`
        };
    }

    try {
        const csvFileContent = await fs.readFile(CSV_PATH, 'utf-8');
        const parseResult = Papa.parse<TradeData>(csvFileContent, {
            header: true,
            skipEmptyLines: true,
            dynamicTyping: true, // Automatically convert numbers
        });

        const trades = parseResult.data;
        // #region agent log
        fetch('http://127.0.0.1:7242/ingest/6c65a4d9-da9b-409a-9aa1-3cbcdea28dd0',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sessionId:'debug-session',runId:'run1',hypothesisId:'A',location:'calculateMetrics.ts:59',message:'metrics_csv_parsed',data:{csvPath:CSV_PATH,tradeCount:trades.length,columns:trades[0] ? Object.keys(trades[0]) : [],hasCumulativePnl:trades[0] ? Object.prototype.hasOwnProperty.call(trades[0],'cumulative_pnl') : false},timestamp:Date.now()})}).catch(()=>{});
        // #endregion

        if (parseResult.errors.length > 0) {
            console.error("CSV Parsing errors:", parseResult.errors);
            // Attempt to use data anyway if possible
        }

        if (!trades || trades.length === 0) {
            return { total_trades: 0, win_rate_percentage: 0, average_pnl_per_trade: 0, cumulative_pnl: 0, max_drawdown_percentage: 0 };
        }

        const totalTrades = trades.length;
        const winningTrades = trades.filter((trade: TradeData) => trade.pnl > 0).length;
        const winRatePercentage = totalTrades > 0 ? (winningTrades / totalTrades) * 100 : 0;
        
        const totalPnl = trades.reduce((sum: number, trade: TradeData) => sum + (trade.pnl || 0), 0);
        const averagePnlPerTrade = totalTrades > 0 ? totalPnl / totalTrades : 0;

        const cumulativePnl = trades[trades.length - 1]?.cumulative_pnl ?? 0;

        // Calculate Max Drawdown
        let peakPnl = 0;
        let maxDrawdown = 0;
        for (const trade of trades) {
            const currentCumulativePnl = (trade as TradeData).cumulative_pnl || 0;
            if (currentCumulativePnl > peakPnl) {
                peakPnl = currentCumulativePnl;
            }
            const drawdown = peakPnl - currentCumulativePnl;
            if (drawdown > maxDrawdown) {
                maxDrawdown = drawdown;
            }
        }
        // Max drawdown percentage relative to the peak PnL achieved
        const maxDrawdownPercentage = peakPnl > 0 ? (maxDrawdown / peakPnl) * 100 : 0; 

        return {
            total_trades: totalTrades,
            win_rate_percentage: parseFloat(winRatePercentage.toFixed(2)),
            average_pnl_per_trade: parseFloat(averagePnlPerTrade.toFixed(4)),
            cumulative_pnl: parseFloat(cumulativePnl.toFixed(4)),
            max_drawdown_percentage: parseFloat(maxDrawdownPercentage.toFixed(2)),
        };

    } catch (error) {
        console.error("Error calculating metrics:", error);
        return {
             total_trades: 0, 
             win_rate_percentage: 0, 
             average_pnl_per_trade: 0, 
             cumulative_pnl: 0,
             max_drawdown_percentage: 0,
             error: 'Error processing results file.' 
        };
    }
}

export default calculateMetrics; 