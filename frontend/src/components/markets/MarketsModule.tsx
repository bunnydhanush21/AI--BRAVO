import React, { useState } from 'react';
import { Card, cn } from '@/components/ui/Card';

const FILTERS = ['All', 'Forex', 'Commodities', 'Crypto'];

const MOCK_DATA = [
  { asset: 'EUR/USD', type: 'Forex', bid: '1.08234', ask: '1.08246', spread: '12', change: 0.15, rsi: 54, signal: 'Neutral' },
  { asset: 'GBP/USD', type: 'Forex', bid: '1.26342', ask: '1.26355', spread: '13', change: -0.22, rsi: 42, signal: 'Neutral' },
  { asset: 'XAU/USD', type: 'Commodities', bid: '2342.50', ask: '2342.85', spread: '35', change: 1.15, rsi: 72, signal: 'Overbought' },
  { asset: 'BTC/USD', type: 'Crypto', bid: '67500.00', ask: '67508.00', spread: '800', change: 2.45, rsi: 65, signal: 'Bullish' },
  { asset: 'USD/JPY', type: 'Forex', bid: '157.452', ask: '157.465', spread: '13', change: 0.05, rsi: 28, signal: 'Oversold' },
];

export function MarketsModule() {
  const [filter, setFilter] = useState('All');

  const filteredData = MOCK_DATA.filter(d => filter === 'All' || d.type === filter);

  return (
    <div className="flex flex-col gap-4 animate-in fade-in duration-300">
      <div className="flex justify-between items-center mb-2">
        <h1 className="text-2xl font-bold tracking-tight">Live Markets</h1>
        <div className="flex gap-2">
          {FILTERS.map(f => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={cn(
                "px-3 py-1.5 rounded text-xs font-semibold transition-colors",
                filter === f ? "bg-primary text-white" : "text-muted hover:bg-card-border"
              )}
            >
              {f}
            </button>
          ))}
        </div>
      </div>

      <Card className="overflow-x-auto p-0 border-0 shadow-none bg-transparent">
        <div className="rounded-xl border border-card-border overflow-hidden bg-card">
          <table className="w-full text-left border-collapse whitespace-nowrap">
            <thead className="bg-[#0d1520] border-b border-card-border text-muted text-xs uppercase font-semibold">
              <tr>
                <th className="px-4 py-3">Asset</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Bid</th>
                <th className="px-4 py-3">Ask</th>
                <th className="px-4 py-3">Spread</th>
                <th className="px-4 py-3">24h Chg</th>
                <th className="px-4 py-3">RSI</th>
                <th className="px-4 py-3">Signal</th>
              </tr>
            </thead>
            <tbody className="text-sm">
              {filteredData.map((d, i) => (
                <tr key={d.asset} className={cn("hover:bg-[#1a2840] transition-colors", i < filteredData.length - 1 && "border-b border-card-border")}>
                  <td className="px-4 py-3 font-bold">{d.asset}</td>
                  <td className="px-4 py-3">
                    <span className={cn(
                      "text-[10px] font-bold px-2 py-0.5 rounded",
                      d.type === 'Forex' ? "bg-cyan-500/20 text-cyan-500" :
                      d.type === 'Crypto' ? "bg-purple-500/20 text-purple-500" :
                      "bg-yellow-500/20 text-yellow-500"
                    )}>{d.type}</span>
                  </td>
                  <td className="px-4 py-3 font-mono text-success">{d.bid}</td>
                  <td className="px-4 py-3 font-mono text-danger">{d.ask}</td>
                  <td className="px-4 py-3 text-muted">{d.spread}</td>
                  <td className={cn("px-4 py-3 font-semibold", d.change >= 0 ? "text-success" : "text-danger")}>
                    {d.change >= 0 ? '+' : ''}{d.change}%
                  </td>
                  <td className={cn(
                    "px-4 py-3 font-mono",
                    d.rsi > 70 ? "text-danger" : d.rsi < 30 ? "text-success" : "text-muted"
                  )}>
                    {d.rsi}
                  </td>
                  <td className="px-4 py-3">
                    <span className={cn(
                      "text-[10px] font-bold px-2 py-0.5 rounded",
                      d.signal === 'Overbought' || d.signal === 'Bearish' ? "bg-danger/20 text-danger" :
                      d.signal === 'Oversold' || d.signal === 'Bullish' ? "bg-success/20 text-success" :
                      "bg-blue-500/20 text-blue-500"
                    )}>{d.signal}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
