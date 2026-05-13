import { useTradingStore } from '../store/tradingStore';
import { Newspaper, AlertTriangle, Radio } from 'lucide-react';

export default function NewsTicker() {
  const { news } = useTradingStore();

  return (
    <div className="glass rounded-xl overflow-hidden flex items-center h-10">
      <div className="bg-white/5 text-[var(--text-primary)] px-4 h-full flex items-center gap-2 font-bold text-[10px] uppercase tracking-widest shrink-0 border-r border-white/5 z-10">
        <Radio className="w-3 h-3 text-[var(--accent-red)] animate-pulse" />
        NEWS
      </div>
      <div className="flex-1 overflow-hidden relative h-full">
        <div className="absolute whitespace-nowrap flex items-center h-full animate-[marquee_40s_linear_infinite]">
          {news.length === 0 && (
            <span className="text-[var(--text-muted)] font-mono text-xs mx-8">Scanning financial feeds...</span>
          )}
          {news.map((item, i) => (
            <div key={i} className="flex items-center mx-6">
              {item.impact === 'HIGH' && <AlertTriangle className="w-3 h-3 text-[var(--accent-red)] mr-2 animate-pulse" />}
              <span className={`text-xs font-medium ${
                item.impact === 'HIGH' ? 'text-[var(--accent-red)]' : 'text-[var(--text-secondary)]'
              }`}>
                <span className="text-[var(--text-muted)]">[{item.source}]</span> {item.headline}
              </span>
              <span className="text-white/10 mx-4 text-[10px]">│</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
