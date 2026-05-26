'use client';

import React, { useEffect, useState } from 'react';
import { useBackend } from '@/lib/BackendContext';
import { cn } from '@/components/ui/Card';

export function Header() {
  const [mounted, setMounted] = useState(false);
  const [time, setTime] = useState('');
  
  const { isConnected, state, controlAgent } = useBackend();
  const [isToggling, setIsToggling] = useState(false);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setMounted(true);
    setTime(new Date().toLocaleTimeString());
    const int = setInterval(() => {
      setTime(new Date().toLocaleTimeString());
    }, 1000);
    return () => clearInterval(int);
  }, []);

  if (!mounted) return null;

  const handleToggleAgent = async () => {
    setIsToggling(true);
    await controlAgent(state.agent_running ? 'STOP' : 'START');
    setIsToggling(false);
  };

  return (
    <div className="bg-[#0f1929] border-b border-card-border p-3 px-5 flex items-center justify-between sticky top-0 z-50">
      <div className="flex items-center gap-3">
        <div className="w-9 h-9 bg-gradient-to-br from-primary to-purple-600 rounded-lg flex items-center justify-center text-xl shadow-lg shadow-primary/20">⚡</div>
        <div>
          <div className="font-bold text-base tracking-tight leading-tight">AI Bravo Dashboard</div>
          <div className="text-[11px] text-muted font-medium">Next.js Autonomous Agent Console</div>
        </div>
      </div>
      
      <div className="flex items-center gap-4">
        {state.user_state.balance > 0 && (
          <div className="hidden md:flex items-center gap-4 mr-4 bg-[#1a2840] px-3 py-1.5 rounded-full border border-card-border">
            <span className="text-[11px] text-muted font-semibold tracking-wide">BALANCE:</span>
            <span className="font-bold font-mono text-sm">${state.user_state.balance.toLocaleString()}</span>
            <span className="text-[11px] text-muted font-semibold tracking-wide ml-2">EQUITY:</span>
            <span className="font-bold font-mono text-sm text-cyan-500">${state.user_state.total_value.toLocaleString()}</span>
          </div>
        )}
        <button 
          onClick={handleToggleAgent}
          disabled={!isConnected || isToggling}
          className={cn(
            "px-4 py-1.5 rounded-full text-xs font-bold transition-all flex items-center gap-2",
            state.agent_running 
              ? "bg-danger/20 text-danger border border-danger hover:bg-danger/30" 
              : "bg-success/20 text-success border border-success hover:bg-success/30",
            (!isConnected || isToggling) && "opacity-50 cursor-not-allowed"
          )}
        >
          <span className={cn("w-2 h-2 rounded-full", state.agent_running ? "bg-danger animate-pulse" : "bg-success")}></span>
          {isToggling ? '...' : state.agent_running ? 'STOP AGENT' : 'START AGENT'}
        </button>

        <div className="flex items-center gap-2 bg-[#1a2840] px-3 py-1.5 rounded-full">
          <span className={cn(
            "inline-block w-2 h-2 rounded-full",
            isConnected ? "bg-success animate-pulse shadow-[0_0_8px_#22c55e]" : "bg-danger"
          )}></span>
          <span className={cn("text-[10px] font-bold", isConnected ? "text-success" : "text-danger")}>
            {isConnected ? 'WS CONNECTED' : 'WS DISCONNECTED'}
          </span>
        </div>
        
        <span className="text-[11px] text-muted font-mono font-medium ml-2 w-20 text-right">{time}</span>
      </div>
    </div>
  );
}
