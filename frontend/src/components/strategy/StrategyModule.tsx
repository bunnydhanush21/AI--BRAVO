import React, { useState, useEffect } from 'react';
import { Card } from '@/components/ui/Card';

const ICT_CONCEPTS = {
  liquidity: ['Previous Day High/Low Sweep', 'Previous Week High/Low Sweep', 'Session Liquidity (Asia/London) Sweep', 'Equal Highs/Lows Sweep'],
  poi: ['Fair Value Gap (FVG)', 'Order Block (OB)', 'Breaker Block', 'Mitigation Block', 'Volume Imbalance'],
  killzone: ['London Open (2AM - 5AM EST)', 'NY AM Session (8:30AM - 11AM EST)', 'NY PM Session (1:30PM - 4PM EST)', 'Asia Session'],
  confirmation: ['Market Structure Shift (MSS) / Change of Character (ChoCh)', 'Displacement', 'Candle Close Validation']
};

export function StrategyModule() {
  const [mounted, setMounted] = useState(false);
  const [name, setName] = useState('My ICT Setup');
  const [asset, setAsset] = useState('EUR/USD');
  const [liq, setLiq] = useState(ICT_CONCEPTS.liquidity[0]);
  const [poi, setPoi] = useState(ICT_CONCEPTS.poi[0]);
  const [kz, setKz] = useState(ICT_CONCEPTS.killzone[1]);
  const [conf, setConf] = useState(ICT_CONCEPTS.confirmation[0]);
  const [rr, setRr] = useState('2.0');
  const [risk, setRisk] = useState('1.0');

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMounted(true);
  }, []);

  if (!mounted) return null;

  const handleSave = () => {
    const strategy = {
      id: Date.now(),
      name, asset, liq, poi, kz, conf, rr, risk
    };
    
    // Save to local storage so the backtest module can read it
    const existingStratsStr = localStorage.getItem('ptStrats');
    const existingStrats = existingStratsStr ? JSON.parse(existingStratsStr) : [];
    existingStrats.push(strategy);
    localStorage.setItem('ptStrats', JSON.stringify(existingStrats));
    alert('ICT Strategy Saved! You can now test it in the Backtest tab.');
  };

  return (
    <div className="flex flex-col gap-4 animate-in fade-in duration-300">
      <h1 className="text-2xl font-bold tracking-tight mb-2">🎯 ICT Strategy Builder</h1>
      <p className="text-muted text-sm -mt-4 mb-4">Build algorithmic rules based on Inner Circle Trader (ICT) concepts.</p>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card className="flex flex-col gap-4">
          <div className="font-semibold text-primary mb-2">Strategy Configuration</div>
          
          <div className="flex flex-col gap-3">
            <div>
              <label className="text-xs text-muted mb-1 block">Strategy Name</label>
              <input type="text" className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={name} onChange={e => setName(e.target.value)} />
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Primary Asset</label>
              <select className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={asset} onChange={e => setAsset(e.target.value)}>
                {['EUR/USD', 'GBP/USD', 'XAU/USD', 'BTC/USD', 'NQ100', 'US30'].map(a => <option key={a}>{a}</option>)}
              </select>
            </div>

            <div className="pt-2 border-t border-card-border">
              <label className="text-xs text-muted mb-1 block font-bold text-cyan-500">1. Liquidity Draw (What do we sweep first?)</label>
              <select className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={liq} onChange={e => setLiq(e.target.value)}>
                {ICT_CONCEPTS.liquidity.map(o => <option key={o}>{o}</option>)}
              </select>
            </div>

            <div>
              <label className="text-xs text-muted mb-1 block font-bold text-purple-500">2. Point of Interest / PD Array (Where do we enter?)</label>
              <select className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={poi} onChange={e => setPoi(e.target.value)}>
                {ICT_CONCEPTS.poi.map(o => <option key={o}>{o}</option>)}
              </select>
            </div>

            <div>
              <label className="text-xs text-muted mb-1 block font-bold text-warning">3. Time / Killzone (When do we trade?)</label>
              <select className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={kz} onChange={e => setKz(e.target.value)}>
                {ICT_CONCEPTS.killzone.map(o => <option key={o}>{o}</option>)}
              </select>
            </div>

            <div>
              <label className="text-xs text-muted mb-1 block font-bold text-success">4. Confirmation (What validates the entry?)</label>
              <select className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={conf} onChange={e => setConf(e.target.value)}>
                {ICT_CONCEPTS.confirmation.map(o => <option key={o}>{o}</option>)}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3 pt-2 border-t border-card-border">
              <div>
                <label className="text-xs text-muted mb-1 block">Target R:R</label>
                <input type="number" step="0.1" className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={rr} onChange={e => setRr(e.target.value)} />
              </div>
              <div>
                <label className="text-xs text-muted mb-1 block">Risk %</label>
                <input type="number" step="0.1" className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={risk} onChange={e => setRisk(e.target.value)} />
              </div>
            </div>

            <button onClick={handleSave} className="mt-4 bg-primary hover:bg-blue-600 text-white font-semibold py-2 px-4 rounded text-sm transition-colors">
              💾 Save to Backtest Engine
            </button>
          </div>
        </Card>

        <div className="flex flex-col gap-4">
          <Card className="border-t-4 border-primary">
            <div className="font-semibold mb-4">📝 Generated Algorithmic Logic</div>
            <div className="bg-[#0d1520] rounded-lg p-4 font-mono text-sm leading-relaxed text-muted whitespace-pre">
              <span className="text-blue-400">if</span> (time <span className="text-pink-400">in</span> &quot;{kz}&quot;) {'{\n'}
              {'  '}<span className="text-blue-400">await</span> sweep({asset}, &quot;{liq}&quot;);{'\n'}
              {'  '}<span className="text-blue-400">if</span> (detect(&quot;{conf}&quot;)) {'{\n'}
              {'    '}<span className="text-blue-400">await</span> retracementTo(&quot;{poi}&quot;);{'\n'}
              {'    '}executeTrade({'{'} risk: {risk}%, targetRR: {rr} {'}'});{'\n'}
              {'  }'}{'\n'}
              {'}'}
            </div>
            <div className="mt-4 text-xs text-muted">
              This pseudocode represents the execution logic the ATLAS agent will use when running this strategy live or in backtest mode.
            </div>
          </Card>

          <Card>
            <div className="font-semibold mb-4 text-warning">Model Translation</div>
            <p className="text-sm text-muted mb-2">The system will translate this into the following rules:</p>
            <ul className="list-disc pl-5 text-sm space-y-1 text-muted">
              <li>Wait for <strong className="text-white">{kz}</strong> to begin.</li>
              <li>Identify and mark <strong className="text-white">{liq}</strong> levels.</li>
              <li>Once liquidity is taken, wait for <strong className="text-white">{conf}</strong> on lower timeframe.</li>
              <li>Set limit order at <strong className="text-white">{poi}</strong>.</li>
              <li>Target <strong className="text-white">{rr}R</strong> reward.</li>
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}
