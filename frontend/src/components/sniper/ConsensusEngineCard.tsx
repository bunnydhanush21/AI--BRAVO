import React from 'react';
import { ShieldAlert, Crosshair } from 'lucide-react';
import { motion } from 'framer-motion';

export default function ConsensusEngineCard({ confidenceScore }: { confidenceScore: number }) {
  const isAuthorized = confidenceScore >= 85.0;
  
  return (
    <motion.div 
      whileHover={{ scale: 1.02 }}
      transition={{ type: "spring", stiffness: 300 }}
      className="pt-card flex flex-col h-full relative"
    >
      <div className="flex items-center justify-between mb-4 border-b border-[#1a2840] pb-2">
        <div className="flex items-center space-x-2">
          <Crosshair className="w-4 h-4 text-[#06b6d4]" />
          <h2 className="text-[14px] font-bold text-white tracking-wide">Consensus Engine</h2>
        </div>
        <div className="pt-tag pt-tag-b border border-[#2563eb]/30">
          Target: 20 Pips
        </div>
      </div>

      <div className="relative flex-grow flex items-center justify-center">
        <div className="relative flex items-center justify-center w-36 h-36">
          <svg className="w-full h-full transform -rotate-90">
            <circle
              cx="72"
              cy="72"
              r="60"
              stroke="currentColor"
              strokeWidth="6"
              fill="transparent"
              className="text-[#1a2840]"
            />
            <motion.circle
              cx="72"
              cy="72"
              r="60"
              stroke="currentColor"
              strokeWidth="8"
              fill="transparent"
              strokeDasharray={377}
              initial={{ strokeDashoffset: 377 }}
              animate={{ strokeDashoffset: 377 - (377 * confidenceScore) / 100 }}
              transition={{ duration: 1.5, ease: "easeOut" }}
              strokeLinecap="round"
              className={`${isAuthorized ? 'text-[#22c55e] drop-shadow-[0_0_10px_rgba(34,197,94,0.6)]' : 'text-[#ef4444] drop-shadow-[0_0_10px_rgba(239,68,68,0.6)]'}`}
            />
          </svg>
          <div className="absolute flex flex-col items-center justify-center">
            <motion.span 
              key={confidenceScore}
              initial={{ scale: 0.8, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              className="pt-sv text-white"
            >
              {confidenceScore.toFixed(1)}<span className="text-[12px] text-[#64748b]">%</span>
            </motion.span>
            <span className="pt-lbl uppercase tracking-widest">Confidence</span>
          </div>
        </div>
      </div>

      <div className="mt-4 pt-3 border-t border-[#1a2840]">
        {isAuthorized ? (
          <motion.div 
            initial={{ scale: 0.95 }}
            animate={{ scale: 1 }}
            className="w-full py-2.5 rounded-md bg-[#22c55e22] border border-[#22c55e] flex items-center justify-center glow-emerald overflow-hidden relative group"
          >
            <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/10 to-transparent -translate-x-full group-hover:animate-[shimmer_1s_infinite]" />
            <Crosshair className="w-4 h-4 text-[#22c55e] mr-2" />
            <span className="text-[#22c55e] font-bold tracking-widest text-[12px] uppercase">Execute Strike</span>
          </motion.div>
        ) : (
          <div className="w-full py-2.5 rounded-md bg-[#ef444422] border border-[#ef4444]/50 flex items-center justify-center">
            <ShieldAlert className="w-4 h-4 text-[#ef4444] mr-2" />
            <span className="text-[#ef4444] font-bold tracking-widest text-[12px] uppercase">Wait / Preserve</span>
          </div>
        )}
      </div>
    </motion.div>
  );
}
