import React from 'react';
import { useTradingStore } from '../store/tradingStore';

export default function AIAnalysisViewer() {
  const { telegramSignals } = useTradingStore();

  // Find the most recently parsed valid signal that has analysis
  const latestSignal = telegramSignals?.find(s => s.status === 'parsed' && s.parsed_json);
  let analysis = null;
  let parsed = null;

  if (latestSignal) {
    try {
      parsed = JSON.parse(latestSignal.parsed_json);
      // In Phase 3, we wired it to store "analysis" and "final_confidence" in the same struct
      // If it's not stored in SQLite yet, this handles gracefully
      analysis = parsed.analysis; 
    } catch(e) {}
  }

  return (
    <div className="glass-strong rounded-xl h-full flex flex-col overflow-hidden border-t-2 border-t-[var(--accent-blue)] animate-slide-in">
      <div className="p-3 border-b border-[var(--border-subtle)] flex justify-between items-center bg-[rgba(0,0,0,0.2)]">
        <h3 className="text-xs font-bold text-white tracking-wider flex items-center gap-2">
          <span className="text-[var(--accent-blue)]">🧠</span>
          AI ANALYSIS & REASONING
        </h3>
        {parsed && (
           <span className={`text-[10px] px-2 py-0.5 rounded font-mono font-bold ${
            parsed.execution_action === 'EXECUTE' ? 'bg-[rgba(8,153,129,0.2)] text-[var(--accent-green)]' : 
            parsed.execution_action === 'REJECT' ? 'bg-[rgba(242,54,69,0.2)] text-[var(--accent-red)]' :
            'bg-[rgba(247,147,26,0.2)] text-[var(--accent-yellow)]'
          }`}>
            {parsed.execution_action || 'EVALUATING...'}
          </span>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-4">
        {!parsed ? (
          <div className="flex-1 flex items-center justify-center text-[var(--text-muted)] text-sm font-mono">
            Waiting for AI analysis...
          </div>
        ) : (
          <>
            {/* Confidence Score */}
            <div>
              <div className="flex justify-between text-xs font-mono text-[var(--text-secondary)] mb-1">
                <span>Final Confidence Probability</span>
                <span className="text-white">{(parsed.final_confidence * 100).toFixed(1)}%</span>
              </div>
              <div className="w-full bg-[rgba(255,255,255,0.05)] rounded-full h-2">
                <div 
                  className={`h-2 rounded-full ${parsed.final_confidence >= 0.7 ? 'bg-[var(--accent-green)] shadow-[var(--shadow-neon-green)]' : parsed.final_confidence >= 0.4 ? 'bg-[var(--accent-yellow)]' : 'bg-[var(--accent-red)] shadow-[var(--shadow-neon-red)]'}`} 
                  style={{ width: `${Math.min(Math.max(parsed.final_confidence * 100, 0), 100)}%` }}
                ></div>
              </div>
            </div>

            {/* Contextual Market Analysis */}
            {analysis && (
              <div className="bg-[rgba(255,255,255,0.02)] border border-[rgba(255,255,255,0.05)] rounded p-3">
                <h4 className="text-[10px] font-bold text-[var(--text-muted)] mb-2 uppercase tracking-wider">Market Contextualization</h4>
                <p className="text-xs text-gray-300 font-mono leading-relaxed">
                  {analysis.market_context || "No context provided."}
                </p>
                <div className="mt-3 grid grid-cols-2 gap-2 text-xs font-mono">
                  <div className="flex flex-col">
                    <span className="text-[var(--text-muted)] text-[10px]">Structure Support</span>
                    <span className={analysis.is_favorable ? 'text-[var(--accent-green)]' : 'text-[var(--accent-red)]'}>
                      {analysis.is_favorable ? 'FAVORABLE' : 'UNFAVORABLE'}
                    </span>
                  </div>
                  <div className="flex flex-col">
                    <span className="text-[var(--text-muted)] text-[10px]">Confidence Modifier</span>
                    <span className="text-white">{analysis.confidence_modifier}x</span>
                  </div>
                </div>
              </div>
            )}

            {/* Signal Details */}
            <div className="bg-[rgba(255,255,255,0.02)] border border-[rgba(255,255,255,0.05)] rounded p-3">
               <h4 className="text-[10px] font-bold text-[var(--text-muted)] mb-2 uppercase tracking-wider">Extracted Parameters</h4>
               <div className="grid grid-cols-2 gap-y-2 text-xs font-mono">
                  <div className="text-[var(--text-muted)]">Asset: <span className="text-white">{parsed.asset}</span></div>
                  <div className="text-[var(--text-muted)]">Direction: <span className="text-white">{parsed.direction}</span></div>
                  <div className="text-[var(--text-muted)]">Entry: <span className="text-white">{parsed.entry || 'Market'}</span></div>
                  <div className="text-[var(--text-muted)]">Stop Loss: <span className="text-white">{parsed.sl}</span></div>
                  <div className="text-[var(--text-muted)]">Take Profit: <span className="text-white">{parsed.tp || 'N/A'}</span></div>
               </div>
               {parsed.rationale && (
                 <p className="mt-2 pt-2 border-t border-[rgba(255,255,255,0.05)] text-xs text-gray-400 font-mono">
                   "{parsed.rationale}"
                 </p>
               )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
