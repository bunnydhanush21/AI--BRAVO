import { useTradingStore } from '../store/tradingStore';
import { Brain, BarChart3, Newspaper, Settings, ChevronLeft, ChevronRight, Activity, Zap, Play, Square } from 'lucide-react';

export default function Sidebar() {
  const { connected, agentRunning, sidebarCollapsed, toggleSidebar, cycle, startAgent, shutdown } = useTradingStore();
  
  const navItems = [
    { icon: BarChart3, label: 'Dashboard', active: true },
    { icon: Brain, label: 'AI Engine', active: false },
    { icon: Newspaper, label: 'News', active: false },
    { icon: Activity, label: 'Analytics', active: false },
    { icon: Settings, label: 'Settings', active: false },
  ];

  return (
    <div className={`glass-strong h-full flex flex-col rounded-xl transition-all duration-300 ${sidebarCollapsed ? 'w-16' : 'w-[220px]'}`}>
      {/* Logo */}
      <div className="p-4 flex items-center gap-3 border-b border-white/5">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[var(--accent-blue)] to-[#6366f1] flex items-center justify-center shadow-lg shrink-0">
          <Zap className="w-4 h-4 text-white" />
        </div>
        {!sidebarCollapsed && (
          <div className="animate-slide-in">
            <div className="text-sm font-bold tracking-wide">AI BRAVO</div>
            <div className="text-[10px] text-[var(--text-muted)] font-mono">ATLAS ENGINE</div>
          </div>
        )}
      </div>

      {/* Agent Status */}
      <div className="px-3 py-3 border-b border-white/5">
        <div className={`flex items-center gap-2 ${sidebarCollapsed ? 'justify-center' : ''}`}>
          <div 
            className="w-2.5 h-2.5 rounded-full shrink-0"
            style={{
              background: agentRunning ? 'var(--accent-green)' : connected ? 'var(--accent-yellow)' : 'var(--accent-red)',
              animation: agentRunning ? 'pulse-dot 2s ease-in-out infinite' : 'none',
            }}
          />
          {!sidebarCollapsed && (
            <span className="text-xs text-[var(--text-secondary)] animate-slide-in">
              {agentRunning ? 'Agent Active' : connected ? 'Connected' : 'Disconnected'}
            </span>
          )}
        </div>
        {!sidebarCollapsed && (
          <div className="text-[10px] text-[var(--text-muted)] font-mono mt-1 animate-slide-in">
            Cycle #{cycle}
          </div>
        )}
      </div>

      {/* Navigation */}
      <nav className="flex-1 py-3 px-2 space-y-1">
        {navItems.map((item) => (
          <button 
            key={item.label}
            className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-all btn-click ${
              item.active 
                ? 'bg-[var(--accent-blue)]/15 text-[var(--accent-neon)] neon-border-blue' 
                : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-white/5'
            } ${sidebarCollapsed ? 'justify-center' : ''}`}
          >
            <item.icon className="w-4 h-4 shrink-0" />
            {!sidebarCollapsed && <span className="animate-slide-in">{item.label}</span>}
          </button>
        ))}
      </nav>

      {/* Agent Control */}
      <div className="px-3 py-3 border-t border-white/5 space-y-2">
        {!sidebarCollapsed ? (
          <>
            <button 
              onClick={agentRunning ? shutdown : startAgent}
              className={`w-full flex items-center justify-center gap-2 py-2.5 rounded-lg text-xs font-bold btn-click transition-all ${
                agentRunning 
                  ? 'bg-[var(--accent-red)]/15 text-[var(--accent-red)] border border-[var(--accent-red)]/30 hover:bg-[var(--accent-red)]/25' 
                  : 'bg-[var(--accent-green)]/15 text-[var(--accent-green)] border border-[var(--accent-green)]/30 hover:bg-[var(--accent-green)]/25'
              }`}
            >
              {agentRunning ? <Square className="w-3 h-3" /> : <Play className="w-3 h-3" />}
              {agentRunning ? 'STOP AGENT' : 'START AGENT'}
            </button>
          </>
        ) : (
          <button 
            onClick={agentRunning ? shutdown : startAgent}
            className={`w-full flex items-center justify-center py-2.5 rounded-lg btn-click ${
              agentRunning ? 'text-[var(--accent-red)]' : 'text-[var(--accent-green)]'
            }`}
          >
            {agentRunning ? <Square className="w-4 h-4" /> : <Play className="w-4 h-4" />}
          </button>
        )}
      </div>

      {/* Collapse Toggle */}
      <button 
        onClick={toggleSidebar}
        className="p-3 border-t border-white/5 flex items-center justify-center text-[var(--text-muted)] hover:text-[var(--text-primary)] transition-colors btn-click"
      >
        {sidebarCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
      </button>
    </div>
  );
}
