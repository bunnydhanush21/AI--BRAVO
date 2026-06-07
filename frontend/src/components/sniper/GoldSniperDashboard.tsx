import React from 'react';
import ConsensusEngineCard from './ConsensusEngineCard';
import SpecialistMetricsCard from './SpecialistMetricsCard';
import TradeDNARecord from './TradeDNARecord';
import { useBackend } from '../../lib/BackendContext';

export default function GoldSniperDashboard() {
  const { state } = useBackend();
  const sniperData = state.ai_intelligence?.sniper_data;

  // Safely extract from backend payload or use fallbacks
  const confScore = sniperData?.confidence_score || 0.0;
  
  const liqScore = sniperData?.specialist_breakdown?.liquidity || 0;
  const liqExplanation = sniperData?.reasoning?.[0] || "Awaiting Live Evaluation...";

  const volScore = sniperData?.specialist_breakdown?.volatility || 0;
  const volExplanation = sniperData?.reasoning?.[1] || "Awaiting Live Evaluation...";

  return (
    <div className="w-full">
      <div className="grid grid-cols-3 gap-4 h-[350px]">
        <ConsensusEngineCard confidenceScore={confScore} />
        <SpecialistMetricsCard 
          liquidity={{ score: liqScore, explanation: liqExplanation.replace(/^.*:\s*/, '') }} 
          volatility={{ score: volScore, explanation: volExplanation.replace(/^.*:\s*/, '') }} 
        />
        <TradeDNARecord />
      </div>
    </div>
  );
}
