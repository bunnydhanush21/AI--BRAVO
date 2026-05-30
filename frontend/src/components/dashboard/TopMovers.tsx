import React from 'react';
import { Card } from '@/components/ui/Card';
import { cn } from '@/components/ui/Card';

const mockMovers = [
  { asset: 'BTC/USD', price: '67,500', change: 2.45 },
  { asset: 'SOL/USD', price: '172.50', change: 5.12 },
  { asset: 'XAU/USD', price: '2,342.50', change: -0.85 },
  { asset: 'EUR/USD', price: '1.0823', change: 0.12 },
];

export function TopMovers() {
  return (
    <Card className="flex flex-col h-full">
      <div className="font-semibold text-warning mb-4 flex items-center gap-2">
        🔥 Top Movers (24h)
      </div>
      <div className="flex flex-col gap-1">
        {mockMovers.map((m, i) => (
          <div
            key={m.asset}
            className={cn(
              "flex justify-between items-center py-2.5",
              i < mockMovers.length - 1 && "border-b border-card-border"
            )}
          >
            <div>
              <span className="font-semibold text-sm">{m.asset}</span>
              <span className="text-xs text-muted ml-2 font-mono">{m.price}</span>
            </div>
            <span
              className={cn(
                "text-xs font-semibold px-2 py-0.5 rounded-md",
                m.change >= 0 ? "bg-success/20 text-success" : "bg-danger/20 text-danger"
              )}
            >
              {m.change >= 0 ? '+' : ''}{m.change}%
            </span>
          </div>
        ))}
      </div>
    </Card>
  );
}
