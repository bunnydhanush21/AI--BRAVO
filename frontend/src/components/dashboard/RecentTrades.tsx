'use client';

import React, { useState } from 'react';
import { Card } from '../ui/Card';
import { useBackend } from '@/lib/BackendContext';
import { AgentDebateModal } from './AgentDebateModal';

export function RecentTrades() {
  const { state, closePosition } = useBackend();
  const [closing, setClosing] = useState<string | null>(null);
  const [inspectAsset, setInspectAsset] = useState<string | null>(null);

  const positions = state.user_state?.positions || [];

  const handleClose = async (ticket: string) => {
    setClosing(ticket);
    await closePosition(ticket);
    setClosing(null);
  };

  return (
    <>
      <AgentDebateModal 
        isOpen={!!inspectAsset} 
        onClose={() => setInspectAsset(null)} 
        asset={inspectAsset || undefined} 
      />
      <Card className="flex flex-col h-full overflow-hidden">
        <div className="font-semibold mb-3 px-1 text-[#06b6d4] flex items-center gap-2">
          <span>📋</span> Active Positions
        </div>
        <div className="flex-1 overflow-y-auto pr-1">
          {positions.length === 0 ? (
            <div className="text-center py-6 text-xs text-muted">
              No active positions.
            </div>
          ) : (
            <div className="space-y-1">
              {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
              {positions.map((trade: any, i: number) => {
                const isProfit = (trade.profit || 0) >= 0;
                return (
                  <div 
                    key={trade.ticket || i} 
                    className="flex justify-between items-center py-2 px-3 hover:bg-[#1a2840] rounded-lg transition-colors border border-transparent hover:border-card-border"
                  >
                    <div>
                      <span className="font-semibold text-sm mr-2">{trade.symbol || trade.asset}</span>
                      <span className={trade.type === 0 || trade.dir === 'BUY' ? "text-success font-bold text-[10px]" : "text-danger font-bold text-[10px]"}>
                        {trade.type === 0 || trade.dir === 'BUY' ? 'BUY' : 'SELL'}
                      </span>
                      <div className="text-[10px] text-muted mt-0.5 font-mono">Lot: {trade.volume || trade.lots} • Entry: {trade.price_open || trade.entry}</div>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className={`font-bold font-mono text-sm ${isProfit ? 'text-success' : 'text-danger'}`}>
                        {isProfit ? '+' : ''}${(trade.profit || trade.pnl || 0).toFixed(2)}
                      </span>
                      <button 
                        onClick={() => setInspectAsset(trade.symbol || trade.asset)}
                        className="text-[10px] bg-cyan-900/30 text-cyan-400 hover:bg-cyan-900/60 border border-cyan-800/50 px-2 py-1 rounded transition-colors"
                      >
                        Inspect AI 🧠
                      </button>
                      <button 
                        onClick={() => handleClose(trade.ticket)}
                        disabled={closing === trade.ticket}
                        className="text-[10px] bg-danger/20 text-danger hover:bg-danger hover:text-white px-2 py-1 rounded transition-colors disabled:opacity-50"
                      >
                        {closing === trade.ticket ? '...' : 'Close'}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </Card>
    </>
  );
}
