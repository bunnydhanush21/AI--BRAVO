import React from 'react';
import { Fingerprint, TrendingUp, CheckCircle2 } from 'lucide-react';
import { motion } from 'framer-motion';

// Mock Data for the UI
const MOCK_DNA_LOGS = [
  {
    ticket: "XAU-STRIKE-901",
    time: "2024-01-15T14:30:00Z",
    result: "+20 Pips",
    r_multiple: "+2.0 R",
    confidence: 94.5,
    reasoning: [
      "Liquidity: Optimal London/NY Overlap",
      "Volatility: 0.5 pip spread, 35 pip ATR",
      "Trend: M15 Expansion Alignment"
    ]
  },
  {
    ticket: "XAU-STRIKE-892",
    time: "2024-01-14T15:15:00Z",
    result: "+20 Pips",
    r_multiple: "+1.9 R",
    confidence: 88.2,
    reasoning: [
      "Liquidity: Late NY Session active",
      "Volatility: 1.1 pip spread, 28 pip ATR",
      "Trend: Institutional Sweep Confirmed"
    ]
  }
];

export default function TradeDNARecord() {
  return (
    <motion.div 
      whileHover={{ scale: 1.02 }}
      transition={{ type: "spring", stiffness: 300 }}
      className="pt-card flex flex-col h-full relative"
    >
      <div className="flex items-center justify-between mb-4 border-b border-[#1a2840] pb-2">
        <div className="flex items-center space-x-2">
          <Fingerprint className="w-4 h-4 text-[#f59e0b]" />
          <h2 className="text-[14px] font-bold text-white tracking-wide">Trade DNA Logs</h2>
        </div>
        <div className="pt-tag pt-tag-y border border-[#f59e0b]/30">
          Recent Strikes
        </div>
      </div>

      <div className="flex-1 overflow-y-auto pr-2 space-y-3 custom-scrollbar relative z-10">
        {MOCK_DNA_LOGS.map((log, i) => (
          <motion.div 
            key={i} 
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.1 }}
            className="bg-[#0d1520] border border-[#1a2840] rounded-lg p-3 group/item hover:border-[#1e3050] transition-all duration-300"
          >
            <div className="flex justify-between items-start mb-2">
              <div>
                <span className="text-white font-mono text-[12px] font-bold tracking-tight">{log.ticket}</span>
                <span className="block text-[11px] text-[#64748b] font-medium mt-0.5">{new Date(log.time).toLocaleTimeString()}</span>
              </div>
              <div className="flex flex-col items-end">
                <span className="text-[#22c55e] font-bold text-[12px] flex items-center pt-tag pt-tag-g border border-[#22c55e]/20">
                  <TrendingUp className="w-3 h-3 mr-1" />
                  {log.result}
                </span>
                <span className="text-[10px] text-[#22c55e]/70 font-bold mt-1">{log.r_multiple}</span>
              </div>
            </div>

            <div className="bg-[#0f1929] rounded border border-[#1a2840] p-2 text-[11px] text-[#64748b] font-mono border-l-2 border-l-[#f59e0b]/50 shadow-inner">
              <div className="text-[#f59e0b] mb-1.5 font-sans font-semibold text-[10px] uppercase tracking-widest flex items-center">
                <CheckCircle2 className="w-3 h-3 mr-1" />
                Reasoning (Conf: {log.confidence}%)
              </div>
              <ul className="space-y-1">
                {log.reasoning.map((r, idx) => (
                  <li key={idx} className="flex items-start">
                    <span className="text-[#f59e0b]/50 mr-1.5">›</span>
                    {r}
                  </li>
                ))}
              </ul>
            </div>
          </motion.div>
        ))}
      </div>
    </motion.div>
  );
}
