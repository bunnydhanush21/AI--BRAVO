import React from 'react';
import { useSwarmStore } from '../../store/swarmStore';
import { GitMerge, Beaker, Check, X as CloseIcon } from 'lucide-react';

export default function EvolutionGitOpsPanel() {
  const pendingEvolutions = useSwarmStore((state) => state.pendingEvolutions);

  if (pendingEvolutions.length === 0) return null;

  return (
    <div className="fixed bottom-6 right-6 w-[450px] bg-indigo-950 border border-indigo-500 rounded-xl shadow-[0_0_40px_rgba(99,102,241,0.2)] z-40 overflow-hidden">
      <div className="bg-indigo-900 px-4 py-3 flex justify-between items-center border-b border-indigo-500">
        <h3 className="text-white font-bold flex items-center">
          <GitMerge className="w-5 h-5 mr-2 text-indigo-300" />
          Pending Evolution (GitOps)
        </h3>
        <span className="bg-indigo-500 text-white text-xs px-2 py-1 rounded-full animate-pulse">
          Action Required
        </span>
      </div>

      <div className="p-5">
        {pendingEvolutions.map((evo, i) => (
          <div key={i} className="mb-4 last:mb-0">
            <div className="mb-3">
              <p className="text-xs text-indigo-300 uppercase font-bold tracking-wider mb-1">Issue Diagnosed</p>
              <p className="text-sm text-white bg-indigo-900/50 p-2 rounded">{evo.issue_diagnosed}</p>
            </div>

            <div className="mb-4">
              <p className="text-xs text-indigo-300 uppercase font-bold tracking-wider mb-1">Proposed Code / Tweak</p>
              <pre className="text-xs text-emerald-400 bg-slate-950 p-3 rounded border border-slate-800 overflow-x-auto">
                {JSON.stringify(evo.proposed_tweak, null, 2)}
              </pre>
            </div>

            <div className="flex items-center justify-between mb-4 bg-slate-900 p-3 rounded border border-slate-700">
              <div className="flex items-center">
                <Beaker className="w-4 h-4 text-cyan-400 mr-2" />
                <span className="text-sm text-slate-300">Sandbox Backtest</span>
              </div>
              <span className="text-emerald-400 font-mono font-bold">{evo.backtest_confidence}% EV Increase</span>
            </div>

            <div className="flex space-x-3">
              <button className="flex-1 bg-emerald-600 hover:bg-emerald-500 text-white py-2 rounded-lg font-semibold flex items-center justify-center transition-colors">
                <Check className="w-4 h-4 mr-2" /> Approve & Hot-Reload
              </button>
              <button className="flex-1 bg-slate-700 hover:bg-slate-600 text-white py-2 rounded-lg font-semibold flex items-center justify-center transition-colors">
                <CloseIcon className="w-4 h-4 mr-2" /> Reject
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
