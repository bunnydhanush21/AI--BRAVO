import React from 'react';
import { MetricCard } from '@/components/ui/Card';
import { useBackend } from '@/lib/BackendContext';

export function MetricsGrid() {
  const { state } = useBackend();
  const latency = state.latency || {};
  const p95 = latency.p95_ms !== undefined ? `${latency.p95_ms.toFixed(1)}ms` : 'N/A';

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
      <MetricCard
        title="Total P&L"
        value={`$${(state.user_state?.equity || 100000).toLocaleString()}`}
        subtitle="Current Equity"
        indicatorColor="var(--color-success)"
      />
      <MetricCard
        title="Total Trades"
        value={`${state.user_state?.positions?.length || 0}`}
        subtitle="Active positions"
        indicatorColor="var(--color-primary)"
      />
      <MetricCard
        title="Engine Latency"
        value={p95}
        subtitle="Rust Pipeline (p95)"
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
