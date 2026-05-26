import React, { useState, useEffect } from 'react';
import { Card, cn } from '@/components/ui/Card';

const ALL_ASSETS = ['EUR/USD', 'GBP/USD', 'USD/JPY', 'XAU/USD', 'BTC/USD', 'ETH/USD', 'SOL/USD', 'WTI/USD'];

type TradeEntry = {
  id: number;
  date: string;
  asset: string;
  dir: string;
  entry: number;
  exit: number;
  lots: number;
  pips: number;
  pnl: number;
  em: string;
  notes: string;
};

export function JournalModule() {
  const [mounted, setMounted] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [journal, setJournal] = useState<TradeEntry[]>([]);
  
  // Form state
  const [asset, setAsset] = useState('EUR/USD');
  const [dir, setDir] = useState('BUY');
  const [entry, setEntry] = useState('');
  const [exit, setExit] = useState('');
  const [lots, setLots] = useState('0.01');
  const [sl, setSl] = useState('');
  const [tp, setTp] = useState('');
  const [date, setDate] = useState('');
  const [em, setEm] = useState('Calm');
  const [notes, setNotes] = useState('');

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMounted(true);
    setDate(new Date().toISOString().split('T')[0]);
    const saved = localStorage.getItem('ptJ');
    if (saved) {
      try {
        setJournal(JSON.parse(saved));
      } catch (_err) {}
    }
  }, []);

  if (!mounted) return null;

  const pnl = journal.reduce((s, t) => s + (t.pnl || 0), 0);
  const wins = journal.filter(t => t.pnl > 0);
  const losses = journal.filter(t => t.pnl <= 0);
  const wr = journal.length ? ((wins.length / journal.length) * 100).toFixed(1) : '0.0';
  
  const gp = wins.reduce((s, t) => s + t.pnl, 0);
  const gl = Math.abs(losses.reduce((s, t) => s + t.pnl, 0));
  const pf = gl > 0 ? (gp / gl).toFixed(2) : 'N/A';

  const handleSave = () => {
    if (!entry || !exit) return;
    const e = parseFloat(entry);
    const x = parseFloat(exit);
    const lot = parseFloat(lots);
    const isJ = asset.includes('JPY');
    const pipsVal = (dir === 'BUY' ? x - e : e - x) * (isJ ? 100 : 10000);
    const pnlVal = +(pipsVal * lot * 10 * (isJ ? 0.01 : 1)).toFixed(2);
    
    const newEntry: TradeEntry = {
      id: Date.now(),
      date,
      asset,
      dir,
      entry: e,
      exit: x,
      lots: lot,
      pips: +pipsVal.toFixed(1),
      pnl: pnlVal,
      em,
      notes
    };
    
    const updated = [...journal, newEntry];
    setJournal(updated);
    localStorage.setItem('ptJ', JSON.stringify(updated));
    
    // Reset
    setShowForm(false);
    setEntry('');
    setExit('');
    setSl('');
    setTp('');
    setNotes('');
  };

  const handleDelete = (id: number) => {
    const updated = journal.filter(t => t.id !== id);
    setJournal(updated);
    localStorage.setItem('ptJ', JSON.stringify(updated));
  };

  return (
    <div className="flex flex-col gap-4 animate-in fade-in duration-300">
      <div className="flex justify-between items-center mb-2">
        <h1 className="text-2xl font-bold tracking-tight">📒 Trade Journal</h1>
        <button 
          onClick={() => setShowForm(!showForm)}
          className={cn("px-4 py-2 rounded text-sm font-semibold transition-colors text-white", showForm ? "bg-danger hover:bg-red-600" : "bg-primary hover:bg-blue-600")}
        >
          {showForm ? '✕ Cancel' : '+ Log Trade'}
        </button>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <Card>
          <div className="text-xs text-muted mb-1">Total P&L</div>
          <div className={cn("text-2xl font-bold", pnl >= 0 ? "text-success" : "text-danger")}>
            {pnl >= 0 ? '+' : ''}${pnl.toFixed(2)}
          </div>
        </Card>
        <Card>
          <div className="text-xs text-muted mb-1">Win Rate</div>
          <div className={cn("text-2xl font-bold", parseFloat(wr) >= 50 ? "text-success" : "text-danger")}>
            {wr}%
          </div>
        </Card>
        <Card>
          <div className="text-xs text-muted mb-1">Profit Factor</div>
          <div className={cn("text-2xl font-bold", pf === 'N/A' ? "text-muted" : parseFloat(pf) >= 1.5 ? "text-success" : parseFloat(pf) >= 1 ? "text-warning" : "text-danger")}>
            {pf}
          </div>
        </Card>
        <Card>
          <div className="text-xs text-muted mb-1">Trades Logged</div>
          <div className="text-2xl font-bold text-cyan-500">
            {journal.length}
          </div>
        </Card>
      </div>

      {showForm && (
        <Card className="border-primary bg-primary/5">
          <div className="font-semibold mb-4 text-primary">New Trade Entry</div>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-4">
            <div>
              <label className="text-xs text-muted mb-1 block">Asset</label>
              <select className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={asset} onChange={e => setAsset(e.target.value)}>
                {ALL_ASSETS.map(a => <option key={a}>{a}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Direction</label>
              <select className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={dir} onChange={e => setDir(e.target.value)}>
                <option>BUY</option>
                <option>SELL</option>
              </select>
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Entry Price</label>
              <input type="number" step="0.00001" className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={entry} onChange={e => setEntry(e.target.value)} />
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Exit Price</label>
              <input type="number" step="0.00001" className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={exit} onChange={e => setExit(e.target.value)} />
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Lot Size</label>
              <input type="number" step="0.01" className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={lots} onChange={e => setLots(e.target.value)} />
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Stop Loss</label>
              <input type="number" step="0.00001" placeholder="Optional" className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={sl} onChange={e => setSl(e.target.value)} />
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Take Profit</label>
              <input type="number" step="0.00001" placeholder="Optional" className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={tp} onChange={e => setTp(e.target.value)} />
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Date</label>
              <input type="date" className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={date} onChange={e => setDate(e.target.value)} />
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Emotion</label>
              <select className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={em} onChange={e => setEm(e.target.value)}>
                {['Calm', 'Confident', 'Neutral', 'Anxious', 'FOMO', 'Greedy', 'Fearful'].map(e => <option key={e}>{e}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Notes</label>
              <input type="text" placeholder="Notes..." className="w-full bg-[#1a2840] border border-card-border rounded p-2 text-sm" value={notes} onChange={e => setNotes(e.target.value)} />
            </div>
          </div>
          <button onClick={handleSave} className="bg-success hover:bg-green-600 text-white font-semibold py-2 px-4 rounded text-sm transition-colors">
            ✓ Save Trade
          </button>
        </Card>
      )}

      <Card className="overflow-x-auto p-0 border-0 shadow-none bg-transparent">
        <div className="rounded-xl border border-card-border overflow-hidden bg-card">
          <table className="w-full text-left border-collapse whitespace-nowrap">
            <thead className="bg-[#0d1520] border-b border-card-border text-muted text-xs uppercase font-semibold">
              <tr>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Asset</th>
                <th className="px-4 py-3">Dir</th>
                <th className="px-4 py-3">Entry</th>
                <th className="px-4 py-3">Exit</th>
                <th className="px-4 py-3">Lots</th>
                <th className="px-4 py-3">Pips</th>
                <th className="px-4 py-3">P&L</th>
                <th className="px-4 py-3">Emotion</th>
                <th className="px-4 py-3">Notes</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody className="text-sm">
              {journal.length === 0 ? (
                <tr>
                  <td colSpan={11} className="px-4 py-8 text-center text-muted">No trades logged yet. Click &quot;+ Log Trade&quot; to begin your journal.</td>
                </tr>
              ) : (
                [...journal].reverse().map(t => (
                  <tr key={t.id} className="hover:bg-[#1a2840] transition-colors border-b border-card-border/50">
                    <td className="px-4 py-3 text-muted">{t.date}</td>
                    <td className="px-4 py-3 font-bold">{t.asset}</td>
                    <td className="px-4 py-3"><span className={cn("text-[10px] font-bold px-2 py-0.5 rounded", t.dir === 'BUY' ? "text-success bg-success/20" : "text-danger bg-danger/20")}>{t.dir}</span></td>
                    <td className="px-4 py-3 font-mono">{t.entry}</td>
                    <td className="px-4 py-3 font-mono">{t.exit}</td>
                    <td className="px-4 py-3">{t.lots}</td>
                    <td className={cn("px-4 py-3 font-semibold", t.pips >= 0 ? "text-success" : "text-danger")}>{t.pips >= 0 ? '+' : ''}{t.pips}</td>
                    <td className={cn("px-4 py-3 font-bold", t.pnl >= 0 ? "text-success" : "text-danger")}>{t.pnl >= 0 ? '+' : ''}${t.pnl}</td>
                    <td className="px-4 py-3"><span className="text-[10px] font-bold px-2 py-0.5 rounded text-warning bg-warning/20">{t.em}</span></td>
                    <td className="px-4 py-3 text-muted max-w-[120px] truncate">{t.notes}</td>
                    <td className="px-4 py-3 text-right">
                      <button onClick={() => handleDelete(t.id)} className="text-danger hover:text-red-400 font-bold text-lg leading-none">×</button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
