import React, { useState } from 'react';
import { cn } from '@/components/ui/Card';
import { useBackend } from '@/lib/BackendContext';

const FILTERS = ['All', 'MACRO', 'CENTRAL_BANK', 'CRYPTO', 'GEO', 'REGULATORY'];

export function NewsModule() {
  const { state } = useBackend();
  const [filter, setFilter] = useState('All');

  // Fallback if no data available yet
  const liveNews = state.news_events || [];

  const filteredNews = filter === 'All' 
    ? liveNews 
    : liveNews.filter(n => n.category === filter);

  const getImpactColor = (impact: string) => {
    switch (impact) {
      case 'HIGH': return 'border-danger text-danger bg-danger/10';
      case 'MEDIUM': return 'border-warning text-warning bg-warning/10';
      default: return 'border-success text-success bg-success/10';
    }
  };

  const getCategoryColor = (cat: string) => {
    if (['MACRO', 'CENTRAL_BANK'].includes(cat)) return 'text-cyan-500 bg-cyan-500/20';
    if (cat === 'CRYPTO') return 'text-purple-500 bg-purple-500/20';
    if (cat === 'GEO') return 'text-orange-500 bg-orange-500/20';
    return 'text-warning bg-warning/20';
  };

  const getSourceBadgeColor = (source: string) => {
    if (source.includes('Reuters')) return 'text-blue-400 bg-blue-500/10 border-blue-500/30';
    if (source.includes('FXStreet')) return 'text-green-400 bg-green-500/10 border-green-500/30';
    if (source.includes('CoinDesk') || source.includes('Block')) return 'text-purple-400 bg-purple-500/10 border-purple-500/30';
    if (source.includes('ForexLive')) return 'text-orange-400 bg-orange-500/10 border-orange-500/30';
    if (source.includes('Investing')) return 'text-red-400 bg-red-500/10 border-red-500/30';
    return 'text-amber-400 bg-amber-500/10 border-amber-500/30'; // Forex Factory
  };

  const getShortTime = (timeStr: string) => {
    try {
      const parts = timeStr.split(' ');
      if (parts.length > 1) {
        return parts[1].substring(0, 5); // Extracts HH:MM
      }
      return timeStr.substring(0, 5);
    } catch {
      return timeStr;
    }
  };

  return (
    <div className="flex flex-col gap-4 animate-in fade-in duration-300">
      <div className="flex justify-between items-center mb-2">
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-bold tracking-tight">📰 Live Market News</h1>
          {liveNews.length > 0 && (
             <span className="flex h-2 w-2 relative">
               <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75"></span>
               <span className="relative inline-flex rounded-full h-2 w-2 bg-green-500"></span>
             </span>
          )}
        </div>
        
        <div className="flex gap-2">
          {FILTERS.map(f => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={cn(
                "px-3 py-1.5 rounded text-[10px] font-semibold transition-colors uppercase tracking-wider",
                filter === f ? "bg-primary text-white" : "text-muted hover:bg-card-border"
              )}
            >
              {f.replace('_', ' ')}
            </button>
          ))}
        </div>
      </div>

      {liveNews.length === 0 ? (
        <div className="flex flex-col items-center justify-center p-8 bg-[#0f1929] border border-card-border rounded-xl text-muted text-sm h-64">
           <div className="animate-pulse flex flex-col items-center gap-2">
             <div className="h-4 w-4 rounded-full bg-muted/20"></div>
             Connecting to NewsBrain intelligence...
           </div>
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {filteredNews.map((n, i) => (
            <a 
              key={i} 
              href={n.url || '#'} 
              target="_blank" 
              rel="noopener noreferrer"
              className={cn(
                "bg-[#0f1929] border border-card-border hover:border-primary/50 transition-colors rounded-xl p-4 flex gap-4 cursor-pointer", 
                getImpactColor(n.impact).split(' ')[0], 
                "border-l-4"
              )}
            >
              <div className="min-w-12 text-xs font-mono text-muted pt-1">
                {getShortTime(n.time)}
              </div>
              <div className="flex-1">
                <div className="font-semibold mb-2 leading-snug">{n.headline}</div>
                <div className="text-xs text-muted/80 mb-3 line-clamp-2">{n.summary}</div>
                
                <div className="flex flex-wrap gap-2 items-center">
                  <span className={cn("text-[10px] font-bold px-2 py-0.5 rounded border", getSourceBadgeColor(n.source))}>
                    {n.source}
                  </span>
                  <span className={cn("text-[10px] font-bold px-2 py-0.5 rounded", getCategoryColor(n.category))}>
                    {n.category.replace('_', ' ')}
                  </span>
                  <span className={cn("text-[10px] font-bold px-2 py-0.5 rounded", getImpactColor(n.impact).replace('border-', 'text-').replace('border-l-4', ''))}>
                    {n.impact} IMPACT
                  </span>
                </div>
              </div>
            </a>
          ))}
          {filteredNews.length === 0 && (
            <div className="text-center p-6 text-muted text-sm border border-card-border border-dashed rounded-xl">
               No {filter} news events detected recently.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
