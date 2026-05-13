import { useTradingStore } from '../store/tradingStore';
import { LineChart, Line, YAxis, Tooltip, ResponsiveContainer, ScatterChart, Scatter, XAxis, ZAxis } from 'recharts';
import { Activity, Clock, Target } from 'lucide-react';
import { useState, useEffect } from 'react';

export function PerformancePanel() {
  const { pnl, winrate, execution } = useTradingStore();
  
  return (
    <div className="glass rounded-xl p-4 h-full flex flex-col justify-center">
      <div className="text-[10px] font-bold text-[var(--text-muted)] flex items-center gap-1.5 mb-3 uppercase tracking-widest">
        <Target className="w-3 h-3" /> Performance
      </div>
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-[10px] text-[var(--text-muted)]">Session PnL</span>
          <span className={`text-base font-mono font-bold ${pnl >= 0 ? 'text-[var(--accent-green)]' : 'text-[var(--accent-red)]'}`}>
            {pnl >= 0 ? '+' : ''}${pnl.toFixed(2)}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-[10px] text-[var(--text-muted)]">Win Rate</span>
          <span className="text-base font-mono font-bold text-[var(--accent-blue)]">
            {winrate.toFixed(1)}%
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-[10px] text-[var(--text-muted)]">Positions</span>
          <span className="text-base font-mono font-bold text-[var(--text-primary)]">
            {execution.activePositions || 0}
          </span>
        </div>
      </div>
    </div>
  );
}

export function LatencyChart() {
  const { latencyHistory } = useTradingStore();
  const data = latencyHistory.map((val, i) => ({ time: i, latency: val }));
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  
  return (
    <div className="glass rounded-xl p-4 h-full flex flex-col">
      <div className="text-[10px] font-bold text-[var(--text-muted)] flex items-center gap-1.5 mb-2 uppercase tracking-widest">
        <Clock className="w-3 h-3" /> Latency
      </div>
      <div className="flex-1 min-h-[80px]">
        {mounted && (
          <ResponsiveContainer width="100%" height="100%" minWidth={80} minHeight={80}>
            <LineChart data={data}>
              <YAxis domain={[0, 'auto']} hide />
              <Tooltip 
                contentStyle={{ 
                  backgroundColor: 'var(--bg-card-solid)', 
                  border: '1px solid rgba(255,255,255,0.06)', 
                  borderRadius: '8px', 
                  color: 'var(--text-primary)',
                  fontSize: '11px',
                  fontFamily: 'JetBrains Mono',
                }}
                itemStyle={{ color: 'var(--accent-blue)' }}
                labelStyle={{ display: 'none' }}
              />
              <Line 
                type="monotone" 
                dataKey="latency" 
                stroke="var(--accent-blue)" 
                strokeWidth={1.5}
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}

export function Heatmap() {
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  const [data] = useState(() =>
    Array.from({ length: 40 }).map(() => ({
      x: Math.random() * 100,
      y: Math.random() * 10,
      z: Math.random() > 0.5 ? 1 : -1
    }))
  );

  return (
    <div className="glass rounded-xl p-4 h-full flex flex-col">
      <div className="text-[10px] font-bold text-[var(--text-muted)] flex items-center gap-1.5 mb-2 uppercase tracking-widest">
        <Activity className="w-3 h-3" /> Edge Map
      </div>
      <div className="flex-1 min-h-[80px]">
        {mounted && (
          <ResponsiveContainer width="100%" height="100%" minWidth={80} minHeight={80}>
            <ScatterChart>
              <XAxis type="number" dataKey="x" domain={[0, 100]} hide />
              <YAxis type="number" dataKey="y" domain={[0, 10]} hide />
              <ZAxis type="number" dataKey="z" range={[40, 40]} />
              <Tooltip 
                cursor={{ strokeDasharray: '3 3', stroke: 'rgba(255,255,255,0.1)' }}
                contentStyle={{
                  backgroundColor: 'var(--bg-card-solid)',
                  border: '1px solid rgba(255,255,255,0.06)',
                  borderRadius: '8px',
                  fontSize: '11px',
                }}
              />
              <Scatter data={data} fill="var(--accent-blue)" />
            </ScatterChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}
