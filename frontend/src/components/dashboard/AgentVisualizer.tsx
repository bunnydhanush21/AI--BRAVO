import React, { useMemo } from 'react';

const AgentVisualizer = ({ aiIntelligence }: { aiIntelligence: any }) => {
  const reasoningContext = aiIntelligence?.reasoning_context || {};
  const weights = reasoningContext?.expert_weights || {};
  const riskOverlay = reasoningContext?.risk_overlay || null;
  const statEdges = reasoningContext?.stat_edges || [];
  const calibrationScores = reasoningContext?.calibration_scores || {};
  const topEvidence = reasoningContext?.top_evidence || {};
  
  const agents = [
    { id: 'macro', name: 'Macro Brain', icon: '🏛️', scaffold: 'McKinsey', weight: weights.macro || 0.25 },
    { id: 'microstructure', name: 'Microstructure', icon: '📊', scaffold: 'Citadel', weight: weights.microstructure || 0.25 },
    { id: 'news', name: 'News Brain', icon: '📰', scaffold: 'JPMorgan', weight: weights.news || 0.25 },
    { id: 'sentiment', name: 'Sentiment', icon: '🧠', scaffold: 'Behavioral', weight: weights.sentiment || 0.25 }
  ];

  const maxWeight = Math.max(...agents.map(a => a.weight), 0.01);

  const riskScoreColor = (score: number) => {
    if (score >= 0.7) return 'text-red-400';
    if (score >= 0.4) return 'text-yellow-400';
    return 'text-green-400';
  };

  const statusBadgeColor = (status: string) => {
    if (status === 'promoted') return 'bg-green-900/50 text-green-300 border-green-700';
    if (status === 'candidate') return 'bg-blue-900/50 text-blue-300 border-blue-700';
    return 'bg-gray-700 text-gray-300 border-gray-600';
  };

  return (
    <div className="space-y-4">
      {/* MoE Weights Panel */}
      <div className="bg-gray-800 rounded-lg p-6 shadow-xl border border-gray-700">
        <div className="flex justify-between items-center mb-6">
          <h2 className="text-xl font-bold text-white tracking-wide">
            <span className="text-blue-400 mr-2">⚗️</span> Mixture-of-Experts
          </h2>
          <span className="text-xs bg-gray-700 text-gray-300 px-2 py-1 rounded border border-gray-600">
            Phase 3.5 Scaffolds
          </span>
        </div>

        <div className="space-y-4">
          {agents.map(agent => {
            const calibration = calibrationScores[agent.id];
            const evidence = topEvidence[agent.id];
            
            return (
              <div key={agent.id} className="relative">
                <div className="flex justify-between text-sm mb-1">
                  <span className="text-gray-300 font-medium">
                    {agent.icon} {agent.name}
                    <span className="text-gray-500 text-xs ml-2">({agent.scaffold})</span>
                  </span>
                  <div className="flex items-center gap-3">
                    {calibration !== undefined && (
                      <span className="text-xs text-purple-400">
                        Cal: {(calibration * 100).toFixed(0)}%
                      </span>
                    )}
                    <span className="text-blue-400 font-mono">{(agent.weight * 100).toFixed(1)}%</span>
                  </div>
                </div>
                <div className="h-2 w-full bg-gray-700 rounded-full overflow-hidden">
                  <div 
                    className="h-full bg-gradient-to-r from-blue-600 to-cyan-400 rounded-full transition-all duration-1000 ease-in-out"
                    style={{ width: `${(agent.weight / maxWeight) * 100}%` }}
                  ></div>
                </div>
                {evidence && (
                  <div className="text-xs text-gray-500 mt-1 truncate">
                    Top evidence: {evidence}
                  </div>
                )}
              </div>
            );
          })}
        </div>
        
        <div className="mt-4 text-xs text-gray-400 italic">
          Isotonic calibration × regime fitness weighting
        </div>
      </div>

      {/* Risk Overlay Panel */}
      {riskOverlay && (
        <div className="bg-gray-800 rounded-lg p-5 shadow-xl border border-gray-700">
          <div className="flex justify-between items-center mb-4">
            <h3 className="text-lg font-semibold text-white">
              <span className="mr-2">🛡️</span> Risk Overlay
              <span className="text-xs text-gray-400 ml-2">(Bridgewater)</span>
            </h3>
            <span className={`text-sm font-bold ${riskScoreColor(riskOverlay.risk_score || 0)}`}>
              {riskOverlay.action || 'ALLOW'}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3 text-sm">
            <div>
              <span className="text-gray-400">Risk Score:</span>
              <span className={`ml-2 font-mono ${riskScoreColor(riskOverlay.risk_score || 0)}`}>
                {((riskOverlay.risk_score || 0) * 100).toFixed(0)}%
              </span>
            </div>
            <div>
              <span className="text-gray-400">Concentration:</span>
              <span className="ml-2 font-mono text-gray-200">
                {(riskOverlay.concentration_pct || 0).toFixed(1)}%
              </span>
            </div>
          </div>

          {riskOverlay.net_exposure && Object.keys(riskOverlay.net_exposure).length > 0 && (
            <div className="mt-3">
              <span className="text-xs text-gray-400 block mb-1">Net Factor Exposure:</span>
              <div className="flex flex-wrap gap-1">
                {Object.entries(riskOverlay.net_exposure).map(([factor, exposure]: [string, any]) => (
                  <span
                    key={factor}
                    className={`text-xs px-2 py-0.5 rounded border ${
                      Math.abs(exposure) > 2 ? 'bg-red-900/30 border-red-700 text-red-300' :
                      'bg-gray-700 border-gray-600 text-gray-300'
                    }`}
                  >
                    {factor}: {exposure > 0 ? '+' : ''}{exposure}
                  </span>
                ))}
              </div>
            </div>
          )}

          {riskOverlay.reasons && riskOverlay.reasons.length > 0 && (
            <div className="mt-3 text-xs text-gray-400">
              {riskOverlay.reasons.map((reason: string, i: number) => (
                <div key={i} className="truncate">• {reason}</div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Statistical Edges Panel */}
      {statEdges.length > 0 && (
        <div className="bg-gray-800 rounded-lg p-5 shadow-xl border border-gray-700">
          <h3 className="text-lg font-semibold text-white mb-3">
            <span className="mr-2">📈</span> Statistical Edges
            <span className="text-xs text-gray-400 ml-2">(Renaissance)</span>
          </h3>
          <div className="space-y-2">
            {statEdges.slice(0, 5).map((edge: any, i: number) => (
              <div key={i} className="flex items-center justify-between text-sm">
                <div className="flex items-center gap-2">
                  <span className={`text-xs px-2 py-0.5 rounded border ${statusBadgeColor(edge.status)}`}>
                    {edge.status}
                  </span>
                  <span className="text-gray-300 truncate max-w-[200px]">{edge.edge_name}</span>
                </div>
                <div className="flex items-center gap-3 text-xs">
                  <span className="text-green-400 font-mono">
                    {(edge.win_rate * 100).toFixed(1)}% WR
                  </span>
                  <span className="text-gray-500">n={edge.sample_size}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default AgentVisualizer;
