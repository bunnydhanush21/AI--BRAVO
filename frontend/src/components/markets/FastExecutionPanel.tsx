'use client';

import React, { useState } from 'react';
import clsx from 'clsx';
import { API } from '@/lib/api';

export function FastExecutionPanel() {
  const [lotSize, setLotSize] = useState('0.10');
  const [toast, setToast] = useState<{msg: string, type: 'success' | 'error'} | null>(null);

  const showToast = (msg: string, type: 'success' | 'error') => {
    setToast({ msg, type });
    setTimeout(() => setToast(null), 3000);
  };

  const executeTrade = async (action: 'BUY' | 'SELL', symbol: string) => {
    const lot = parseFloat(lotSize);
    const startTime = performance.now();
    try {
      const res = await fetch(API.url('/api/execute'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, symbol, lot })
      });
      const data = await res.json();
      const latency = Math.round(performance.now() - startTime);

      if (data.status === 'ok') {
        showToast(`${action} ${lot} ${symbol} Executed! (${latency}ms)`, 'success');
      } else {
        showToast(`Error: ${data.message}`, 'error');
      }
    } catch (e: any) {
      showToast(`Network Error: ${e.message}`, 'error');
    }
  };

  const closeAll = async () => {
    const startTime = performance.now();
    try {
      const res = await fetch(API.url('/api/order'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'CLOSE_ALL' })
      });
      const data = await res.json();
      const latency = Math.round(performance.now() - startTime);

      if (data.status === 'ok') {
        showToast(`All Positions Closing Queue Triggered! (${latency}ms)`, 'success');
      } else {
        showToast(`Error: ${data.message}`, 'error');
      }
    } catch (e: any) {
      showToast(`Network Error: ${e.message}`, 'error');
    }
  };

  return (
    <div className="bg-card border border-card-border rounded-xl p-6 shadow-sm relative overflow-hidden">
      <div className="absolute top-0 right-0 w-64 h-64 bg-primary/5 rounded-full blur-3xl -translate-y-1/2 translate-x-1/3 pointer-events-none" />
      
      <div className="flex justify-between items-center mb-6">
        <div>
          <h2 className="text-xl font-bold bg-gradient-to-r from-blue-400 to-indigo-400 bg-clip-text text-transparent">Millisecond Fast Execution</h2>
          <p className="text-sm text-slate-400 mt-1">Ultra-low latency terminal directly connected to MT5</p>
        </div>
        
        <div className="flex items-center space-x-3 bg-background p-2 rounded-lg border border-card-border">
          <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider pl-2">Lot Size</label>
          <input 
            type="number" 
            step="0.01" 
            min="0.01" 
            value={lotSize} 
            onChange={(e) => setLotSize(e.target.value)}
            className="bg-slate-800 border border-slate-700 text-white font-mono font-bold w-24 px-3 py-1.5 rounded-md focus:border-blue-500 outline-none text-center"
          />
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        {['EURUSD', 'GBPUSD', 'XAUUSD', 'US30'].map(pair => (
          <div key={pair} className="bg-slate-800/50 border border-slate-700/50 rounded-lg p-4 text-center hover:bg-slate-800 hover:border-slate-600 transition-all duration-200">
            <h3 className="font-bold text-lg mb-4 tracking-wide">{pair}</h3>
            <div className="flex space-x-2">
              <button 
                onClick={() => executeTrade('BUY', pair)}
                className="flex-1 py-2 bg-gradient-to-b from-green-500 to-green-600 hover:from-green-400 hover:to-green-500 text-white rounded font-bold uppercase shadow-[0_0_10px_rgba(34,197,94,0.3)] active:scale-95 transition-transform"
              >
                Buy
              </button>
              <button 
                onClick={() => executeTrade('SELL', pair)}
                className="flex-1 py-2 bg-gradient-to-b from-red-500 to-red-600 hover:from-red-400 hover:to-red-500 text-white rounded font-bold uppercase shadow-[0_0_10px_rgba(239,68,68,0.3)] active:scale-95 transition-transform"
              >
                Sell
              </button>
            </div>
          </div>
        ))}
      </div>

      <button 
        onClick={closeAll}
        className="w-full py-4 bg-gradient-to-r from-red-900/40 via-red-800/40 to-red-900/40 hover:from-red-800/60 hover:via-red-700/60 hover:to-red-800/60 border border-red-500/30 text-red-200 font-bold uppercase tracking-widest rounded-lg transition-all active:bg-red-900"
      >
        🚨 Panic Close All Positions
      </button>

      {/* Toast Notification */}
      {toast && (
        <div className={clsx(
          "absolute bottom-4 right-4 px-4 py-3 rounded-lg shadow-2xl border flex items-center space-x-3 transition-all animate-in slide-in-from-bottom-5",
          toast.type === 'success' ? 'bg-green-900/90 border-green-500 text-green-100' : 'bg-red-900/90 border-red-500 text-red-100'
        )}>
          {toast.type === 'success' ? (
            <svg className="w-5 h-5 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M5 13l4 4L19 7"></path></svg>
          ) : (
            <svg className="w-5 h-5 text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12"></path></svg>
          )}
          <span className="font-medium text-sm">{toast.msg}</span>
        </div>
      )}
    </div>
  );
}
