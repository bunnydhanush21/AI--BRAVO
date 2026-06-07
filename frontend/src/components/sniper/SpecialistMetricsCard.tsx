import React from 'react';
import { Droplets, Activity, Layers } from 'lucide-react';
import { motion } from 'framer-motion';

interface SpecialistData {
  score: number;
  explanation: string;
}

export default function SpecialistMetricsCard({
  liquidity,
  volatility
}: {
  liquidity: SpecialistData;
  volatility: SpecialistData;
}) {
  return (
    <motion.div 
      whileHover={{ scale: 1.02 }}
      transition={{ type: "spring", stiffness: 300 }}
      className="pt-card flex flex-col h-full"
    >
      <div className="flex items-center justify-between mb-4 border-b border-[#1a2840] pb-2">
        <div className="flex items-center space-x-2">
          <Layers className="w-4 h-4 text-[#a855f7]" />
          <h2 className="text-[14px] font-bold text-white tracking-wide">Market Specialists</h2>
        </div>
      </div>
      
      <div className="flex flex-col space-y-5 relative z-10 flex-grow justify-center">
        {/* Liquidity */}
        <div className="flex flex-col space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2 pt-tag pt-tag-c border border-[#06b6d4]/30">
              <Droplets className="w-3 h-3 mr-1" />
              <span>Liquidity Regime</span>
            </div>
            <span className="text-white font-bold">{liquidity.score}%</span>
          </div>
          <div className="w-full h-1.5 bg-[#1a2840] rounded-full overflow-hidden">
            <motion.div 
              initial={{ width: 0 }}
              animate={{ width: `${liquidity.score}%` }}
              transition={{ duration: 1, ease: "easeOut" }}
              className="h-full bg-[#06b6d4] rounded-full shadow-[0_0_10px_rgba(6,182,212,0.8)]" 
            />
          </div>
          <p className="text-[11px] text-[#64748b] leading-relaxed italic border-l-2 border-[#06b6d4]/50 pl-2 bg-[#1a2840]/30 py-1 pr-1 rounded-r-md">
            "{liquidity.explanation}"
          </p>
        </div>

        {/* Volatility */}
        <div className="flex flex-col space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2 pt-tag pt-tag-p border border-[#a855f7]/30">
              <Activity className="w-3 h-3 mr-1" />
              <span>Volatility Health</span>
            </div>
            <span className="text-white font-bold">{volatility.score}%</span>
          </div>
          <div className="w-full h-1.5 bg-[#1a2840] rounded-full overflow-hidden">
            <motion.div 
              initial={{ width: 0 }}
              animate={{ width: `${volatility.score}%` }}
              transition={{ duration: 1, delay: 0.2, ease: "easeOut" }}
              className="h-full bg-[#a855f7] rounded-full shadow-[0_0_10px_rgba(168,85,247,0.8)]" 
            />
          </div>
          <p className="text-[11px] text-[#64748b] leading-relaxed italic border-l-2 border-[#a855f7]/50 pl-2 bg-[#1a2840]/30 py-1 pr-1 rounded-r-md">
            "{volatility.explanation}"
          </p>
        </div>
      </div>
    </motion.div>
  );
}
