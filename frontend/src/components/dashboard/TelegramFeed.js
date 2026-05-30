import React from 'react';
import { useTradingStore } from '../store/tradingStore';

export default function TelegramFeed() {
  const { telegramSignals } = useTradingStore();

  return (
    <div className="glass-strong rounded-xl h-full flex flex-col overflow-hidden border-t-2 border-t-[var(--accent-neon)] animate-slide-in">
      <div className="p-3 border-b border-[var(--border-subtle)] flex justify-between items-center bg-[rgba(0,0,0,0.2)]">
        <h3 className="text-xs font-bold text-white tracking-wider flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-[var(--accent-neon)] animate-pulse-dot"></span>
          LIVE TELEGRAM FEED
        </h3>
        <span className="text-[10px] text-[var(--text-muted)] font-mono">
          {telegramSignals?.length || 0} MESSAGES
        </span>
      </div>
      
      <div className="flex-1 overflow-y-auto p-2 flex flex-col gap-2">
        {(!telegramSignals || telegramSignals.length === 0) ? (
          <div className="flex-1 flex items-center justify-center text-[var(--text-muted)] text-sm font-mono">
            Awaiting messages...
          </div>
        ) : (
          telegramSignals.map((sig, idx) => (
            <div key={idx} className="bg-[rgba(255,255,255,0.03)] border border-[rgba(255,255,255,0.05)] rounded-lg p-3 text-sm">
              <div className="flex justify-between items-start mb-2">
                <span className={`text-[10px] px-2 py-0.5 rounded font-mono font-bold ${
                  sig.status === 'parsed' ? 'bg-[rgba(8,153,129,0.2)] text-[var(--accent-green)]' : 
                  'bg-[rgba(242,54,69,0.2)] text-[var(--accent-red)]'
                }`}>
                  {sig.status.toUpperCase()}
                </span>
                <span className="text-[10px] text-[var(--text-muted)] font-mono">{new Date(sig.timestamp).toLocaleTimeString()}</span>
              </div>
              <p className="text-gray-300 text-xs font-mono leading-relaxed bg-[rgba(0,0,0,0.3)] p-2 rounded mb-2 whitespace-pre-wrap break-all">
                {sig.raw_text}
              </p>
              {sig.status === 'parsed' && sig.parsed_json && (
                <div className="mt-2 text-xs font-mono">
                  {(() => {
                    try {
                      const data = JSON.parse(sig.parsed_json);
                      return (
                        <div className="grid grid-cols-2 gap-1 bg-[rgba(41,98,255,0.1)] p-2 rounded border border-[rgba(41,98,255,0.2)]">
                          <div className="text-[var(--text-muted)]">ASSET: <span className="text-white">{data.asset}</span></div>
                          <div className="text-[var(--text-muted)]">DIR: <span className={data.direction === 'BUY' ? 'text-[var(--accent-green)]' : 'text-[var(--accent-red)]'}>{data.direction}</span></div>
                          <div className="text-[var(--text-muted)]">ENTRY: <span className="text-white">{data.entry || 'MARKET'}</span></div>
                          <div className="text-[var(--text-muted)]">SL: <span className="text-white">{data.sl}</span></div>
                        </div>
                      );
                    } catch(e) { return null; }
                  })()}
                </div>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
