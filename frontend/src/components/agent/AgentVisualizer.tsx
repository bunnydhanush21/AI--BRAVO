import React from 'react';
import { useBackend } from '@/lib/BackendContext';

export function AgentVisualizer() {
  const { state } = useBackend();
  const aiIntel = state.ai_intelligence || {};
  const omni = aiIntel.omni || {};
  
  // Extract reasoning context
  const reasoning = aiIntel.reasoning_context || {};

  return (
    <div className="flex flex-col h-full gap-4 overflow-y-auto pr-2">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Brain Status Cards */}
        <BrainCard title="MACRO BRAIN" data={omni.macro_brain || {}} color="from-purple-500 to-indigo-600" icon="🌍" />
        <BrainCard title="NEWS BRAIN" data={omni.news_brain || {}} color="from-blue-500 to-cyan-600" icon="📰" />
        <BrainCard title="SENTIMENT BRAIN" data={omni.sentiment_brain || {}} color="from-pink-500 to-rose-600" icon="🔥" />
        <BrainCard title="MICROSTRUCTURE" data={omni.microstructure || {}} color="from-emerald-500 to-teal-600" icon="🔬" />
      </div>

      {/* ATLAS Reasoning Chain */}
      <div className="bg-slate-900/60 backdrop-blur-md border border-white/10 rounded-2xl p-5 shadow-xl">
        <h3 className="text-cyan-400 font-bold mb-4 tracking-widest text-sm flex items-center gap-2">
          <span>🧠</span> ATLAS REASONING CHAIN
        </h3>
        
        {Object.keys(reasoning).length === 0 ? (
          <div className="text-slate-500 text-sm italic py-4">Waiting for ATLAS to form a market consensus...</div>
        ) : (
          <div className="space-y-4">
            {Object.entries(reasoning).map(([domain, logic]: [string, any]) => (
              <div key={domain} className="border-l-2 border-indigo-500 pl-4 py-1">
                <div className="text-xs font-bold text-indigo-400 uppercase tracking-wider mb-1">{domain} Consensus</div>
                <div className="text-slate-300 text-sm whitespace-pre-wrap">{JSON.stringify(logic, null, 2)}</div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Advanced Market Regimes */}
      {aiIntel.regimes && (
        <div className="bg-slate-900/60 backdrop-blur-md border border-white/10 rounded-2xl p-5 shadow-xl">
          <h3 className="text-cyan-400 font-bold mb-4 tracking-widest text-sm flex items-center gap-2">
            <span>📈</span> LIVE MARKET REGIMES
          </h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {Object.entries(aiIntel.regimes).map(([symbol, regimeInfo]: [string, any]) => (
              <div key={symbol} className="bg-slate-800/50 rounded-lg p-3 border border-white/5">
                <div className="font-bold text-white">{symbol}</div>
                <div className={`text-sm font-semibold mt-1 ${
                  regimeInfo.regime?.includes('BULL') ? 'text-green-400' :
                  regimeInfo.regime?.includes('BEAR') ? 'text-red-400' : 'text-yellow-400'
                }`}>
                  {regimeInfo.regime || 'UNKNOWN'}
                </div>
                <div className="text-xs text-slate-500 mt-1">Conf: {regimeInfo.confidence || 0}%</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function BrainCard({ title, data, color, icon }: { title: string, data: any, color: string, icon: string }) {
  const isHealthy = data.status === 'OK' || data.health === 'OK' || Object.keys(data).length > 0;
  
  return (
    <div className={`bg-slate-900/60 backdrop-blur-md border border-white/10 rounded-xl p-4 shadow-lg relative overflow-hidden group`}>
      <div className={`absolute top-0 left-0 w-1 h-full bg-gradient-to-b ${color}`} />
      
      <div className="flex justify-between items-start mb-2 pl-2">
        <div className="text-xs font-bold text-slate-400 tracking-wider uppercase flex items-center gap-2">
          <span>{icon}</span> {title}
        </div>
        <div className={`w-2 h-2 rounded-full ${isHealthy ? 'bg-green-500 shadow-[0_0_8px_#22c55e]' : 'bg-red-500 shadow-[0_0_8px_#ef4444] animate-pulse'}`} />
      </div>
      
      <div className="pl-2 mt-4 space-y-2">
        {Object.entries(data).slice(0, 3).map(([k, v]) => (
          <div key={k} className="flex justify-between text-xs">
            <span className="text-slate-500 capitalize">{k.replace(/_/g, ' ')}</span>
            <span className="text-slate-200 font-mono text-right truncate max-w-[100px]" title={String(v)}>
              {typeof v === 'object' ? '...' : String(v)}
            </span>
          </div>
        ))}
        {Object.keys(data).length === 0 && (
          <div className="text-xs text-slate-600 italic">No data yet...</div>
        )}
      </div>
    </div>
  );
}
