import { useTradingStore } from '../store/tradingStore';
import { ArrowUpRight, ArrowDownRight, Clock, Target } from 'lucide-react';
import { useEffect, useState } from 'react';

export default function RecentTrades() {
  const { recentTrades, activeAsset, market } = useTradingStore();
  const [liveTape, setLiveTape] = useState([]);

  // Simulate an ultra-fast order book tape in the background just for aesthetics,
  // blended with actual recent trades
  useEffect(() => {
    const interval = setInterval(() => {
      if (!market.price) return;
      const isBuy = Math.random() > 0.5;
      const size = (Math.random() * 2).toFixed(2);
      const diff = (Math.random() * 0.00010);
      const price = isBuy ? market.price + diff : market.price - diff;
      
      setLiveTape(prev => [
        { price, size, isBuy, time: new Date().toLocaleTimeString('en-US', { hour12: false, fractionalSecondDigits: 2 }) },
        ...prev
      ].slice(0, 15));
    }, 800);
    return () => clearInterval(interval);
  }, [market.price]);
  
  return (
    <div className="glass rounded-xl p-0 h-full flex flex-col overflow-hidden border border-white/5 relative bg-[#0a0b10]">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-white/5 bg-black/20">
        <h2 className="text-xs font-bold text-white flex items-center gap-2 uppercase tracking-widest">
          <Target className="w-3.5 h-3.5 text-[#3b82f6]" />
          Order Flow
        </h2>
        <span className="text-[10px] text-white/40 font-mono flex items-center gap-1">
          <span className="w-1.5 h-1.5 bg-[#089981] rounded-full animate-pulse"></span>
          LIVE TAPE
        </span>
      </div>

      <div className="flex-1 flex flex-col min-h-0">
        
        {/* Table Header */}
        <div className="grid grid-cols-3 px-4 py-2 text-[10px] font-mono text-white/40 border-b border-white/5 uppercase">
          <div>Price</div>
          <div className="text-right">Size (Lot)</div>
          <div className="text-right">Time</div>
        </div>

        {/* Live Tape Feed */}
        <div className="flex-1 overflow-y-auto overflow-x-hidden relative scrollbar-hide">
          <div className="absolute inset-0 p-1 flex flex-col gap-px">
            {liveTape.map((trade, i) => (
              <div 
                key={i} 
                className="grid grid-cols-3 px-3 py-1 text-xs font-mono items-center hover:bg-white/[0.02] cursor-pointer"
              >
                <div className={`${trade.isBuy ? 'text-[#089981]' : 'text-[#f23645]'} font-bold`}>
                  {trade.price.toFixed(5)}
                </div>
                <div className="text-right text-white/80">
                  {trade.size}
                </div>
                <div className="text-right text-white/30 text-[10px]">
                  {trade.time}
                </div>
                {/* Background flash effect */}
                <div className={`absolute left-0 w-full h-full opacity-[0.03] z-[-1] pointer-events-none ${
                  trade.isBuy ? 'bg-[#089981]' : 'bg-[#f23645]'
                }`}></div>
              </div>
            ))}
          </div>
        </div>
        
        {/* Actual Executed Trades (AI/Manual) */}
        {recentTrades.length > 0 && (
          <div className="h-[120px] border-t border-white/5 bg-black/40 overflow-y-auto">
            <div className="sticky top-0 bg-[#0f111a] px-4 py-1.5 text-[9px] font-bold text-white/30 uppercase tracking-widest border-b border-white/5">
              My Executions
            </div>
            {recentTrades.map((trade, i) => (
              <div key={i} className="flex items-center justify-between px-4 py-2 border-b border-white/5 last:border-0 hover:bg-white/5 transition-colors">
                <div className="flex items-center gap-2">
                  <div className={`w-5 h-5 rounded-sm flex items-center justify-center ${
                    trade.action === 'BUY' ? 'bg-[#089981]/20 text-[#089981]' : 'bg-[#f23645]/20 text-[#f23645]'
                  }`}>
                    {trade.action === 'BUY' ? <ArrowUpRight className="w-3 h-3" /> : <ArrowDownRight className="w-3 h-3" />}
                  </div>
                  <div>
                    <div className="text-[10px] font-bold text-white">{trade.asset}</div>
                    <div className="text-[9px] text-white/40 font-mono">{trade.time}</div>
                  </div>
                </div>
                <div className="text-right">
                  <div className={`text-[10px] font-mono font-bold ${trade.action === 'BUY' ? 'text-[#089981]' : 'text-[#f23645]'}`}>
                    {trade.action} {trade.size}
                  </div>
                  <div className="text-[9px] text-[#3b82f6] font-mono bg-[#3b82f6]/10 px-1 py-0.5 rounded mt-0.5 inline-block">
                    {trade.source}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
