'use client';

import React, { useState, useEffect } from 'react';

export function SignalVerificationGrid() {
  const [signals, setSignals] = useState<any[]>([]);

  useEffect(() => {
    const fetchSignals = async () => {
      try {
        const res = await fetch('http://localhost:8000/api/telegram/signals');
        const data = await res.json();
        if (data.status === 'ok') setSignals(data.signals);
      } catch (e) {
        console.error(e);
      }
    };
    fetchSignals();
    const interval = setInterval(fetchSignals, 5000);
    return () => clearInterval(interval);
  }, []);

  const queueExecution = async (signalId: number) => {
    await fetch('http://localhost:8000/api/telegram/queue_execution', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ signal_id: signalId })
    });
    // Trigger refresh immediately
    const res = await fetch('http://localhost:8000/api/telegram/signals');
    const data = await res.json();
    if (data.status === 'ok') setSignals(data.signals);
  };

  return (
    <div className="space-y-4">
      <h3 className="text-lg font-bold text-slate-200">AI-Verified Trade Signals</h3>
      
      <div className="overflow-x-auto bg-card rounded-xl border border-card-border shadow-xl">
        <table className="w-full text-left text-sm whitespace-nowrap">
          <thead className="bg-slate-900/50 text-slate-400 text-xs uppercase tracking-wider">
            <tr>
              <th className="p-4">Time</th>
              <th className="p-4">Group</th>
              <th className="p-4">Action</th>
              <th className="p-4">Asset</th>
              <th className="p-4">Levels (Entry/SL/TP)</th>
              <th className="p-4">AI Score</th>
              <th className="p-4">Status</th>
              <th className="p-4 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-card-border">
            {signals.map((sig) => (
              <tr key={sig.id} className="hover:bg-slate-700/30 transition-colors group">
                <td className="p-4 text-slate-400">{new Date(sig.timestamp).toLocaleTimeString()}</td>
                <td className="p-4 text-slate-300 font-medium truncate max-w-[150px]">{sig.chat_name}</td>
                <td className="p-4">
                  <span className={`px-2 py-1 rounded text-xs font-bold ${sig.action === 'BUY' ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'}`}>
                    {sig.action}
                  </span>
                </td>
                <td className="p-4 font-bold text-slate-200">{sig.asset}</td>
                <td className="p-4 font-mono text-slate-400 text-xs">
                  E: {sig.entry_price || 'MKT'} <br/>
                  S: {sig.sl || '-'} <br/>
                  T: {sig.tp || '-'}
                </td>
                <td className="p-4">
                  <div className="flex items-center space-x-2">
                    <div className="w-16 h-2 bg-slate-700 rounded-full overflow-hidden">
                      <div 
                        className={`h-full ${sig.confidence_score > 70 ? 'bg-green-500' : sig.confidence_score > 40 ? 'bg-yellow-500' : 'bg-red-500'}`} 
                        style={{ width: `${sig.confidence_score}%` }}
                      ></div>
                    </div>
                    <span className="text-xs font-bold">{sig.confidence_score}%</span>
                  </div>
                </td>
                <td className="p-4">
                  <span className={`text-xs px-2 py-1 rounded border ${
                    sig.status === 'APPROVED' ? 'border-green-500/30 text-green-400 bg-green-500/10' :
                    sig.status === 'REJECTED' ? 'border-red-500/30 text-red-400 bg-red-500/10' :
                    sig.status === 'QUEUED_FOR_EXECUTION' ? 'border-blue-500/30 text-blue-400 bg-blue-500/10' :
                    'border-yellow-500/30 text-yellow-400 bg-yellow-500/10'
                  }`}>
                    {sig.status.replace(/_/g, ' ')}
                  </span>
                </td>
                <td className="p-4 text-right">
                  {sig.status === 'APPROVED' && (
                    <button 
                      onClick={() => queueExecution(sig.id)}
                      className="opacity-0 group-hover:opacity-100 transition-opacity bg-blue-600 hover:bg-blue-500 text-white px-3 py-1.5 rounded text-xs font-medium shadow"
                    >
                      Queue Exec
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {signals.length === 0 && (
              <tr>
                <td colSpan={8} className="p-8 text-center text-slate-500">No trading signals extracted yet.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
