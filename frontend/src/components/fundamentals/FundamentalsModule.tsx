import React from 'react';
import { Card, cn } from '@/components/ui/Card';

const CENTRAL_BANKS = [
  { b: 'Federal Reserve', c: 'USD', r: '5.50%', s: 'Hawkish', sc: 'text-success bg-success/20', n: 'Jun 18' },
  { b: 'ECB', c: 'EUR', r: '3.75%', s: 'Cutting', sc: 'text-danger bg-danger/20', n: 'Jun 5' },
  { b: 'Bank of England', c: 'GBP', r: '5.25%', s: 'Hold', sc: 'text-warning bg-warning/20', n: 'Jun 19' },
  { b: 'Bank of Japan', c: 'JPY', r: '0.10%', s: 'Hawkish shift', sc: 'text-success bg-success/20', n: 'Jun 13' },
  { b: 'RBA', c: 'AUD', r: '4.35%', s: 'Hold', sc: 'text-warning bg-warning/20', n: 'Jun 3' },
  { b: 'Bank of Canada', c: 'CAD', r: '4.75%', s: 'Cutting', sc: 'text-danger bg-danger/20', n: 'Jun 4' }
];

const ECON = [
  { t: '10:30', c: 'USD', e: 'Core CPI (MoM)', f: '0.3%', p: '0.4%', i: 'High' },
  { t: '11:15', c: 'EUR', e: 'ECB Press Conference', f: '—', p: '—', i: 'High' },
  { t: '14:30', c: 'USD', e: 'Initial Jobless Claims', f: '215K', p: '212K', i: 'Medium' },
  { t: '16:00', c: 'USD', e: 'ISM Non-Manufacturing PMI', f: '52.0', p: '51.4', i: 'High' },
];

const MACRO = [
  { t: 'USA 🇺🇸', gdp: '2.8%', cpi: '3.2%', un: '3.9%', debt: '$34.7T', c: 'border-success' },
  { t: 'Eurozone 🇪🇺', gdp: '0.4%', cpi: '2.4%', un: '6.5%', debt: '€12.4T', c: 'border-warning' },
  { t: 'UK 🇬🇧', gdp: '0.2%', cpi: '3.2%', un: '4.2%', debt: '£2.7T', c: 'border-orange-500' }
];

export function FundamentalsModule() {
  return (
    <div className="flex flex-col gap-4 animate-in fade-in duration-300">
      <h1 className="text-2xl font-bold tracking-tight mb-2">📈 Fundamentals & Economic Calendar</h1>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card>
          <div className="font-semibold text-cyan-500 mb-4">🏦 Central Bank Rates</div>
          <table className="w-full text-left whitespace-nowrap">
            <thead className="text-xs text-muted border-b border-card-border">
              <tr>
                <th className="pb-2 font-semibold">Central Bank</th>
                <th className="pb-2 font-semibold">CCY</th>
                <th className="pb-2 font-semibold">Rate</th>
                <th className="pb-2 font-semibold">Stance</th>
                <th className="pb-2 font-semibold">Next Mtg</th>
              </tr>
            </thead>
            <tbody className="text-sm">
              {CENTRAL_BANKS.map((r, i) => (
                <tr key={i} className="border-b border-card-border/50 hover:bg-[#1a2840]">
                  <td className="py-3">{r.b}</td>
                  <td className="py-3 font-bold text-primary">{r.c}</td>
                  <td className="py-3 font-mono font-semibold">{r.r}</td>
                  <td className="py-3"><span className={cn("text-[10px] font-bold px-2 py-0.5 rounded", r.sc)}>{r.s}</span></td>
                  <td className="py-3 text-muted">{r.n}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>

        <Card>
          <div className="font-semibold text-warning mb-4">📅 Economic Calendar — Today</div>
          <div className="flex flex-col gap-1">
            {ECON.map((e, i) => (
              <div key={i} className="flex gap-3 py-2 border-b border-card-border items-center">
                <div className="w-10 text-xs text-muted">{e.t}</div>
                <div className="w-10">
                  <span className={cn(
                    "text-[10px] font-bold px-2 py-0.5 rounded",
                    e.i === 'High' ? "text-danger bg-danger/20" : e.i === 'Medium' ? "text-warning bg-warning/20" : "text-success bg-success/20"
                  )}>{e.c}</span>
                </div>
                <div className="flex-1 text-sm font-semibold">{e.e}</div>
                <div className="text-xs text-muted w-12">F:{e.f}</div>
                <div className="text-xs text-muted w-12">P:{e.p}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-2">
        {MACRO.map((m, i) => (
          <Card key={i} className={cn("border-t-4", m.c)}>
            <div className="font-bold mb-3">{m.t}</div>
            <div className="flex flex-col gap-2">
              <div className="flex justify-between pb-1 border-b border-card-border"><span className="text-xs text-muted">GDP Growth</span><span className="font-semibold text-sm">{m.gdp}</span></div>
              <div className="flex justify-between pb-1 border-b border-card-border"><span className="text-xs text-muted">CPI Inflation</span><span className="font-semibold text-sm">{m.cpi}</span></div>
              <div className="flex justify-between pb-1 border-b border-card-border"><span className="text-xs text-muted">Unemployment</span><span className="font-semibold text-sm">{m.un}</span></div>
              <div className="flex justify-between pb-1 border-b border-card-border"><span className="text-xs text-muted">National Debt</span><span className="font-semibold text-sm">{m.debt}</span></div>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
