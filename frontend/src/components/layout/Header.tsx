'use client';

import React, { useEffect, useState } from 'react';

// Hardcoded for now; later we fetch from our backend
const mockPrices = {
  'BTC/USD': '67,500',
  'EUR/USD': '1.0823',
  'XAU/USD': '2,342.50',
};

export function Header() {
  const [mounted, setMounted] = useState(false);
  const [time, setTime] = useState('');

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMounted(true);
    setTime(new Date().toLocaleTimeString());
    const int = setInterval(() => {
      setTime(new Date().toLocaleTimeString());
    }, 1000);
    return () => clearInterval(int);
  }, []);

  return (
    <header className="bg-card border-b border-card-border px-5 py-2.5 flex items-center justify-between sticky top-0 z-50">
      <div className="flex items-center gap-3">
        <div className="w-9 h-9 bg-gradient-to-br from-primary to-purple-600 rounded-lg flex items-center justify-center text-lg shadow-lg">
          ⚡
        </div>
        <div>
          <div className="font-bold text-base tracking-tight">AI Bravo V2</div>
          <div className="text-[11px] text-muted font-medium">Institutional Trading Engine</div>
        </div>
      </div>

      {/* Top Ticker */}
      <div className="flex gap-6 items-center">
        {Object.entries(mockPrices).map(([pair, price]) => (
          <div key={pair} className="text-center">
            <div className="text-[10px] text-muted font-medium">{pair}</div>
            <div className="text-[13px] font-bold">{price}</div>
          </div>
        ))}
      </div>

      {/* Live Status */}
      <div className="flex items-center gap-2">
        <span className="inline-block w-2 h-2 bg-success rounded-full animate-pulse shadow-[0_0_8px_rgba(34,197,94,0.6)]"></span>
        <span className="text-[11px] text-success font-semibold tracking-wide">LIVE</span>
        <span className="text-[11px] text-muted ml-2 font-mono">{mounted ? time : '...'}</span>
      </div>
    </header>
  );
}
