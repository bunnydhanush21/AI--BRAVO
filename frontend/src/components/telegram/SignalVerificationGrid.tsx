'use client';

import React, { useState, useEffect } from 'react';
import { API } from '@/lib/api';

export function SignalVerificationGrid() {
  const [signals, setSignals] = useState<any[]>([]);

  useEffect(() => {
    const fetchSignals = async () => {
      try {
        const res = await fetch(API.url('/api/telegram/signals'));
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
    await fetch(API.url('/api/telegram/queue_execution'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ signal_id: signalId })
    });
    // Trigger refresh immediately
    const res = await fetch(API.url('/api/telegram/signals'));
    const data = await res.json();
    if (data.status === 'ok') setSignals(data.signals);
  };

  return (
    <div className="w-full h-full bg-transparent overflow-auto">
      <table className="w-full text-left text-[10px] whitespace-nowrap font-mono">
        <thead className="bg-[#111] text-[#777] uppercase tracking-widest sticky top-0">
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
          <tbody className="divide-y divide-[#222]">
            {signals.map((sig) => (
              <tr key={sig.id} className="hover:bg-[#1a1a1a] group">
                <td className="p-2 text-[#888]">{new Date(sig.timestamp).toLocaleTimeString()}</td>
                <td className="p-2 text-[#ccc] truncate max-w-[100px]">{sig.chat_name}</td>
                <td className="p-2">
                  <span className={`px-1 rounded font-bold ${sig.action === 'BUY' ? 'text-green-500' : 'text-red-500'}`}>
                    {sig.action}
                  </span>
                </td>
                <td className="p-2 font-bold text-white">{sig.asset}</td>
                <td className="p-2 text-[#888]">
                  E: {sig.entry_price || 'MKT'} S: {sig.sl || '-'} T: {sig.tp || '-'}
                </td>
                <td className="p-2">
                  <span className={`${sig.confidence_score > 70 ? 'text-green-500' : sig.confidence_score > 40 ? 'text-yellow-500' : 'text-red-500'}`}>
                    {sig.confidence_score}%
                  </span>
                </td>
                <td className="p-2">
                  <span className={`${
                    sig.status === 'APPROVED' ? 'text-green-500' :
                    sig.status === 'REJECTED' ? 'text-red-500' :
                    sig.status === 'QUEUED_FOR_EXECUTION' ? 'text-blue-500' :
                    'text-yellow-500'
                  }`}>
                    {sig.status.replace(/_/g, ' ')}
                  </span>
                </td>
                <td className="p-2 text-right">
                  {sig.status === 'APPROVED' && (
                    <button 
                      onClick={() => queueExecution(sig.id)}
                      className="opacity-0 group-hover:opacity-100 bg-[#333] hover:bg-[#444] text-white px-2 py-1 rounded-sm text-[9px] uppercase font-bold"
                    >
                      EXECUTE
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {signals.length === 0 && (
              <tr>
                <td colSpan={8} className="p-4 text-center text-[#555]">NO SIGNALS</td>
              </tr>
            )}
          </tbody>
        </table>
    </div>
  );
}
