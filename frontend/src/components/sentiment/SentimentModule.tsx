import React from 'react';
import { Card, cn } from '@/components/ui/Card';

const ROWS = [
  { a: 'EUR/USD', l: 58, s: 42, cot: 'Net Long +12.4K', sig: 'Contrarian Sell', sc: 'text-danger bg-danger/20' },
  { a: 'GBP/USD', l: 45, s: 55, cot: 'Net Short -7.8K', sig: 'Contrarian Buy', sc: 'text-success bg-success/20' },
  { a: 'USD/JPY', l: 72, s: 28, cot: 'Net Long +34.1K', sig: 'Strong Contrarian Sell', sc: 'text-danger bg-danger/20' },
  { a: 'XAU/USD', l: 65, s: 35, cot: 'Net Long +28.6K', sig: 'Contrarian Sell', sc: 'text-danger bg-danger/20' },
  { a: 'BTC/USD', l: 61, s: 39, cot: 'N/A', sig: 'Mild Contrarian Sell', sc: 'text-orange-500 bg-orange-500/20' },
  { a: 'ETH/USD', l: 54, s: 46, cot: 'N/A', sig: 'Neutral', sc: 'text-warning bg-warning/20' },
  { a: 'SOL/USD', l: 48, s: 52, cot: 'N/A', sig: 'Mild Contrarian Buy', sc: 'text-success bg-success/20' },
  { a: 'WTI/USD', l: 55, s: 45, cot: 'Net Long +8.2K', sig: 'Mild Contrarian Sell', sc: 'text-orange-500 bg-orange-500/20' }
];

export function SentimentModule() {
  return (
    <div className="flex flex-col gap-4 animate-in fade-in duration-300">
      <h1 className="text-2xl font-bold tracking-tight mb-2">🧠 Market Sentiment Analysis</h1>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card className="flex flex-col items-center justify-center border-t-4 border-warning">
          <div className="text-xs text-muted mb-2">Crypto Fear & Greed Index</div>
          <div className="text-5xl font-bold text-warning mb-3">64</div>
          <span className="text-xs font-bold px-3 py-1 rounded-full text-warning bg-warning/20">Greed</span>
        </Card>
        <Card>
          <div className="text-xs text-muted mb-1">Dollar Index (DXY)</div>
          <div className="text-2xl font-bold text-cyan-500">104.23</div>
          <div className="text-xs text-danger mt-1">▼ -0.18% Weakening</div>
          <div className="text-[11px] text-muted mt-3">DXY weakness → Bullish for Gold & Crypto</div>
        </Card>
        <Card>
          <div className="text-xs text-muted mb-1">VIX Volatility Index</div>
          <div className="text-2xl font-bold text-success">14.82</div>
          <div className="text-xs text-success mt-1">▼ Low Fear Environment</div>
          <div className="text-[11px] text-muted mt-3">VIX below 20 = Risk-on conditions</div>
        </Card>
      </div>

      <Card className="overflow-x-auto">
        <div className="font-semibold text-purple-500 mb-4">📊 Retail Positioning + COT Analysis</div>
        <table className="w-full text-left whitespace-nowrap">
          <thead className="text-xs text-muted border-b border-card-border">
            <tr>
              <th className="pb-3 font-semibold">Asset</th>
              <th className="pb-3 font-semibold">Long %</th>
              <th className="pb-3 font-semibold">Short %</th>
              <th className="pb-3 font-semibold w-48">Sentiment Bar</th>
              <th className="pb-3 font-semibold">COT Data</th>
              <th className="pb-3 font-semibold">Contrarian Signal</th>
            </tr>
          </thead>
          <tbody className="text-sm">
            {ROWS.map((r, i) => (
              <tr key={i} className="border-b border-card-border/50 hover:bg-[#1a2840]">
                <td className="py-3 font-bold">{r.a}</td>
                <td className="py-3 font-semibold text-success">{r.l}%</td>
                <td className="py-3 font-semibold text-danger">{r.s}%</td>
                <td className="py-3">
                  <div className="flex h-3 rounded-full overflow-hidden w-full bg-card-border">
                    <div className="bg-success h-full" style={{ width: `${r.l}%` }} />
                    <div className="bg-danger h-full" style={{ width: `${r.s}%` }} />
                  </div>
                </td>
                <td className="py-3 text-xs text-muted">{r.cot}</td>
                <td className="py-3"><span className={cn("text-[10px] font-bold px-2 py-0.5 rounded", r.sc)}>{r.sig}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="bg-[#0d1520] rounded-lg p-3 mt-4 text-xs text-muted">
          💡 <strong className="text-white">Contrarian Approach:</strong> When 65%+ of retail traders are Long, institutions are often Short. Use as confluence with technical analysis — not a standalone signal.
        </div>
      </Card>
    </div>
  );
}
