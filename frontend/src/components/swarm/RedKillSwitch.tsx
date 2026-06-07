import React from 'react';
import { useSwarmStore } from '../../store/swarmStore';
import { AlertOctagon } from 'lucide-react';

export default function RedKillSwitch() {
  const triggerKillSwitch = useSwarmStore((state) => state.triggerKillSwitch);
  const isKilled = useSwarmStore((state) => state.isKilled);

  if (isKilled) {
    return (
      <div className="fixed bottom-6 left-6 z-50 bg-rose-950 border border-rose-500 text-rose-400 px-6 py-4 rounded-xl shadow-2xl flex items-center font-bold text-lg">
        <AlertOctagon className="w-6 h-6 mr-3" />
        SWARM HALTED MANUALLY
      </div>
    );
  }

  return (
    <button
      onClick={() => {
        if (confirm("Are you sure you want to instantly HALT the entire swarm and close all trades?")) {
          triggerKillSwitch();
          // In production, emit WebSocket kill signal to backend here
        }
      }}
      className="fixed bottom-6 left-6 z-50 bg-rose-600 hover:bg-rose-500 text-white px-6 py-4 rounded-xl shadow-[0_0_30px_rgba(225,29,72,0.4)] flex items-center font-bold text-lg transition-transform hover:scale-105 active:scale-95"
    >
      <AlertOctagon className="w-6 h-6 mr-3" />
      EMERGENCY HALT
    </button>
  );
}
