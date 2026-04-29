import calculateMetrics from "@/lib/calculateMetrics";

export default async function MetricsPage() {
  const metrics = await calculateMetrics();

  return (
    <main className="flex min-h-screen flex-col items-center justify-start p-6 bg-gray-50">
      <h1 className="text-3xl font-bold mb-8 text-gray-800">Baseline Strategy Metrics</h1>

      {metrics.error && (
        <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded relative mb-6" role="alert">
          <strong className="font-bold">Error: </strong>
          <span className="block sm:inline">{metrics.error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 w-full max-w-4xl">
        <div className="bg-white p-6 rounded-lg shadow">
          <h2 className="text-xl font-semibold text-gray-700 mb-2">Total Trades</h2>
          <p className="text-3xl font-bold text-blue-600">{metrics.total_trades}</p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow">
          <h2 className="text-xl font-semibold text-gray-700 mb-2">Win Rate</h2>
          <p className="text-3xl font-bold text-green-600">{metrics.win_rate_percentage}%</p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow">
          <h2 className="text-xl font-semibold text-gray-700 mb-2">Average PnL / Trade</h2>
          <p className="text-3xl font-bold text-purple-600">{metrics.average_pnl_per_trade}</p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow">
          <h2 className="text-xl font-semibold text-gray-700 mb-2">Cumulative PnL</h2>
          <p className="text-3xl font-bold text-indigo-600">{metrics.cumulative_pnl}</p>
        </div>
        <div className="bg-white p-6 rounded-lg shadow md:col-span-2">
          <h2 className="text-xl font-semibold text-gray-700 mb-2">Max Drawdown</h2>
          <p className="text-3xl font-bold text-red-600">{metrics.max_drawdown_percentage}%</p>
        </div>
      </div>

       <p className="mt-8 text-sm text-gray-500">
        Metrics calculated from: <code>{process.env.RESULTS_CSV_PATH || '/results/baseline_pnl.csv'}</code>
      </p>
    </main>
  );
} 