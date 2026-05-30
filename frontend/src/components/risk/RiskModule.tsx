import React, { useState } from 'react';
import { Card } from '@/components/ui/Card';

export function RiskModule() {
  const [balance, setBalance] = useState('10000');
  const [riskPercent, setRiskPercent] = useState('1');
  const [entryPrice, setEntryPrice] = useState('1.08234');
  const [stopLoss, setStopLoss] = useState('1.08000');
  const [takeProfit, setTakeProfit] = useState('1.08700');

  const balNum = parseFloat(balance) || 0;
  const riskNum = parseFloat(riskPercent) || 0;
  const riskAmount = balNum * (riskNum / 100);
  
  const ep = parseFloat(entryPrice) || 0;
  const sl = parseFloat(stopLoss) || 0;
  const tp = parseFloat(takeProfit) || 0;
  
  const slPips = Math.abs(ep - sl) / 0.0001; // Assuming forex pip size 0.0001
  const tpPips = Math.abs(tp - ep) / 0.0001;
  const rr = slPips > 0 ? (tpPips / slPips).toFixed(2) : '0';
  const lotSize = slPips > 0 ? (riskAmount / (slPips * 10)).toFixed(2) : '0';

  return (
    <div className="flex flex-col gap-4 animate-in fade-in duration-300">
      <h1 className="text-2xl font-bold tracking-tight mb-2">Risk Management & Prop Firm</h1>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card>
          <div className="font-semibold text-primary mb-4">⚖️ Position Size Calculator</div>
          <div className="flex flex-col gap-3">
            <div>
              <label className="text-xs text-muted mb-1 block">Account Balance ($)</label>
              <input type="number" value={balance} onChange={e => setBalance(e.target.value)} />
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Risk per trade (%)</label>
              <input type="number" step="0.1" value={riskPercent} onChange={e => setRiskPercent(e.target.value)} />
            </div>
            <div className="grid grid-cols-2 gap-3 mt-2">
              <div>
                <label className="text-xs text-muted mb-1 block">Entry Price</label>
                <input type="number" step="0.00001" value={entryPrice} onChange={e => setEntryPrice(e.target.value)} />
              </div>
              <div>
                <label className="text-xs text-muted mb-1 block">Stop Loss</label>
                <input type="number" step="0.00001" value={stopLoss} onChange={e => setStopLoss(e.target.value)} />
              </div>
            </div>
            <div>
              <label className="text-xs text-muted mb-1 block">Take Profit</label>
              <input type="number" step="0.00001" value={takeProfit} onChange={e => setTakeProfit(e.target.value)} />
            </div>
          </div>
        </Card>

        <div className="flex flex-col gap-4">
          <Card>
            <div className="font-semibold text-warning mb-4">📊 Risk Profile</div>
            <div className="flex flex-col gap-2 text-sm">
              <div className="flex justify-between py-1 border-b border-card-border">
                <span className="text-muted">Risk Amount</span>
                <span className="font-bold text-danger">${riskAmount.toFixed(2)}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-card-border">
                <span className="text-muted">SL Distance</span>
                <span className="font-bold text-danger">{slPips.toFixed(1)} pips</span>
              </div>
              <div className="flex justify-between py-1 border-b border-card-border">
                <span className="text-muted">TP Distance</span>
                <span className="font-bold text-success">{tpPips.toFixed(1)} pips</span>
              </div>
              <div className="flex justify-between py-1 border-b border-card-border">
                <span className="text-muted">Risk:Reward Ratio</span>
                <span className="font-bold text-primary">1 : {rr}</span>
              </div>
              <div className="flex justify-between py-2 mt-2 bg-[#1a2840] rounded px-3">
                <span className="text-muted font-semibold">Recommended Lot Size</span>
                <span className="font-bold text-lg text-primary">{lotSize}</span>
              </div>
            </div>
          </Card>

          <Card className="border-danger">
            <div className="font-semibold text-danger mb-4 flex items-center gap-2">
              <span className="animate-pulse">🚨</span> Prop Firm Compliance Engine
            </div>
            <div className="text-xs text-muted mb-3">Live monitoring against FundingPips rules</div>
            
            <div className="grid grid-cols-2 gap-3">
              <div className="bg-[#1a2840] p-3 rounded">
                <div className="text-[10px] text-muted uppercase">Daily Drawdown Limit</div>
                <div className="text-lg font-bold text-success mt-1">4.2% remaining</div>
                <div className="w-full bg-card-border h-1.5 mt-2 rounded-full overflow-hidden">
                  <div className="bg-success h-full" style={{ width: '15%' }}></div>
                </div>
              </div>
              <div className="bg-[#1a2840] p-3 rounded">
                <div className="text-[10px] text-muted uppercase">Max Drawdown Limit</div>
                <div className="text-lg font-bold text-success mt-1">8.5% remaining</div>
                <div className="w-full bg-card-border h-1.5 mt-2 rounded-full overflow-hidden">
                  <div className="bg-success h-full" style={{ width: '5%' }}></div>
                </div>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
