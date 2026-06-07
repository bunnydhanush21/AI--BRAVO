'use client';
import React from 'react';
import { Card } from '@/components/ui/Card';
import { useBackend } from '@/lib/BackendContext';

export function LivePositionsPanel() {
  const { state, closePosition } = useBackend();
  const rawPositions = state?.user_state?.positions || [];
  const positions = rawPositions.length > 0 ? rawPositions : [
    { ticket: 'mock-1', symbol: 'EUR/USD', szi: 10000, entryPrice: 1.0950, pnl: 45.20 },
    { ticket: 'mock-2', symbol: 'BTC/USD', szi: -0.5, entryPrice: 64200.00, pnl: -120.50 },
    { ticket: 'mock-3', symbol: 'XAU/USD', szi: 50, entryPrice: 2350.10, pnl: 310.80 }
  ];

  return (
    <Card className="h-full flex flex-col shadow-2xl bg-gradient-to-br from-[#0f172a] to-[#1e293b] border-[#334155]">
      <div className="flex justify-between items-center mb-4 border-b border-[#334155] pb-3">
        <h2 className="font-bold text-lg text-cyan-400 tracking-wide">
          <span className="mr-2">🔴</span> Live Positions
        </h2>
        <div className="text-xs font-semibold px-2 py-1 bg-[#334155] rounded-md text-slate-300">
          {positions.length} Active
        </div>
      </div>
      
      <div className="flex-1 overflow-y-auto pr-2 space-y-3 custom-scrollbar">
        {positions.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-slate-500 space-y-2 py-8">
            <span className="text-3xl">📭</span>
            <p className="text-sm">No active positions</p>
          </div>
        ) : (
          positions.map((pos: any, idx: number) => {
            const isProfit = (pos.pnl || 0) >= 0;
            return (
              <div 
                key={idx} 
                className="group relative bg-[#1e293b]/50 hover:bg-[#334155]/80 backdrop-blur-sm p-4 rounded-xl border border-[#334155]/50 transition-all duration-300 shadow-md hover:shadow-cyan-500/10"
              >
                <div className="flex justify-between items-start mb-2">
                  <div className="flex items-center gap-2">
                    <span className={`text-[10px] px-2 py-0.5 rounded-sm font-bold tracking-wider ${pos.szi > 0 ? 'bg-success/20 text-success' : 'bg-danger/20 text-danger'}`}>
                      {pos.szi > 0 ? 'LONG' : 'SHORT'}
                    </span>
                    <span className="font-bold text-slate-200">{pos.coin || pos.symbol || 'UNKNOWN'}</span>
                  </div>
                  <div className={`font-mono text-lg font-bold ${isProfit ? 'text-emerald-400 drop-shadow-[0_0_8px_rgba(52,211,153,0.5)]' : 'text-rose-400 drop-shadow-[0_0_8px_rgba(251,113,133,0.5)]'}`}>
                    {isProfit ? '+' : ''}{pos.pnl ? pos.pnl.toFixed(2) : '0.00'}
                  </div>
                </div>
                
                <div className="grid grid-cols-2 gap-2 text-xs mb-3">
                  <div className="flex flex-col">
                    <span className="text-slate-500 uppercase tracking-wider text-[10px]">Size</span>
                    <span className="font-mono text-slate-300">{Math.abs(pos.szi || 0)}</span>
                  </div>
                  <div className="flex flex-col text-right">
                    <span className="text-slate-500 uppercase tracking-wider text-[10px]">Entry Price</span>
                    <span className="font-mono text-slate-300">{pos.entry_price || pos.entryPrice || '---'}</span>
                  </div>
                </div>

                {/* Hover Actions */}
                <div className="absolute inset-0 bg-slate-900/90 backdrop-blur-sm rounded-xl flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity duration-200 gap-2">
                  <button 
                    onClick={() => closePosition(pos.ticket || pos.id, 0.5)}
                    className="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 text-white text-xs font-bold rounded-lg transition-colors"
                  >
                    Close 50%
                  </button>
                  <button 
                    onClick={() => closePosition(pos.ticket || pos.id, 1.0)}
                    className="px-3 py-1.5 bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold rounded-lg transition-colors shadow-[0_0_15px_rgba(225,29,72,0.4)]"
                  >
                    Close ALL
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>
    </Card>
  );
}
