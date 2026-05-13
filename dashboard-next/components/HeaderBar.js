import { useTradingStore } from '../store/tradingStore';
import { DollarSign, TrendingUp, TrendingDown, ShieldAlert, ShieldCheck, Layers, Wifi, WifiOff, LayoutGrid, Maximize, AlertTriangle } from 'lucide-react';

export default function HeaderBar() {
  const { balance, equity, pnl, execution, connected, activeAsset, setActiveAsset, availableAssets, viewMode, setViewMode, dailyDD, totalDD, safeMode, riskStatus } = useTradingStore();
  const pnlPositive = pnl >= 0;

  return (
    <div className="glass rounded-xl px-5 py-3 flex items-center justify-between">
      {/* Left: Stats */}
      <div className="flex items-center gap-6">
        <div>
          <div className="text-[10px] uppercase tracking-widest text-[var(--text-muted)] mb-0.5">Portfolio Value</div>
          <div className="text-lg font-bold font-mono">${equity.toLocaleString('en', { minimumFractionDigits: 2 })}</div>
        </div>
        <div className="w-px h-8 bg-white/5" />
        <div>
          <div className="text-[10px] uppercase tracking-widest text-[var(--text-muted)] mb-0.5">24H PNL</div>
          <div className={`text-lg font-bold font-mono flex items-center gap-1 ${pnlPositive ? 'text-[var(--accent-green)]' : 'text-[var(--accent-red)]'}`}>
            {pnlPositive ? <TrendingUp className="w-4 h-4" /> : <TrendingDown className="w-4 h-4" />}
            {pnlPositive ? '+' : ''}${pnl.toFixed(2)}
          </div>
        </div>
        <div className="w-px h-8 bg-white/5" />
        <div>
          <div className="text-[10px] uppercase tracking-widest text-[var(--text-muted)] mb-0.5">Daily DD</div>
          <div className={`text-lg font-bold font-mono flex items-center gap-1 ${dailyDD >= 4.0 ? 'text-[var(--accent-red)]' : dailyDD >= 3.0 ? 'text-orange-400' : 'text-white'}`}>
            {dailyDD.toFixed(2)}%
            <span className="text-xs text-white/40 ml-1">/ 5%</span>
          </div>
        </div>
        <div className="w-px h-8 bg-white/5" />
        <div>
          <div className="text-[10px] uppercase tracking-widest text-[var(--text-muted)] mb-0.5">Total DD</div>
          <div className={`text-lg font-bold font-mono flex items-center gap-1 ${totalDD >= 9.0 ? 'text-[var(--accent-red)]' : totalDD >= 7.0 ? 'text-orange-400' : 'text-white'}`}>
            {totalDD.toFixed(2)}%
            <span className="text-xs text-white/40 ml-1">/ 10%</span>
          </div>
        </div>
        <div className="w-px h-8 bg-white/5" />
        <div>
          <div className="text-[10px] uppercase tracking-widest text-[var(--text-muted)] mb-0.5">Status</div>
          <div className={`text-sm font-bold flex items-center gap-1.5 ${
            safeMode ? 'text-[var(--accent-red)] bg-[var(--accent-red)]/10 px-2 py-0.5 rounded' : 
            riskStatus.includes('DANGER') ? 'text-orange-500' : 
            'text-[var(--accent-green)]'
          }`}>
            {safeMode ? <ShieldAlert className="w-4 h-4" /> : riskStatus.includes('DANGER') ? <AlertTriangle className="w-4 h-4" /> : <ShieldCheck className="w-4 h-4" />}
            {safeMode ? 'SAFE MODE' : riskStatus}
          </div>
        </div>
      </div>

      {/* Right: Asset Selector + Connection */}
      <div className="flex items-center gap-4">
        
        {/* View Mode Toggle */}
        <div className="flex items-center bg-[#0f111a]/80 p-1 rounded-lg border border-white/5">
          <button
            onClick={() => setViewMode('SINGLE')}
            className={`p-1.5 rounded transition-all ${viewMode === 'SINGLE' ? 'bg-white/10 text-white shadow-sm' : 'text-white/40 hover:text-white/80'}`}
            title="Single Chart View"
          >
            <Maximize className="w-4 h-4" />
          </button>
          <button
            onClick={() => setViewMode('GRID')}
            className={`p-1.5 rounded transition-all ${viewMode === 'GRID' ? 'bg-white/10 text-[#3b82f6] shadow-sm' : 'text-white/40 hover:text-white/80'}`}
            title="Multi-Chart Grid"
          >
            <LayoutGrid className="w-4 h-4" />
          </button>
        </div>

        {viewMode === 'SINGLE' && (
          <select 
            value={activeAsset}
            onChange={(e) => setActiveAsset(e.target.value)}
            className="bg-[var(--bg-card-solid)] border border-white/10 rounded-lg px-3 py-1.5 text-sm font-mono text-[var(--text-primary)] outline-none focus:border-[var(--accent-blue)] cursor-pointer"
          >
            {availableAssets.map(a => <option key={a} value={a}>{a}</option>)}
          </select>
        )}
        
        <div className={`flex items-center gap-1.5 text-xs font-mono px-3 py-1.5 rounded-full ${
          connected 
            ? 'bg-[var(--accent-green)]/10 text-[var(--accent-green)] border border-[var(--accent-green)]/20' 
            : 'bg-[var(--accent-red)]/10 text-[var(--accent-red)] border border-[var(--accent-red)]/20'
        }`}>
          {connected ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
          {connected ? 'LIVE' : 'OFFLINE'}
        </div>
      </div>
    </div>
  );
}
