import { create } from 'zustand';

interface SwarmState {
  activeTheses: any[];
  agentLogs: string[];
  pendingEvolutions: any[];
  provenanceData: any | null;
  isKilled: boolean;
  
  addThesis: (thesis: any) => void;
  addLog: (log: string) => void;
  addEvolution: (evo: any) => void;
  setProvenance: (data: any | null) => void;
  triggerKillSwitch: () => void;
}

export const useSwarmStore = create<SwarmState>((set) => ({
  activeTheses: [],
  agentLogs: [],
  pendingEvolutions: [],
  provenanceData: null,
  isKilled: false,

  addThesis: (thesis) => set((state) => ({ activeTheses: [thesis, ...state.activeTheses].slice(0, 50) })),
  addLog: (log) => set((state) => ({ agentLogs: [log, ...state.agentLogs].slice(0, 100) })),
  addEvolution: (evo) => set((state) => ({ pendingEvolutions: [evo, ...state.pendingEvolutions] })),
  setProvenance: (data) => set({ provenanceData: data }),
  triggerKillSwitch: () => set({ isKilled: true }),
}));
