import React from 'react';
import { useSwarmStore } from '../../store/swarmStore';
import { Target, ShieldAlert, ArrowUpRight, ArrowDownRight, Link } from 'lucide-react';

export default function GroundedThesisCard({ thesis }: { thesis: any }) {
  const setProvenance = useSwarmStore((state) => state.setProvenance);

  const isLong = thesis.verdict === 'FAVORS_LONG';
  
  return (
    <div className="bg-slate-900 border border-slate-700 rounded-xl p-5 shadow-xl hover:border-slate-500 transition-colors">
      <div className="flex justify-between items-start mb-4">
        <div>
          <h3 className="text-xl font-bold text-white flex items-center">
            {thesis.asset}
            {isLong ? 
              <span className="ml-3 px-2 py-1 bg-emerald-500/20 text-emerald-400 text-xs rounded border border-emerald-500/30 flex items-center"><ArrowUpRight className="w-3 h-3 mr-1"/> LONG</span> : 
              <span className="ml-3 px-2 py-1 bg-rose-500/20 text-rose-400 text-xs rounded border border-rose-500/30 flex items-center"><ArrowDownRight className="w-3 h-3 mr-1"/> SHORT</span>
            }
          </h3>
          <p className="text-slate-400 text-sm mt-1">Research Agent Thesis</p>
        </div>
        
        {/* Confidence Traffic Light */}
        <div className="flex items-center space-x-2">
          <div className={`w-3 h-3 rounded-full ${thesis.confidence >= 80 ? 'bg-emerald-500 animate-pulse' : thesis.confidence >= 50 ? 'bg-amber-500' : 'bg-rose-500'}`}></div>
          <span className="text-slate-300 font-mono text-sm">{thesis.confidence}%</span>
        </div>
      </div>

      <div className="space-y-4">
        {/* Bullish Evidence */}
        <div className="bg-emerald-950/30 p-3 rounded-lg border border-emerald-900/50">
          <h4 className="text-emerald-400 text-sm font-semibold mb-2 flex items-center">
            <Target className="w-4 h-4 mr-2" />
            Bullish Confluence
          </h4>
          <ul className="list-disc list-inside text-slate-300 text-sm space-y-1">
            {thesis.bullish_evidence.map((ev: string, i: number) => (
              <li key={i}>{ev}</li>
            ))}
          </ul>
        </div>

        {/* Bearish Evidence */}
        <div className="bg-rose-950/30 p-3 rounded-lg border border-rose-900/50">
          <h4 className="text-rose-400 text-sm font-semibold mb-2 flex items-center">
            <ShieldAlert className="w-4 h-4 mr-2" />
            Bearish Risks
          </h4>
          <ul className="list-disc list-inside text-slate-300 text-sm space-y-1">
            {thesis.bearish_evidence.map((ev: string, i: number) => (
              <li key={i}>{ev}</li>
            ))}
          </ul>
        </div>
      </div>

      {/* Provenance Footnotes */}
      <div className="mt-5 pt-4 border-t border-slate-700">
        <p className="text-xs text-slate-500 mb-2 font-semibold uppercase tracking-wider">Provenance Citations</p>
        <div className="flex flex-wrap gap-2">
          {thesis.provenance_ids.map((id: string, i: number) => (
            <button
              key={i}
              onClick={() => setProvenance(id)}
              className="flex items-center text-xs bg-slate-800 hover:bg-slate-700 text-slate-300 px-2 py-1 rounded border border-slate-600 transition-colors"
            >
              <Link className="w-3 h-3 mr-1" />
              [{i+1}] {id}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
