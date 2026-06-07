import React, { useEffect, useRef } from 'react';
import { useSwarmStore } from '../../store/swarmStore';
import { Terminal } from 'lucide-react';

export default function AgentActivityLog() {
  const agentLogs = useSwarmStore((state) => state.agentLogs);
  const logEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [agentLogs]);

  return (
    <div className="flex flex-col h-full bg-slate-900 border border-slate-700 rounded-xl overflow-hidden shadow-2xl">
      <div className="bg-slate-800 px-4 py-3 flex items-center border-b border-slate-700">
        <Terminal className="w-5 h-5 text-cyan-400 mr-2" />
        <h2 className="text-slate-100 font-semibold tracking-wide">Swarm Orchestrator Log</h2>
      </div>
      
      <div className="flex-1 p-4 overflow-y-auto font-mono text-sm">
        {agentLogs.length === 0 ? (
          <div className="text-slate-500 italic">Waiting for swarm telemetry...</div>
        ) : (
          agentLogs.map((log, i) => (
            <div key={i} className="mb-1 text-slate-300">
              {log.includes('ERROR') ? (
                <span className="text-rose-400">{log}</span>
              ) : log.includes('Orchestrator') ? (
                <span className="text-cyan-300">{log}</span>
              ) : log.includes('RiskGovernor') ? (
                <span className="text-emerald-400 font-bold">{log}</span>
              ) : (
                <span>{log}</span>
              )}
            </div>
          ))
        )}
        <div ref={logEndRef} />
      </div>
    </div>
  );
}
