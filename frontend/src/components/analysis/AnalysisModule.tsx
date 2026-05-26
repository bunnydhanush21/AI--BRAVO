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
        textColor: '#64748b',
      },
      grid: {
        vertLines: { color: '#1a2840' },
        horzLines: { color: '#1a2840' },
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
        <h1 className="text-2xl font-bold tracking-tight">📊 Technical Analysis</h1>
        <select 
          value={asset} 
          onChange={e => setAsset(e.target.value)}
          className="w-40"
        >
          <option>BTC/USD</option>
          <option>EUR/USD</option>
          <option>XAU/USD</option>
        </select>
      </div>

      <Card className="p-1">
        <div ref={chartContainerRef} className="w-full h-[400px]" />
      </Card>
      
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card className="border-t-4 border-success">
          <div className="text-xs text-muted mb-1">Overall Trend</div>
          <div className="text-xl font-bold text-success">Uptrend</div>
          <div className="text-[11px] text-muted mt-1">Based on MA200</div>
        </Card>
        <Card className="border-t-4 border-warning">
          <div className="text-xs text-muted mb-1">RSI Signal</div>
          <div className="text-xl font-bold text-warning">68.4</div>
          <div className="text-[11px] text-muted mt-1">Approaching Overbought</div>
        </Card>
        <Card className="border-t-4 border-success">
          <div className="text-xs text-muted mb-1">MACD Signal</div>
          <div className="text-xl font-bold text-success">▲ BULLISH</div>
          <div className="text-[11px] text-muted mt-1">Positive Crossover</div>
        </Card>
      </div>
    </div>
  );
}
