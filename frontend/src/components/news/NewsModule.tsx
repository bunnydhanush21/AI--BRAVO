import React, { useState } from 'react';
import { cn } from '@/components/ui/Card';

const NEWS = [
  { t: '10:30', c: 'USD', e: 'CPI Inflation Data', f: '3.1%', p: '3.2%', i: 'High', h: 'US Core CPI beats expectations, signaling potential delay in Fed rate cuts. DXY rallies.' },
  { t: '11:15', c: 'EUR', e: 'ECB Press Conference', f: '—', p: '—', i: 'High', h: 'Lagarde emphasizes data-dependent approach. Euro slides below 1.08 support level.' },
  { t: '14:00', c: 'Crypto', e: 'ETF Inflows', f: '$400M', p: '$320M', i: 'Medium', h: 'Spot Bitcoin ETFs see 4th consecutive day of net positive inflows. BTC consolidates.' },
  { t: '16:45', c: 'Commodities', e: 'Crude Oil Inventories', f: '-1.2M', p: '+0.5M', i: 'Medium', h: 'Larger than expected drawdown in US stockpiles pushes WTI crude above $82.' },
  { t: '17:00', c: 'JPY', e: 'BoJ Policy Rate', f: '-0.1%', p: '-0.1%', i: 'High', h: 'Bank of Japan maintains ultra-loose policy but hints at future normalization.' },
];

const FILTERS = ['All', 'Forex', 'Crypto', 'Commodities'];

export function NewsModule() {
  const [filter, setFilter] = useState('All');

  const filteredNews = filter === 'All' ? NEWS : NEWS.filter(n => n.c === filter || (filter === 'Forex' && ['USD', 'EUR', 'JPY'].includes(n.c)));

  const getImpactColor = (impact: string) => {
    switch (impact) {
      case 'High': return 'border-danger text-danger bg-danger/10';
      case 'Medium': return 'border-warning text-warning bg-warning/10';
      default: return 'border-success text-success bg-success/10';
    }
  };

  const getCategoryColor = (cat: string) => {
    if (['USD', 'EUR', 'JPY'].includes(cat)) return 'text-cyan-500 bg-cyan-500/20';
    if (cat === 'Crypto') return 'text-purple-500 bg-purple-500/20';
    return 'text-warning bg-warning/20';
  };

  return (
    <div className="flex flex-col gap-4 animate-in fade-in duration-300">
      <div className="flex justify-between items-center mb-2">
        <h1 className="text-2xl font-bold tracking-tight">📰 Live Market News</h1>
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

      <div className="flex flex-col gap-3">
        {filteredNews.map((n, i) => (
          <div key={i} className={cn("bg-[#0f1929] border border-card-border rounded-xl p-4 flex gap-4", getImpactColor(n.i).split(' ')[0], "border-l-4")}>
            <div className="min-w-12 text-xs text-muted pt-1">{n.t}</div>
            <div className="flex-1">
              <div className="font-semibold mb-2 leading-snug">{n.h}</div>
              <div className="flex gap-2 items-center">
                <span className={cn("text-[10px] font-bold px-2 py-0.5 rounded", getCategoryColor(n.c))}>{n.c}</span>
                <span className={cn("text-[10px] font-bold px-2 py-0.5 rounded", getImpactColor(n.i).replace('border-', 'text-').replace('border-l-4', ''))}>{n.i} Impact</span>
                <span className="text-[11px] text-muted ml-1">{n.e}</span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
