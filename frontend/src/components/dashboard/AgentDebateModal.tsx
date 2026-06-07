'use client';

import React, { useState, useEffect } from 'react';
import { Card } from '../ui/Card';

interface DebateModalProps {
  isOpen: boolean;
  onClose: () => void;
  ticket?: string;
  asset?: string;
}

export function AgentDebateModal({ isOpen, onClose, ticket, asset }: DebateModalProps) {
  const [entries, setEntries] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showRaw, setShowRaw] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setLoading(true);
      fetch('/api/diary')
        .then(res => res.json())
        .then(data => {
          if (data.status === 'ok') {
            // Filter by asset if provided, otherwise just show latest
            const relevant = asset 
              ? data.entries.filter((e: any) => e.trigger_asset?.includes(asset)) 
              : data.entries;
            setEntries(relevant);
          }
          setLoading(false);
        })
        .catch(() => setLoading(false));
    }
  }, [isOpen, asset]);

  if (!isOpen) return null;

  const entry = entries[0]; // Show the most recent relevant entry

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
      <Card className="w-full max-w-6xl max-h-[90vh] flex flex-col shadow-2xl border-cyan-900/50">
        <div className="flex justify-between items-center mb-4 border-b border-white/10 pb-4">
          <h2 className="text-xl font-bold text-cyan-400 flex items-center gap-2">
            🧠 ATLAS Agent Debate
            {asset && <span className="text-white text-sm bg-cyan-900/40 px-2 py-1 rounded ml-2">{asset}</span>}
          </h2>
          <div className="flex gap-4">
            <button
              onClick={() => setShowRaw(!showRaw)}
              className={`text-xs px-3 py-1.5 rounded transition-colors ${showRaw ? 'bg-cyan-500 text-white' : 'bg-white/10 text-white hover:bg-white/20'}`}
            >
              {showRaw ? 'Hide Raw Prompts' : 'View Raw Prompts'}
            </button>
            <button onClick={onClose} className="text-white/50 hover:text-white transition-colors">
              ✕
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto min-h-0 custom-scrollbar pr-2">
          {loading ? (
            <div className="flex items-center justify-center h-40 text-cyan-400/50 animate-pulse">Loading AI intelligence...</div>
          ) : !entry ? (
            <div className="flex items-center justify-center h-40 text-muted">No recent AI evaluation found for this asset.</div>
          ) : (
            <div className="space-y-6">
              
              {/* Context Summary */}
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
                <div className="bg-black/30 p-3 rounded border border-white/5">
                  <div className="text-muted mb-1">Time</div>
                  <div className="font-mono">{new Date(entry.timestamp).toLocaleString()}</div>
                </div>
                <div className="bg-black/30 p-3 rounded border border-white/5">
                  <div className="text-muted mb-1">Decision</div>
                  <div className="font-bold text-white">
                    {entry.parsed_decisions?.map((d:any) => `${d.asset}: ${d.action} (${d.confidence}%)`).join(', ') || 'HOLD'}
                  </div>
                </div>
                <div className="bg-black/30 p-3 rounded border border-white/5 col-span-2">
                  <div className="text-muted mb-1">Regime</div>
                  <div className="truncate">{JSON.stringify(entry.regime_context || 'Neutral')}</div>
                </div>
              </div>

              {showRaw ? (
                <div className="space-y-4">
                  <div>
                    <h3 className="text-sm font-bold text-cyan-500 mb-2">SYSTEM PROMPT</h3>
                    <pre className="bg-black/50 p-4 rounded text-[10px] text-green-400 font-mono overflow-x-auto border border-green-900/30 whitespace-pre-wrap">
                      {entry.system_prompt}
                    </pre>
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-cyan-500 mb-2">USER PROMPT</h3>
                    <pre className="bg-black/50 p-4 rounded text-[10px] text-green-400 font-mono overflow-x-auto border border-green-900/30 whitespace-pre-wrap">
                      {entry.user_prompt}
                    </pre>
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-cyan-500 mb-2">RAW LLM RESPONSE</h3>
                    <pre className="bg-black/50 p-4 rounded text-[10px] text-green-400 font-mono overflow-x-auto border border-green-900/30 whitespace-pre-wrap">
                      {entry.raw_response}
                    </pre>
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                  {/* Technical Analyst */}
                  <div className="flex flex-col">
                    <h3 className="text-sm font-bold text-blue-400 border-b border-blue-900 pb-2 mb-3">📈 Technical Analyst</h3>
                    <div className="bg-blue-950/20 flex-1 p-4 rounded border border-blue-900/30 text-xs text-blue-100 whitespace-pre-wrap font-mono leading-relaxed">
                      {entry.technical_report || "No technical report available."}
                    </div>
                  </div>

                  {/* Sentiment Analyst */}
                  <div className="flex flex-col">
                    <h3 className="text-sm font-bold text-purple-400 border-b border-purple-900 pb-2 mb-3">🎭 Sentiment Analyst</h3>
                    <div className="bg-purple-950/20 flex-1 p-4 rounded border border-purple-900/30 text-xs text-purple-100 whitespace-pre-wrap font-mono leading-relaxed">
                      {entry.sentiment_report || entry.sentiment_context || "No sentiment report available."}
                    </div>
                  </div>

                  {/* Executive Rationale */}
                  <div className="flex flex-col">
                    <h3 className="text-sm font-bold text-cyan-400 border-b border-cyan-900 pb-2 mb-3">⚖️ Executive Rationale</h3>
                    <div className="bg-cyan-950/20 flex-1 p-4 rounded border border-cyan-900/30 text-xs text-cyan-100 whitespace-pre-wrap font-mono leading-relaxed">
                      {entry.debate_transcript ? `--- DEBATE ---\n${entry.debate_transcript}\n\n--- RATIONALE ---\n${entry.raw_response}` : entry.raw_response}
                    </div>
                  </div>
                </div>
              )}

            </div>
          )}
        </div>
      </Card>
    </div>
  );
}
