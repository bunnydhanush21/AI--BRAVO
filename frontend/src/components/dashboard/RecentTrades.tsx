import React from 'react';
import { Card } from '@/components/ui/Card';
import { cn } from '@/components/ui/Card';

const mockTrades = [
  { asset: 'EUR/USD', dir: 'BUY', pnl: 45.20 },
  { asset: 'XAU/USD', dir: 'SELL', pnl: -12.50 },
  { asset: 'BTC/USD', dir: 'BUY', pnl: 120.00 },
  { asset: 'GBP/JPY', dir: 'SELL', pnl: 8.40 },
];

export function RecentTrades() {
  return (
    <Card className="flex flex-col h-full">
      <div className="font-semibold text-[#06b6d4] mb-4 flex items-center gap-2">
        📋 Recent Trades
      </div>
      <div className="flex flex-col gap-1">
        {mockTrades.map((t, i) => (
          <div
            key={i}
            className={cn(
              "flex justify-between items-center py-2.5",
              i < mockTrades.length - 1 && "border-b border-card-border"
            )}
          >
            <div>
              <span className="font-semibold text-sm">{t.asset}</span>
              <span
                className={cn(
                  "text-[10px] font-bold px-1.5 py-0.5 rounded ml-2",
                  t.dir === 'BUY' ? "bg-success/20 text-success" : "bg-danger/20 text-danger"
                )}
              >
                {t.dir}
              </span>
            </div>
            <span
              className={cn(
                "text-sm font-bold",
                t.pnl >= 0 ? "text-success" : "text-danger"
              )}
            >
              {t.pnl >= 0 ? '+' : ''}${t.pnl.toFixed(2)}
            </span>
          </div>
        ))}
      </div>
    </Card>
  );
}
