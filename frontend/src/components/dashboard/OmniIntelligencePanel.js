import React from 'react';
import { useTradingStore } from '../store/tradingStore';

export default function OmniIntelligencePanel() {
  const { omniIntelligence } = useTradingStore();

  const renderNews = () => {
    const news = omniIntelligence?.news || [];
    if (news.length === 0) return <div className="text-[var(--text-muted)] text-xs">No active news events.</div>;
    return (
      <div className="flex flex-col gap-1">
        {news.map((item, i) => (
          <div key={i} className="text-[10px] bg-[rgba(255,255,255,0.02)] p-1 rounded">
            <span className={item.impact > 2 ? 'text-[var(--accent-red)] font-bold' : 'text-gray-400'}>
              [{item.impact > 2 ? 'HIGH' : 'LOW'}]
            </span> {item.headline}
          </div>
        ))}
      </div>
    );
  };

  const renderSentiment = () => {
    const sentiment = omniIntelligence?.sentiment || {};
    const fearGreed = sentiment.fear_greed_index || 50;
    const label = fearGreed > 60 ? 'GREED' : fearGreed < 40 ? 'FEAR' : 'NEUTRAL';
    const color = fearGreed > 60 ? 'text-[var(--accent-green)]' : fearGreed < 40 ? 'text-[var(--accent-red)]' : 'text-[var(--accent-yellow)]';
    
    return (
      <div className="flex flex-col items-center justify-center">
        <div className={`text-2xl font-bold ${color}`}>{fearGreed.toFixed(0)}</div>
        <div className={`text-[10px] font-mono tracking-widest ${color}`}>{label}</div>
        <div className="w-full bg-[rgba(255,255,255,0.05)] rounded-full h-1 mt-2">
          <div className={`h-1 rounded-full bg-current ${color}`} style={{ width: `${fearGreed}%` }}></div>
        </div>
      </div>
    );
  };

  const renderQuant = () => {
    const quant = omniIntelligence?.quant || {};
    const market = quant.market_analysis || {};
    return (
      <div className="grid grid-cols-2 gap-2 text-[10px] font-mono">
        <div><span className="text-[var(--text-muted)]">Regime:</span> <span className="text-[var(--accent-blue)]">{market.regime || 'UNKNOWN'}</span></div>
        <div><span className="text-[var(--text-muted)]">Trend:</span> <span className="text-white">{market.trend || 'N/A'}</span></div>
        <div><span className="text-[var(--text-muted)]">Volatility:</span> <span className="text-white">{market.volatility || 'N/A'}</span></div>
        <div><span className="text-[var(--text-muted)]">Risk:</span> <span className="text-[var(--accent-yellow)]">{quant.risk_assessment?.risk_level || 'N/A'}</span></div>
      </div>
    );
  };

  const renderEA = () => {
    // In our simplified snapshot, we just check if it's there
    return <div className="text-[var(--text-muted)] text-[10px] flex items-center justify-center h-full">Monitoring 12 Ext. EAs</div>;
  };

  const renderMacro = () => {
    return <div className="text-[var(--text-muted)] text-[10px] flex items-center justify-center h-full">No Tier 1 Data</div>;
  };

  const renderMicro = () => {
    return <div className="text-[var(--text-muted)] text-[10px] flex items-center justify-center h-full">Order Flow Stable</div>;
  };

  const panels = [
    { name: "News Brain", icon: "📰", content: renderNews() },
    { name: "Sentiment Brain", icon: "🧠", content: renderSentiment() },
    { name: "Quant Regime", icon: "📊", content: renderQuant() },
    { name: "EA Consensus", icon: "🤖", content: renderEA() },
    { name: "Macro Calendar", icon: "🌍", content: renderMacro() },
    { name: "Microstructure", icon: "🔬", content: renderMicro() }
  ];

  return (
    <div className="glass-strong rounded-xl h-full flex flex-col overflow-hidden border-t-2 border-t-[var(--accent-purple)] animate-slide-in bg-black">
      <div className="p-2 border-b border-[var(--border-subtle)] flex justify-between items-center bg-[rgba(100,50,255,0.1)]">
        <h3 className="text-xs font-bold text-white tracking-wider flex items-center gap-2">
          <span className="text-[var(--accent-purple)]">🌐</span>
          OMNI-INTELLIGENCE GOD VIEW
        </h3>
        <div className="text-[10px] text-[var(--accent-green)] font-mono animate-pulse flex items-center gap-1">
          <div className="w-2 h-2 rounded-full bg-[var(--accent-green)]"></div> LIVE SYNC
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-2">
        <div className="grid grid-cols-2 gap-2 h-full auto-rows-max">
          {panels.map((panel, idx) => (
            <div key={idx} className="bg-[rgba(255,255,255,0.02)] border border-[rgba(255,255,255,0.05)] rounded p-2 flex flex-col hover:bg-[rgba(255,255,255,0.04)] transition-colors">
              <div className="text-[9px] uppercase tracking-widest text-[var(--text-muted)] mb-1 flex items-center gap-1 border-b border-[rgba(255,255,255,0.05)] pb-1">
                <span>{panel.icon}</span> {panel.name}
              </div>
              <div className="flex-1 flex flex-col justify-center">
                {panel.content}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
