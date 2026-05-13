import { useTradingStore } from '../store/tradingStore';
import { Brain, ShieldAlert, TrendingUp, Zap } from 'lucide-react';

export default function DecisionPanel() {
  const { decision, activeEAs, riskStatus, safeModeReason, safeMode } = useTradingStore();
  const { action, confidence, riskLevel, reason } = decision;

  const isBuy = action === 'BUY';
  const isSell = action === 'SELL';

  const glowClass = isBuy ? 'animate-glow-green neon-border-green' : isSell ? 'animate-glow-red neon-border-red' : '';
  const actionColor = isBuy ? 'var(--accent-green)' : isSell ? 'var(--accent-red)' : 'var(--text-muted)';

  return (
    <div className={`glass rounded-xl p-5 flex flex-col h-full relative overflow-hidden ${glowClass}`}>
      {/* Background glow orb */}
      <div 
        className="absolute -top-16 -right-16 w-48 h-48 rounded-full blur-[80px] opacity-20 transition-colors duration-700 pointer-events-none"
        style={{ background: actionColor }}
      />

      <div className="flex items-center justify-between mb-4 relative z-10">
        <h2 className="text-sm font-bold text-[var(--text-primary)] flex items-center gap-2 uppercase tracking-wider">
          <Brain className="w-4 h-4 text-[var(--accent-blue)]" />
          ATLAS AI
        </h2>
        <div className="flex items-center gap-1 px-2 py-0.5 rounded-full bg-white/5 border border-white/5">
          <Zap className="w-3 h-3 text-[var(--accent-yellow)]" />
          <span className="text-[10px] font-mono text-[var(--text-muted)]">LIVE</span>
        </div>
      </div>

      {/* Warning Banners Overlay */}
      {safeMode && (
        <div className="absolute inset-0 z-50 bg-black/80 backdrop-blur-sm flex flex-col items-center justify-center p-4 border-2 border-[var(--accent-red)] rounded-xl animate-pulse">
          <ShieldAlert className="w-8 h-8 text-[var(--accent-red)] mb-2" />
          <div className="text-sm font-black text-[var(--accent-red)] tracking-widest text-center uppercase">
            {safeModeReason?.includes('News') ? 'NEWS BLACKOUT ACTIVE' : 'PROTECTION LAYER ARMED'}
          </div>
          <div className="text-[10px] font-mono text-[var(--text-muted)] text-center mt-2 max-w-[80%]">
            {safeModeReason || 'Trading halted due to FundingPips rules.'}
          </div>
        </div>
      )}
      
      {!safeMode && riskStatus && riskStatus !== '✅ SAFE' && (
        <div className="bg-[var(--accent-red)]/20 border border-[var(--accent-red)]/50 rounded-lg p-2 mb-3 relative z-10 flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-[var(--accent-red)]" />
          <span className="text-xs font-bold text-[var(--accent-red)] tracking-wide">
            {riskStatus}
          </span>
        </div>
      )}

      {/* Main Action Display */}
      <div className="flex-1 flex flex-col justify-center items-center relative z-10">
        <div 
          className="text-5xl font-black tracking-tight mb-1 transition-all duration-300"
          style={{ 
            color: actionColor,
            textShadow: (isBuy || isSell) ? `0 0 20px ${actionColor}50` : 'none',
          }}
        >
          {action}
        </div>
        <div className="text-[10px] font-mono text-[var(--text-muted)] mt-1">
          {isBuy ? '▲ LONG SIGNAL' : isSell ? '▼ SHORT SIGNAL' : '● NEUTRAL'}
        </div>

        {/* Confidence Bar */}
        <div className="w-full max-w-[200px] mt-5">
          <div className="flex justify-between text-[10px] mb-1.5 font-mono">
            <span className="text-[var(--text-muted)]">CONFIDENCE</span>
            <span style={{ color: confidence >= 70 ? 'var(--accent-green)' : confidence >= 40 ? 'var(--accent-yellow)' : 'var(--accent-red)' }}>
              {confidence}%
            </span>
          </div>
          <div className="h-1.5 w-full bg-white/5 rounded-full overflow-hidden">
            <div 
              className="h-full rounded-full transition-all duration-700 ease-out"
              style={{ 
                width: `${Math.min(confidence, 100)}%`,
                background: `linear-gradient(90deg, ${actionColor}80, ${actionColor})`,
                boxShadow: `0 0 8px ${actionColor}40`,
              }}
            />
          </div>
        </div>
      </div>

      {/* Bottom Cards */}
      <div className="grid grid-cols-2 gap-2 mt-4 relative z-10">
        <div className="bg-white/[0.03] p-3 rounded-lg border border-white/5">
          <div className="text-[10px] text-[var(--text-muted)] mb-1 flex items-center gap-1">
            <ShieldAlert className="w-3 h-3" /> RISK
          </div>
          <div className="font-mono text-xs font-bold" style={{
            color: riskLevel === 'HIGH' ? 'var(--accent-red)' : riskLevel === 'MEDIUM' ? 'var(--accent-yellow)' : 'var(--accent-green)'
          }}>
            {riskLevel}
          </div>
        </div>
        <div className="bg-white/[0.03] p-3 rounded-lg border border-white/5">
          <div className="text-[10px] text-[var(--text-muted)] mb-1 flex items-center gap-1">
            <TrendingUp className="w-3 h-3" /> EDGE
          </div>
          <div className="text-xs text-[var(--text-secondary)] truncate font-mono" title={reason}>
            {reason || '—'}
          </div>
        </div>
      </div>

      {/* EA Consensus */}
      {activeEAs && activeEAs.length > 0 && (
        <div className="mt-2 bg-[var(--accent-blue)]/10 p-2 rounded-lg border border-[var(--accent-blue)]/20 relative z-10">
          <div className="text-[10px] text-[var(--accent-blue)] mb-1 font-mono flex items-center gap-1">
            <Brain className="w-3 h-3" /> EA CONSENSUS ({activeEAs.length})
          </div>
          <div className="text-xs font-mono text-[var(--text-secondary)] truncate">
            {activeEAs.join(', ')}
          </div>
        </div>
      )}
    </div>
  );
}
