import React from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/Card';
import { Target, TrendingUp, Zap, ShieldAlert } from 'lucide-react';
import { useBackend } from '@/lib/BackendContext';

export default function GrowthPanel() {
  const { state } = useBackend();
  const tqiScore = state.ai_intelligence?.tqi_score || 'A';

  const deltaState = state.delta_exchange || { balance: 0.0, positions: [] };

  const getTQIColor = (grade: string) => {
    switch(grade) {
      case 'S+': return 'text-purple-500 font-extrabold shadow-purple-500/50 drop-shadow-lg';
      case 'S': return 'text-amber-500 font-bold';
      case 'A': return 'text-emerald-400';
      case 'B': return 'text-blue-400';
      case 'C': return 'text-gray-500';
      default: return 'text-emerald-400';
    }
  };

  return (
    <Card className="col-span-1 border-purple-500/30 bg-black/40 backdrop-blur-md relative overflow-hidden">
      <div className="absolute inset-0 bg-gradient-to-br from-purple-500/10 to-transparent pointer-events-none" />
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium flex items-center space-x-2 text-purple-400">
          <Zap className="h-4 w-4" />
          <span>Aggressive Growth Mode</span>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="flex flex-col space-y-4">
          
          <div className="flex items-center justify-between p-3 rounded-md bg-white/5 border border-white/10">
            <div className="flex flex-col">
              <span className="text-xs text-gray-400 uppercase">Trade Quality Index (TQI)</span>
              <span className={`text-4xl ${getTQIColor(tqiScore)}`}>{tqiScore}</span>
            </div>
            <div className="flex flex-col text-right">
              <span className="text-xs text-gray-400 uppercase">Filter Status</span>
              {['B', 'C'].includes(tqiScore) ? (
                <span className="text-sm font-semibold text-red-400 flex items-center gap-1 justify-end"><ShieldAlert className="h-3 w-3"/> BLOCKED</span>
              ) : (
                <span className="text-sm font-semibold text-emerald-400 flex items-center gap-1 justify-end"><Target className="h-3 w-3"/> ACTIVE</span>
              )}
            </div>
          </div>

          <div className="space-y-2">
            <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Cross-Exchange Exposure</h4>
            <div className="grid grid-cols-2 gap-2">
              <div className="p-2 rounded bg-blue-900/20 border border-blue-500/20">
                <div className="text-xs text-blue-400 mb-1">cTrader (FX/Metals)</div>
                <div className="font-mono text-sm">${state.balance_usd?.toFixed(2) || '0.00'}</div>
              </div>
              <div className="p-2 rounded bg-purple-900/20 border border-purple-500/20">
                <div className="text-xs text-purple-400 mb-1">Delta (Crypto)</div>
                <div className="font-mono text-sm">₹{((deltaState?.balance || 0) * 83.0).toFixed(2) || '0.00'}</div>
              </div>
            </div>
          </div>
          
        </div>
      </CardContent>
    </Card>
  );
}
