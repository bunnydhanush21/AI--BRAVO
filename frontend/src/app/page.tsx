"use client";

import React, { useEffect, useState } from 'react';
import SwarmWorkspace from '../components/swarm/SwarmWorkspace';
import ProvenancePanel from '../components/swarm/ProvenancePanel';
import EvolutionGitOpsPanel from '../components/swarm/EvolutionGitOpsPanel';
import RedKillSwitch from '../components/swarm/RedKillSwitch';
import { useSwarmStream } from '../lib/useSwarmStream';

export default function Home() {
  // Initialize the WebSocket telemetry stream
  useSwarmStream();
  
  const [mounted, setMounted] = useState(false);
  
  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) return null;

  return (
    <main className="min-h-screen bg-slate-950 text-slate-200">
      {/* 
        The primary unified Perala-style workspace housing the Activity Log 
        and Grounded Thesis feed using React-Grid-Layout.
      */}
      <SwarmWorkspace />
      
      {/* Absolute positioned overlay components */}
      <ProvenancePanel />
      <EvolutionGitOpsPanel />
      <RedKillSwitch />
    </main>
  );
}
