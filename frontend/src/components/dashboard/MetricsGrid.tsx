import React from 'react';
import { MetricCard } from '@/components/ui/Card';

export function MetricsGrid() {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
      <MetricCard
        title="Total P&L"
        value="+$4,520.50"
        subtitle="All time"
        indicatorColor="var(--color-success)"
      />
      <MetricCard
        title="Total Trades"
        value="142"
        subtitle="Journal entries"
        indicatorColor="var(--color-primary)"
      />
      <MetricCard
        title="Win Rate"
        value="64.2%"
        subtitle="91W / 51L"
        indicatorColor="var(--color-success)"
      />
      <MetricCard
        title="Active Markets"
        value="12"
        subtitle="Live prices"
        indicatorColor="#a855f7" // purple
      />
    </div>
  );
}
