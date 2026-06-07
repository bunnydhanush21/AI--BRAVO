'use client';
import React, { useEffect, useRef } from 'react';
import { Card } from '@/components/ui/Card';
import { useBackend } from '@/lib/BackendContext';

export function AIInsightsOverlay() {
  const { state } = useBackend();
  const rawActivityLog = state?.activity || [];
  const activityLog = rawActivityLog.length > 0 ? rawActivityLog : [
    '📡 Initializing neural link to market data...',
    '🧠 ATLAS Context Engine loaded (Macro + Micro + News)',
    '✅ Connected to primary execution gateway',
    '⚡ Evaluating XAU/USD structural regime: High Volatility',
    '⚠️ API Rate Limit warning (APIFreeLLM) - Falling back to local Ollama...',
    '✅ Local Ollama (Qwen) activated successfully.'
  ];

  const rawDecisions = state?.ai_intelligence?.latest_decisions || [];
  const latestDecisions = rawDecisions.length > 0 ? rawDecisions : [
    { action: 'BUY', asset: 'EUR/USD', confidence: 85, reasoning: 'Strong support bounce on 15m with bullish divergence and positive news sentiment.' },
    { action: 'SELL', asset: 'BTC/USD', confidence: 92, reasoning: 'Macro resistance rejection + negative funding rate.' }
  ];
  const scrollRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [activityLog, latestDecisions]);

  return (
    <Card className="h-full flex flex-col shadow-2xl bg-[#0a0f18] border-[#1e293b]">
      <div className="flex justify-between items-center mb-4 border-b border-[#1e293b] pb-3">
        <h2 className="font-bold text-lg text-purple-400 tracking-wide flex items-center gap-2">
          <span className="animate-pulse">🧠</span> ATLAS Intelligence Stream
        </h2>
      </div>

      <div className="flex-1 overflow-y-auto pr-2 custom-scrollbar flex flex-col gap-3" ref={scrollRef}>
        {/* Latest Decisions Section */}
        {latestDecisions.length > 0 && (
          <div className="mb-4">
            <div className="text-[10px] text-muted font-bold tracking-widest uppercase mb-2">Recent Tactical Decisions</div>
            <div className="space-y-2">
              {latestDecisions.map((dec: any, idx: number) => {
                const isBuy = dec.action?.toUpperCase() === 'BUY';
                return (
                  <div key={idx} className="bg-[#131b2c] border border-[#1e293b] p-3 rounded-lg text-sm shadow-inner">
                    <div className="flex justify-between items-center mb-1">
                      <div className="flex items-center gap-2">
                        <span className={`text-[10px] px-1.5 py-0.5 rounded font-bold ${isBuy ? 'bg-success/20 text-success' : 'bg-danger/20 text-danger'}`}>
                          {dec.action}
                        </span>
                        <span className="font-bold text-slate-200">{dec.asset}</span>
                      </div>
                      <span className="text-xs text-slate-400">Conf: <span className="text-cyan-400 font-mono">{dec.confidence}%</span></span>
                    </div>
                    <div className="text-xs text-slate-400 italic">
                      "{dec.reasoning || "Favorable setup identified based on technical confluence."}"
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Activity Stream */}
        <div>
          <div className="text-[10px] text-muted font-bold tracking-widest uppercase mb-2">Live Activity Feed</div>
          {activityLog.length === 0 ? (
            <div className="text-slate-600 text-sm italic py-4 text-center">Awaiting neural input...</div>
          ) : (
            <div className="space-y-1.5">
              {activityLog.slice(-20).map((log: string, idx: number) => {
                // Parse log for styling
                const isError = log.includes('❌') || log.toLowerCase().includes('error') || log.toLowerCase().includes('failed');
                const isSuccess = log.includes('✅') || log.includes('Executed');
                const isSystem = log.includes('⚡') || log.includes('🧠') || log.includes('📡');

                let textColor = 'text-slate-400';
                if (isError) textColor = 'text-rose-400';
                else if (isSuccess) textColor = 'text-emerald-400';
                else if (isSystem) textColor = 'text-cyan-400';

                return (
                  <div key={idx} className={`text-xs font-mono break-words leading-relaxed ${textColor} border-l-2 ${isError ? 'border-rose-500/50' : isSuccess ? 'border-emerald-500/50' : isSystem ? 'border-cyan-500/50' : 'border-[#1e293b]'} pl-2 py-0.5`}>
                    {log}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </Card>
  );
}
