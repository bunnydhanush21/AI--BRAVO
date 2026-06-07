import React, { useEffect, useRef, useState } from 'react';
import { createChart, ColorType, CandlestickSeries } from 'lightweight-charts';
import { Card } from '@/components/ui/Card';

// Dummy data generator since backend isn't wired up yet
function generateData() {
  const data = [];
  let time = Math.floor(Date.now() / 1000) - 100 * 86400;
  let price = 65000;
  for (let i = 0; i < 100; i++) {
    const change = (Math.random() - 0.5) * 1000;
    const open = price;
    const close = price + change;
    const high = Math.max(open, close) + Math.random() * 500;
    const low = Math.min(open, close) - Math.random() * 500;
    data.push({ time, open, high, low, close });
    time += 86400;
    price = close;
  }
  return data;
}

export function AnalysisModule() {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const [asset, setAsset] = useState('BTC/USD');

  useEffect(() => {
    if (!chartContainerRef.current) return;

    const handleResize = () => {
      chart.applyOptions({ width: chartContainerRef.current?.clientWidth });
    };

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: '#94a3b8',
      },
      grid: {
        vertLines: { color: 'rgba(255, 255, 255, 0.05)' },
        horzLines: { color: 'rgba(255, 255, 255, 0.05)' },
      },
      width: chartContainerRef.current.clientWidth,
      height: 400,
    });
    
    chart.timeScale().fitContent();

    const candlestickSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#22c55e',
      downColor: '#ef4444',
      borderVisible: false,
      wickUpColor: '#22c55e',
      wickDownColor: '#ef4444',
    });

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    candlestickSeries.setData(generateData() as any);

    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
    };
  }, [asset]);

  return (
    <div className="flex flex-col gap-4 animate-in fade-in duration-300">
      <div className="flex justify-between items-center mb-2">
        <h1 className="text-xl font-bold tracking-tight text-white flex items-center gap-2"><span>📊</span> Advanced Technical Analysis</h1>
        <select 
          value={asset} 
          onChange={e => setAsset(e.target.value)}
          className="w-40 bg-slate-800/50 backdrop-blur-md border border-white/10 text-white rounded-lg px-3 py-1 outline-none"
        >
          <option>BTC/USD</option>
          <option>EUR/USD</option>
          <option>XAU/USD</option>
        </select>
      </div>

      <div className="bg-slate-900/60 backdrop-blur-md border border-white/10 rounded-2xl p-4 shadow-xl">
        <div ref={chartContainerRef} className="w-full h-[400px]" />
      </div>
      
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-slate-900/60 backdrop-blur-md border border-white/10 border-t-4 border-t-green-500 rounded-2xl p-4 shadow-xl relative overflow-hidden">
          <div className="absolute top-0 right-0 w-32 h-32 bg-green-500/10 blur-3xl rounded-full" />
          <div className="text-xs text-slate-400 mb-1 font-bold tracking-wider uppercase">Overall Trend</div>
          <div className="text-2xl font-bold text-green-400">Uptrend</div>
          <div className="text-xs text-slate-500 mt-1">Based on MA200</div>
        </div>
        <div className="bg-slate-900/60 backdrop-blur-md border border-white/10 border-t-4 border-t-yellow-500 rounded-2xl p-4 shadow-xl relative overflow-hidden">
          <div className="absolute top-0 right-0 w-32 h-32 bg-yellow-500/10 blur-3xl rounded-full" />
          <div className="text-xs text-slate-400 mb-1 font-bold tracking-wider uppercase">RSI Signal</div>
          <div className="text-2xl font-bold text-yellow-400">68.4</div>
          <div className="text-xs text-slate-500 mt-1">Approaching Overbought</div>
        </div>
        <div className="bg-slate-900/60 backdrop-blur-md border border-white/10 border-t-4 border-t-green-500 rounded-2xl p-4 shadow-xl relative overflow-hidden">
          <div className="absolute top-0 right-0 w-32 h-32 bg-green-500/10 blur-3xl rounded-full" />
          <div className="text-xs text-slate-400 mb-1 font-bold tracking-wider uppercase">MACD Signal</div>
          <div className="text-2xl font-bold text-green-400">▲ BULLISH</div>
          <div className="text-xs text-slate-500 mt-1">Positive Crossover</div>
        </div>
      </div>
    </div>
  );
}
