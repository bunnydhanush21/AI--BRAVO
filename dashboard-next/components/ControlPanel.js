import { useTradingStore } from '../store/tradingStore';
import { Power, Shield, Activity, Crosshair, Settings2 } from 'lucide-react';

export default function ControlPanel() {
  const store = useTradingStore();

  const handlePreset = (preset) => {
    if (preset === 'SCALP') {
      store.setPositionSize(0.5);
      store.setRiskControl('maxRisk', 0.5);
      store.setRiskControl('stopLoss', 20);
      store.setRiskControl('takeProfit', 40);
    } else if (preset === 'SWING') {
      store.setPositionSize(0.1);
      store.setRiskControl('maxRisk', 2.0);
      store.setRiskControl('stopLoss', 100);
      store.setRiskControl('takeProfit', 300);
    } else if (preset === 'SAFE') {
      store.setPositionSize(0.01);
      store.setRiskControl('maxRisk', 0.2);
      store.setRiskControl('stopLoss', 30);
      store.setRiskControl('takeProfit', 60);
    }
  };

  return (
    <div className="glass rounded-xl p-5 flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between mb-5 pb-3 border-b border-white/5">
        <h2 className="text-xs font-bold text-[var(--text-primary)] flex items-center gap-2 uppercase tracking-widest">
          <Settings2 className="w-4 h-4 text-[var(--text-muted)]" />
          Controls
        </h2>
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-mono text-[var(--text-muted)]">{store.mode}</span>
          <button 
            onClick={() => store.setMode(store.mode === 'AUTO' ? 'MANUAL' : 'AUTO')}
            className={`relative inline-flex h-5 w-9 items-center rounded-full transition-all btn-click ${
              store.mode === 'AUTO' ? 'bg-[var(--accent-blue)]' : 'bg-white/10'
            }`}
          >
            <span className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform shadow-sm ${
              store.mode === 'AUTO' ? 'translate-x-[18px]' : 'translate-x-[3px]'
            }`} />
          </button>
        </div>
      </div>

      {/* Manual Execution */}
      <div className="space-y-2 mb-5">
        <div className="text-[10px] font-bold text-[var(--text-muted)] uppercase tracking-widest mb-2">
          <Crosshair className="w-3 h-3 inline mr-1" /> Manual Override
        </div>
        <div className="grid grid-cols-2 gap-2">
          <button 
            onClick={() => store.executeTrade('BUY')}
            className="py-2.5 bg-[var(--accent-green)]/10 hover:bg-[var(--accent-green)]/20 text-[var(--accent-green)] border border-[var(--accent-green)]/30 rounded-lg text-sm font-bold btn-click"
          >
            LONG
          </button>
          <button 
            onClick={() => store.executeTrade('SELL')}
            className="py-2.5 bg-[var(--accent-red)]/10 hover:bg-[var(--accent-red)]/20 text-[var(--accent-red)] border border-[var(--accent-red)]/30 rounded-lg text-sm font-bold btn-click"
          >
            SHORT
          </button>
        </div>

        {/* Active Positions */}
        {store.execution?.positions?.length > 0 && (
          <div className="mt-3 space-y-2 max-h-32 overflow-y-auto pr-1 custom-scrollbar">
            {store.execution.positions.map((pos, idx) => {
              const isBuy = pos.action === 'BUY' || pos.type === 'BUY';
              const color = isBuy ? 'var(--accent-green)' : 'var(--accent-red)';
              return (
                <div key={idx} className="flex flex-col bg-white/5 border border-white/5 rounded-lg p-2 text-xs">
                  <div className="flex justify-between items-center mb-1">
                    <span className="font-bold" style={{ color }}>{isBuy ? 'LONG' : 'SHORT'} {pos.symbol || pos.asset}</span>
                    <span className="font-mono text-[var(--text-secondary)]">{pos.lots || pos.volume} Lots</span>
                  </div>
                  <div className="flex justify-between items-center text-[10px]">
                    <span className="text-[var(--text-muted)]">Entry: {pos.entry_price || pos.entry}</span>
                    <span className={pos.pnl >= 0 ? 'text-[var(--accent-green)]' : 'text-[var(--accent-red)]'}>
                      ${pos.pnl?.toFixed(2) || '0.00'}
                    </span>
                  </div>
                  <div className="flex gap-1 mt-2">
                    <button 
                      onClick={() => store.closePosition(pos.ticket, 0.5)}
                      className="flex-1 py-1 bg-white/5 hover:bg-white/10 rounded text-[10px] text-[var(--text-secondary)] transition-colors"
                    >
                      50% CLOSE
                    </button>
                    <button 
                      onClick={() => store.closePosition(pos.ticket)}
                      className="flex-1 py-1 bg-[var(--accent-red)]/10 hover:bg-[var(--accent-red)]/20 text-[var(--accent-red)] border border-[var(--accent-red)]/20 rounded text-[10px] transition-colors"
                    >
                      FULL CLOSE
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        <button 
          onClick={store.closeAll}
          className="w-full py-2 bg-white/5 hover:bg-white/8 text-[var(--text-secondary)] rounded-lg text-xs font-medium btn-click border border-white/5"
        >
          CLOSE ALL
        </button>
      </div>

      {/* Risk Parameters */}
      <div className="space-y-3 mb-5">
        <div className="flex justify-between items-center">
          <div className="text-[10px] font-bold text-[var(--text-muted)] uppercase tracking-widest flex items-center gap-1">
            <Shield className="w-3 h-3" /> Risk
          </div>
          <div className="text-[10px] font-mono font-bold text-[var(--text-secondary)]">
            RR 1:{(store.takeProfit / store.stopLoss || 0).toFixed(1)}
          </div>
        </div>
        
        <div>
          <div className="flex justify-between text-[10px] text-[var(--text-muted)] mb-1">
            <span>Lot Size</span>
            <span className="font-mono text-[var(--text-primary)]">{store.positionSize}</span>
          </div>
          <input 
            type="range" min="0.01" max="1.0" step="0.01" 
            value={store.positionSize}
            onChange={(e) => store.setPositionSize(parseFloat(e.target.value))}
            className="w-full"
          />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="text-[10px] text-[var(--text-muted)] block mb-1">SL (pts)</label>
            <input 
              type="number" 
              value={store.stopLoss}
              onChange={(e) => store.setRiskControl('stopLoss', parseInt(e.target.value))}
              className="w-full bg-white/5 border border-white/8 rounded-lg p-2 text-xs text-[var(--text-primary)] font-mono focus:border-[var(--accent-blue)] outline-none transition-colors"
            />
          </div>
          <div>
            <label className="text-[10px] text-[var(--text-muted)] block mb-1">TP (pts)</label>
            <input 
              type="number" 
              value={store.takeProfit}
              onChange={(e) => store.setRiskControl('takeProfit', parseInt(e.target.value))}
              className="w-full bg-white/5 border border-white/8 rounded-lg p-2 text-xs text-[var(--text-primary)] font-mono focus:border-[var(--accent-blue)] outline-none transition-colors"
            />
          </div>
        </div>
      </div>

      {/* AI Filters */}
      <div className="space-y-2 mb-5">
        <div className="text-[10px] font-bold text-[var(--text-muted)] uppercase tracking-widest flex items-center gap-1">
          <Activity className="w-3 h-3" /> AI Filters
        </div>
        {[
          { id: 'allowAITrades', label: 'AI Trades' },
          { id: 'blockLowConfidence', label: 'Block Low Conf.' },
          { id: 'newsFilter', label: 'News Filter' },
        ].map((filter) => (
          <div key={filter.id} className="flex items-center justify-between py-0.5">
            <span className="text-xs text-[var(--text-secondary)]">{filter.label}</span>
            <button 
              onClick={() => store.toggleFilter(filter.id)}
              className={`relative inline-flex h-4 w-7 items-center rounded-full transition-all btn-click ${
                store[filter.id] ? 'bg-[var(--accent-blue)]' : 'bg-white/10'
              }`}
            >
              <span className={`inline-block h-2.5 w-2.5 transform rounded-full bg-white transition-transform ${
                store[filter.id] ? 'translate-x-[14px]' : 'translate-x-[3px]'
              }`} />
            </button>
          </div>
        ))}
      </div>

      <div className="mt-auto space-y-2">
        {/* Presets */}
        <div className="flex gap-1.5">
          {['SCALP', 'SWING', 'SAFE'].map(p => (
            <button key={p} onClick={() => handlePreset(p)} className="flex-1 py-1.5 bg-white/5 hover:bg-white/8 rounded-lg text-[10px] font-bold text-[var(--text-muted)] hover:text-[var(--text-primary)] btn-click border border-white/5">
              {p}
            </button>
          ))}
        </div>

        {/* Safe Mode Resume / KILL SWITCH */}
        {store.safeMode ? (
          <div className="p-3 bg-[var(--accent-red)]/10 border border-[var(--accent-red)]/30 rounded-xl mt-2 text-center">
            <div className="text-xs text-[var(--accent-red)] font-bold mb-2 break-words">
              {store.safeModeReason || 'SAFE MODE ACTIVE'}
            </div>
            <button 
              onClick={store.resumeSafeMode}
              className="w-full py-2.5 bg-[var(--accent-red)]/20 hover:bg-[var(--accent-red)]/40 text-[var(--accent-red)] font-black text-[10px] tracking-widest rounded-lg transition-colors border border-[var(--accent-red)]/50"
            >
              RESUME TRADING
            </button>
          </div>
        ) : (
          <button 
            onClick={store.shutdown}
            className="w-full py-3 bg-[var(--accent-red)] hover:brightness-110 text-white font-black text-xs tracking-[0.2em] rounded-xl btn-click flex items-center justify-center gap-2"
            style={{ boxShadow: 'var(--shadow-neon-red)' }}
          >
            <Power className="w-4 h-4" />
            EMERGENCY STOP
          </button>
        )}
      </div>
    </div>
  );
}
