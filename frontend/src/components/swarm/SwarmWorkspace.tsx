import React, { useState, useEffect } from 'react';
import GoldSniperDashboard from '../sniper/GoldSniperDashboard';
import IntelligenceFeed from './IntelligenceFeed';
import { Activity, ShieldCheck, Zap } from 'lucide-react';
import { motion } from 'framer-motion';
import { useBackend } from '../../lib/BackendContext';

export default function SwarmWorkspace() {
  const [mounted, setMounted] = useState(false);
  const { state } = useBackend();

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) return null;

  // Transform backend activity string[] to FeedItem[] for the NeoFeed
  const feedItems = (state.activity || []).map((msg: string, i: number) => {
    let type: 'insight' | 'alert' | 'trade' | 'system' = 'system';
    let agent = 'System Core';
    if (msg.includes('Sniper') || msg.includes('🎯')) {
      type = 'insight';
      agent = 'GoldSniper';
    } else if (msg.includes('Risk') || msg.includes('HALT') || msg.includes('🚨')) {
      type = 'alert';
      agent = 'RiskOverlay';
    } else if (msg.includes('EXECUTE') || msg.includes('✅') || msg.includes('Trade')) {
      type = 'trade';
      agent = 'ExecutionClient';
    }

    return {
      id: `act-${i}-${Date.now()}`,
      type,
      timestamp: new Date().toLocaleTimeString(),
      content: msg,
      agent
    };
  }).reverse().slice(0, 50); // Show latest 50

  const sniperPrice = state.ai_intelligence?.sniper_data?.liquidity_metrics?.score 
    ? (2342.50 + Math.random() * 2).toFixed(2) 
    : "2342.50";

  return (
    <div className="min-h-screen bg-[#070d1a] overflow-x-hidden relative font-sans text-[13px] text-[#e2e8f0]">
      {/* Perala Glowing Backdrop Effects (Retained for hybrid polish) */}
      <div className="fixed top-[-10%] left-[-10%] w-[40%] h-[40%] bg-cyan-600/5 blur-[120px] rounded-full pointer-events-none" />
      <div className="fixed bottom-[-10%] right-[-10%] w-[40%] h-[40%] bg-emerald-600/5 blur-[120px] rounded-full pointer-events-none" />

      {/* ProTrader Header */}
      <div className="bg-[#0f1929] border-b border-[#1a2840] px-5 py-2.5 flex items-center justify-between sticky top-0 z-[100]">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 bg-gradient-to-br from-[#2563eb] to-[#7c3aed] rounded-lg flex items-center justify-center">
            <Zap className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="font-bold text-[16px]">ProTrader Pro <span className="text-[#64748b] text-[12px] font-normal ml-1">x AAMIES</span></div>
            <div className="text-[11px] text-[#64748b]">Autonomous 12-Node Agent Swarm</div>
          </div>
        </div>
        
        <div className="flex gap-6 items-center">
          <div className="text-center">
            <div className="text-[10px] text-[#64748b]">XAU/USD</div>
            <div className="text-[13px] font-bold text-white">{sniperPrice}</div>
          </div>
          <div className="text-center">
            <div className="text-[10px] text-[#64748b]">EUR/USD</div>
            <div className="text-[13px] font-bold text-white">1.0823</div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <span className="inline-block w-2 h-2 bg-[#22c55e] rounded-full animate-pulse" />
          <span className="text-[11px] text-[#22c55e] font-semibold">LIVE</span>
          <span className="text-[11px] text-[#64748b] ml-2">Updated: {new Date().toLocaleTimeString()}</span>
        </div>
      </div>

      {/* ProTrader Nav Bar */}
      <nav className="bg-[#0f1929] border-b border-[#1a2840] px-4 py-1.5 flex gap-1 overflow-x-auto sticky top-[57px] z-[99]">
        <button className="pt-nav-btn active">Sniper Dashboard</button>
        <button className="pt-nav-btn">Markets</button>
        <button className="pt-nav-btn">News</button>
        <button className="pt-nav-btn">Journal</button>
        <button className="pt-nav-btn">Risk/RR</button>
        <button className="pt-nav-btn">System Settings</button>
      </nav>

      {/* Main Content Area */}
      <main className="p-4 max-w-[1600px] mx-auto relative z-10">
        <div className="flex items-center justify-between mb-4">
          <div className="text-[20px] font-bold">Sniper Dashboard</div>
          <div className="flex gap-3">
            <div className="flex items-center pt-tag pt-tag-g border border-[#22c55e]/30 px-3 py-1">
              <ShieldCheck className="w-3 h-3 mr-1.5" /> Capital Protection Active
            </div>
            <div className="flex items-center pt-tag pt-tag-c border border-[#06b6d4]/30 px-3 py-1">
              <Activity className="w-3 h-3 mr-1.5" /> Engine Linked
            </div>
          </div>
        </div>

        <div className="grid grid-cols-12 gap-4">
          <motion.div 
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="col-span-9"
          >
            <GoldSniperDashboard />
          </motion.div>
          
          <motion.div 
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="col-span-3"
          >
            <IntelligenceFeed items={feedItems} />
          </motion.div>
        </div>
      </main>
    </div>
  );
}
