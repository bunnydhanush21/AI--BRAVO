'use client';

import React, { useState, useEffect } from 'react';
import { Card, cn } from '@/components/ui/Card';
import { useBackend } from '@/lib/BackendContext';

const BRAIN_INFO: Record<string, { label: string; emoji: string; desc: string }> = {
  news:           { label: 'News Brain',           emoji: '📰', desc: 'RSS/API news context for ATLAS decisions' },
  qis:            { label: 'Quant Intelligence',   emoji: '📊', desc: 'Statistical regime analysis & pattern detection' },
  evolution:      { label: 'Strategy Evolution',   emoji: '🧬', desc: 'Genetic strategy mutation & selection (30min cycle)' },
  ea_logic:       { label: 'EA Intelligence',      emoji: '🤖', desc: 'Expert Advisor consensus signals per asset' },
  sentiment:      { label: 'Sentiment Brain',      emoji: '🧠', desc: 'Market sentiment & fear/greed analysis' },
  macro:          { label: 'Macro Brain',           emoji: '🌍', desc: 'Macro-economic calendar & central bank context' },
  microstructure: { label: 'Microstructure',        emoji: '🔬', desc: 'Order flow & market microstructure (5s tick)' },
  telegram:       { label: 'Telegram Copier',       emoji: '📱', desc: 'Signal copy from Telegram channels' },
};

const PARAM_INFO: Record<string, { label: string; min: number; max: number; step: number }> = {
  confidence_threshold: { label: 'Confidence Threshold',   min: 30,   max: 90,   step: 5 },
  sl_pct_default:       { label: 'Default SL %',           min: 0.005, max: 0.05, step: 0.005 },
  tp_pct_default:       { label: 'Default TP %',           min: 0.01,  max: 0.10, step: 0.005 },
  max_allocation_pct:   { label: 'Max Allocation %',       min: 0.03,  max: 0.20, step: 0.01 },
  risk_per_trade_pct:   { label: 'Risk Per Trade %',       min: 0.25,  max: 3.0,  step: 0.25 },
  min_rr_ratio:         { label: 'Min R:R Ratio',          min: 1.0,   max: 4.0,  step: 0.25 },
  max_daily_trades:     { label: 'Max Daily Trades',       min: 3,     max: 50,   step: 1 },
  streak_pause_threshold: { label: 'Streak Pause Threshold', min: 2, max: 10, step: 1 },
};

export function AITrainingModule() {
  const { state, isConnected } = useBackend();
  const [mounted, setMounted] = useState(false);
  const [activeTab, setActiveTab] = useState<'brains' | 'params' | 'latency' | 'terminal'>('brains');
  const [brains, setBrains] = useState<Record<string, boolean>>({});
  const [params, setParams] = useState<Record<string, number>>({});
  const [isImproving, setIsImproving] = useState(false);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const [improvementReport, setImprovementReport] = useState<any>(null);

  const fetchBrains = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/brains');
      const data = await res.json();
      if (data.brains) setBrains(data.brains);
    } catch { /* backend offline, use defaults */ }
  };

  const fetchParams = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/params');
      const data = await res.json();
      if (data.params) setParams(data.params);
    } catch { /* backend offline */ }
  };

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMounted(true);
    fetchBrains();
    fetchParams();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const toggleBrain = async (brain: string) => {
    const newState = !brains[brain];
    setBrains(prev => ({ ...prev, [brain]: newState }));
    try {
      await fetch('http://localhost:8000/api/brains', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ brain, state: newState })
      });
    } catch { /* ignore */ }
  };

  const updateParam = async (key: string, value: number) => {
    setParams(prev => ({ ...prev, [key]: value }));
    try {
      await fetch('http://localhost:8000/api/params', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ key, value })
      });
    } catch { /* ignore */ }
  };

  const triggerImprovement = async () => {
    setIsImproving(true);
    setImprovementReport(null);
    try {
      const res = await fetch('http://localhost:8000/api/improve', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
      const data = await res.json();
      if (data.report) {
        setImprovementReport(data.report);
        if (data.report.current_params) setParams(data.report.current_params);
      }
    } catch { /* ignore */ }
    setIsImproving(false);
  };

  if (!mounted) return null;

  const latency = state.latency || {};
  const activity = state.activity || [];
  const ai = state.ai_intelligence || {};

  const tabs = [
    { id: 'brains' as const, label: '🧠 Brain Control', desc: 'Toggle AI subsystems' },
    { id: 'params' as const, label: '📐 Parameters', desc: 'Tune strategy params' },
    { id: 'latency' as const, label: '⚡ Latency', desc: 'Pipeline benchmarks' },
    { id: 'terminal' as const, label: '📟 Terminal', desc: 'Live activity log' },
  ];

  return (
    <div className="space-y-4 animate-in fade-in duration-300">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-xl font-bold tracking-tight">🎛️ AI Training &amp; Control Center</h2>
          <p className="text-xs text-muted mt-1">Real-time control of the ATLAS autonomous agent for fastest output with zero latency</p>
        </div>
        <button
          onClick={triggerImprovement}
          disabled={!isConnected || isImproving}
          className={cn(
            "px-5 py-2 rounded-lg text-xs font-bold transition-all",
            "bg-gradient-to-r from-purple-600 to-blue-600 text-white hover:opacity-90",
            (!isConnected || isImproving) && "opacity-50 cursor-not-allowed"
          )}
        >
          {isImproving ? '🔬 Running Evaluation...' : '🔬 Trigger Self-Improvement'}
        </button>
      </div>

      {/* Improvement Report Banner */}
      {improvementReport && (
        <div className="bg-purple-500/10 border border-purple-500/30 rounded-xl p-4">
          <div className="flex justify-between items-center mb-2">
            <span className="font-bold text-purple-400 text-sm">📊 Improvement Report #{improvementReport.eval_number}</span>
            <button onClick={() => setImprovementReport(null)} className="text-muted hover:text-white text-xs">✕ Dismiss</button>
          </div>
          <div className="grid grid-cols-4 gap-3 text-xs">
            <div><span className="text-muted">Win Rate:</span> <span className="font-bold text-success">{improvementReport.current_metrics?.win_rate?.toFixed(1)}%</span></div>
            <div><span className="text-muted">Sharpe:</span> <span className="font-bold text-cyan-400">{improvementReport.current_metrics?.sharpe_ratio?.toFixed(2)}</span></div>
            <div><span className="text-muted">Adjustments:</span> <span className="font-bold text-amber-400">{improvementReport.adjustments_applied}</span></div>
            <div><span className="text-muted">Expectancy:</span> <span className="font-bold">{improvementReport.current_metrics?.expectancy?.toFixed(4)}</span></div>
          </div>
          {improvementReport.adjustments?.length > 0 && (
            <div className="mt-3 space-y-1">
              {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
              {improvementReport.adjustments.map((adj: any, i: number) => (
                <div key={i} className="text-[11px] text-muted bg-[#0d1520] rounded px-3 py-1.5">
                  <span className="text-amber-400 font-bold">{adj.parameter}</span>: {String(adj.old_value)} → <span className="text-success font-bold">{String(adj.new_value)}</span> — {adj.reason}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab Bar */}
      <div className="flex gap-2">
        {tabs.map(t => (
          <button
            key={t.id}
            onClick={() => setActiveTab(t.id)}
            className={cn(
              "px-4 py-2 rounded-lg text-xs font-semibold transition-all flex-1",
              activeTab === t.id
                ? "bg-primary text-white shadow-md shadow-primary/20"
                : "bg-[#1a2840] text-muted hover:text-white hover:bg-[#1e3050]"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* BRAINS TAB */}
      {activeTab === 'brains' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {Object.entries(BRAIN_INFO).map(([key, info]) => {
            const isActive = brains[key] ?? true;
            return (
              <div
                key={key}
                className={cn(
                  "border rounded-xl p-4 flex justify-between items-center transition-all cursor-pointer hover:border-primary/50",
                  isActive ? "bg-[#0f1929] border-success/30" : "bg-[#0d1520] border-card-border opacity-60"
                )}
                onClick={() => toggleBrain(key)}
              >
                <div className="flex items-center gap-3">
                  <span className="text-2xl">{info.emoji}</span>
                  <div>
                    <div className="font-semibold text-sm">{info.label}</div>
                    <div className="text-[10px] text-muted leading-relaxed">{info.desc}</div>
                  </div>
                </div>
                <div className={cn(
                  "w-12 h-6 rounded-full relative transition-colors",
                  isActive ? "bg-success" : "bg-[#1a2840]"
                )}>
                  <div className={cn(
                    "absolute top-0.5 w-5 h-5 rounded-full bg-white transition-all shadow-md",
                    isActive ? "left-[26px]" : "left-0.5"
                  )} />
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* PARAMS TAB */}
      {activeTab === 'params' && (
        <Card className="p-5">
          <div className="font-semibold text-sm mb-4 text-amber-400">📐 Live Strategy Parameters (Self-Improver)</div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {Object.entries(PARAM_INFO).map(([key, info]) => {
              const value = params[key] ?? 0;
              return (
                <div key={key} className="space-y-1.5">
                  <div className="flex justify-between items-center">
                    <span className="text-xs font-semibold">{info.label}</span>
                    <span className="font-mono text-sm font-bold text-primary">{typeof value === 'number' ? (value < 1 ? value.toFixed(3) : value) : value}</span>
                  </div>
                  <input
                    type="range"
                    min={info.min}
                    max={info.max}
                    step={info.step}
                    value={value}
                    onChange={(e) => updateParam(key, parseFloat(e.target.value))}
                    className="w-full h-1.5 bg-[#1a2840] rounded-full appearance-none cursor-pointer accent-primary"
                  />
                  <div className="flex justify-between text-[9px] text-muted">
                    <span>{info.min}</span>
                    <span>{info.max}</span>
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      )}

      {/* LATENCY TAB */}
      {activeTab === 'latency' && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {[
            { key: 'data_ingest', label: 'Data Ingest', emoji: '📡', color: 'text-cyan-400' },
            { key: 'signal_gen', label: 'Signal Generation (ATLAS)', emoji: '🧠', color: 'text-purple-400' },
            { key: 'execution', label: 'Order Execution', emoji: '⚡', color: 'text-amber-400' },
          ].map(stage => {
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            const data = (latency as any)?.[stage.key] || {};
            return (
              <Card key={stage.key} className="text-center">
                <div className="text-3xl mb-2">{stage.emoji}</div>
                <div className={cn("text-xs font-bold mb-3", stage.color)}>{stage.label}</div>
                <div className="space-y-3">
                  <div>
                    <div className="text-[10px] text-muted">Average</div>
                    <div className="text-2xl font-bold font-mono">{(data.avg_us || 0).toLocaleString()} <span className="text-xs text-muted">µs</span></div>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div className="bg-[#0d1520] rounded-lg p-2">
                      <div className="text-[9px] text-muted">Min</div>
                      <div className="font-mono font-bold text-success">{(data.min_us || 0).toLocaleString()}</div>
                    </div>
                    <div className="bg-[#0d1520] rounded-lg p-2">
                      <div className="text-[9px] text-muted">Max</div>
                      <div className="font-mono font-bold text-danger">{(data.max_us || 0).toLocaleString()}</div>
                    </div>
                  </div>
                  <div className="text-[10px] text-muted">{data.samples || 0} samples</div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* TERMINAL TAB */}
      {activeTab === 'terminal' && (
        <Card className="p-0 overflow-hidden">
          <div className="bg-[#0d1520] px-4 py-2 flex items-center gap-2 border-b border-card-border">
            <div className="flex gap-1.5">
              <span className="w-3 h-3 rounded-full bg-danger"></span>
              <span className="w-3 h-3 rounded-full bg-amber-500"></span>
              <span className="w-3 h-3 rounded-full bg-success"></span>
            </div>
            <span className="text-[10px] text-muted font-mono ml-2">ai-bravo-engine — live activity</span>
            <div className="ml-auto flex items-center gap-2">
              <span className={cn("w-1.5 h-1.5 rounded-full", isConnected ? "bg-success animate-pulse" : "bg-danger")}></span>
              <span className="text-[9px] text-muted">{isConnected ? 'streaming' : 'disconnected'}</span>
            </div>
          </div>
          <div className="p-4 h-[400px] overflow-y-auto font-mono text-xs space-y-1.5 bg-[#070d1a]">
            {activity.length === 0 ? (
              <div className="text-muted text-center py-20">Waiting for engine activity...</div>
            ) : (
              activity.map((line: string, i: number) => (
                <div key={i} className="text-muted hover:text-foreground transition-colors leading-relaxed">
                  <span className="text-[#2563eb] mr-2">[{String(i).padStart(3, '0')}]</span>
                  {line}
                </div>
              ))
            )}
          </div>
        </Card>
      )}

      {/* AI Metrics Footer */}
      {ai.metrics && (
        <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
          {[
            { l: 'Win Rate', v: `${ai.metrics.win_rate?.toFixed(1)}%`, c: (ai.metrics.win_rate || 0) >= 50 ? 'text-success' : 'text-danger' },
            { l: 'Sharpe', v: ai.metrics.sharpe_ratio?.toFixed(2), c: (ai.metrics.sharpe_ratio || 0) > 1 ? 'text-success' : 'text-amber-400' },
            { l: 'Expectancy', v: ai.metrics.expectancy?.toFixed(4), c: (ai.metrics.expectancy || 0) > 0 ? 'text-success' : 'text-danger' },
            { l: 'Total Trades', v: ai.metrics.total_trades, c: 'text-cyan-400' },
            { l: 'Profit Factor', v: ai.metrics.profit_factor?.toFixed(2), c: (ai.metrics.profit_factor || 0) >= 1.5 ? 'text-success' : 'text-amber-400' },
            { l: 'Max DD', v: `${ai.metrics.max_drawdown_pct?.toFixed(1)}%`, c: 'text-danger' },
          ].map((m, i) => (
            <div key={i} className="bg-[#1a2840] border border-card-border rounded-lg p-2.5 text-center">
              <div className="text-[9px] text-muted font-bold tracking-wider">{m.l}</div>
              <div className={cn("text-sm font-bold font-mono mt-0.5", m.c)}>{m.v || '—'}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
