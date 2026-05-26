import React, { useState, useEffect } from 'react';
import { Card, cn } from '@/components/ui/Card';
import { useBackend } from '@/lib/BackendContext';

const ASSETS = [
  { a: 'EUR/USD', t: 'Forex', bp: 1.0823, sp: 0.00012 },
  { a: 'GBP/USD', t: 'Forex', bp: 1.2634, sp: 0.00015 },
  { a: 'USD/JPY', t: 'Forex', bp: 157.45, sp: 0.015 },
  { a: 'XAU/USD', t: 'Commodities', bp: 2342.50, sp: 0.35 },
  { a: 'WTI/USD', t: 'Commodities', bp: 78.23, sp: 0.03 },
  { a: 'BTC/USD', t: 'Crypto', bp: 67500, sp: 8.0 },
  { a: 'ETH/USD', t: 'Crypto', bp: 3450, sp: 0.8 },
  { a: 'SOL/USD', t: 'Crypto', bp: 172, sp: 0.05 },
];

export function MarketsModule() {
  const [filter, setFilter] = useState('All');
  const [mounted, setMounted] = useState(false);
  const { isConnected, executeTrade } = useBackend();
  const [executing, setExecuting] = useState<string | null>(null);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMounted(true);
  }, []);

  const filtered = filter === 'All' ? ASSETS : ASSETS.filter(a => a.t === filter);

  if (!mounted) return null;

  const handleExecute = async (action: 'BUY' | 'SELL', symbol: string) => {
    setExecuting(`${action}-${symbol}`);
    // Extract pure symbol without slash for MT5
    const cleanSymbol = symbol.replace('/', '');
    await executeTrade(action, cleanSymbol, 0.1); // Default to 0.1 lot
    setExecuting(null);
  };

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center">
        <h2 className="text-xl font-bold tracking-tight">Live Markets</h2>
        <div className="flex gap-2">
          {['All', 'Forex', 'Commodities', 'Crypto'].map(f => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={cn(
                "px-4 py-1.5 rounded-full text-xs font-semibold transition-all",
                filter === f
                  ? "bg-primary text-primary-foreground shadow-md"
                  : "hover:bg-[#1a2840] text-muted hover:text-foreground"
              )}
            >
              {f}
            </button>
          ))}
        </div>
      </div>

      <Card className="overflow-x-auto p-0">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-card-border/50 bg-[#0d1520]">
              <th className="px-4 py-3 text-xs font-semibold text-muted">Asset</th>
              <th className="px-4 py-3 text-xs font-semibold text-muted">Type</th>
              <th className="px-4 py-3 text-xs font-semibold text-muted">Bid</th>
              <th className="px-4 py-3 text-xs font-semibold text-muted">Ask</th>
              <th className="px-4 py-3 text-xs font-semibold text-muted">Spread</th>
              <th className="px-4 py-3 text-xs font-semibold text-muted text-center">Execute (0.1 Lot)</th>
            </tr>
          </thead>
          <tbody className="text-sm">
            {filtered.map((a, i) => {
              const ask = a.bp + a.sp;
              const isCrypto = a.t === 'Crypto';
              return (
                <tr key={i} className="hover:bg-[#1a2840] transition-colors border-b border-card-border/50 last:border-0 group">
                  <td className="px-4 py-3 font-bold">{a.a}</td>
                  <td className="px-4 py-3">
                    <span className={cn(
                      "text-[10px] font-bold px-2 py-0.5 rounded",
                      a.t === 'Forex' ? "bg-cyan-500/20 text-cyan-400" :
                      a.t === 'Crypto' ? "bg-purple-500/20 text-purple-400" :
                      "bg-amber-500/20 text-amber-400"
                    )}>
                      {a.t}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-mono text-success">{isCrypto ? a.bp.toLocaleString() : a.bp.toFixed(5)}</td>
                  <td className="px-4 py-3 font-mono text-danger">{isCrypto ? ask.toLocaleString() : ask.toFixed(5)}</td>
                  <td className="px-4 py-3 text-muted">{a.sp}</td>
                  <td className="px-4 py-3 text-center">
                    <div className="flex items-center justify-center gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
                      <button 
                        onClick={() => handleExecute('BUY', a.a)}
                        disabled={!isConnected || executing === `BUY-${a.a}`}
                        className="bg-success/20 hover:bg-success hover:text-white text-success px-3 py-1 rounded text-xs font-bold disabled:opacity-50 transition-colors"
                      >
                        {executing === `BUY-${a.a}` ? '...' : 'BUY'}
                      </button>
                      <button 
                        onClick={() => handleExecute('SELL', a.a)}
                        disabled={!isConnected || executing === `SELL-${a.a}`}
                        className="bg-danger/20 hover:bg-danger hover:text-white text-danger px-3 py-1 rounded text-xs font-bold disabled:opacity-50 transition-colors"
                      >
                        {executing === `SELL-${a.a}` ? '...' : 'SELL'}
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </Card>
      <div className="text-[11px] text-muted text-center flex items-center justify-center gap-2">
        <span className="animate-pulse w-1.5 h-1.5 bg-success rounded-full block"></span>
        Hover over an asset row to reveal Quick Execution buttons
      </div>
    </div>
  );
}
