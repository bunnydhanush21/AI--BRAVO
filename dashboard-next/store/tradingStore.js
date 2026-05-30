import { create } from 'zustand';

export const useTradingStore = create((set, get) => ({
  // Live Data State
  market: { price: 0, change: 0, high: 0, low: 0 },
  decision: { action: 'HOLD', confidence: 0, riskLevel: 'LOW', reason: 'Waiting for signal' },
  news: [],
  execution: { lastTrade: null, activePositions: 0 },
  recentTrades: [],
  latencyHistory: Array(50).fill(0),
  pnl: 0,
  balance: 100000,
  equity: 100000,
  winrate: 0,
  agentRunning: false,
  cycle: 0,
  
  // Omni-Intelligence State
  omniIntelligence: {
    news: [],
    quant: {},
    ea_consensus: {},
    sentiment: {},
    macro: {},
    microstructure: {},
    telegram: {}
  },

  // Risk & Protection State
  dailyDD: 0,
  totalDD: 0,
  dailyLimitRemaining: 0,
  safeMode: false,
  safeModeReason: null,
  riskStatus: '✅ SAFE',
  activeEAs: [],

  // Active asset and View
  activeAsset: 'EURUSD',
  availableAssets: ['EURUSD', 'GBPUSD', 'XAUUSD', 'US30'],
  viewMode: 'SINGLE', // 'SINGLE' or 'GRID'

  // Manual Control State
  mode: 'AUTO',
  positionSize: 0.1,
  maxRisk: 1.0,
  stopLoss: 50,
  takeProfit: 100,

  // AI Filters
  allowAITrades: true,
  blockLowConfidence: true,
  newsFilter: true,
  volatilityFilter: false,

  // Socket connection
  connected: false,

  // Sidebar
  sidebarCollapsed: false,

  // Actions
  updateState: (newData) => set((state) => {
    const newLatency = newData.latency ? 
      [...state.latencyHistory.slice(1), newData.latency] : 
      state.latencyHistory;
    const newNews = newData.news ? 
      [...newData.news, ...state.news].slice(0, 50) : 
      state.news;
    return { ...newData, latencyHistory: newLatency, news: newNews };
  }),

  setActiveAsset: (asset) => set({ activeAsset: asset, viewMode: 'SINGLE' }),
  setViewMode: (mode) => set({ viewMode: mode }),
  setMode: (mode) => set({ mode }),
  setPositionSize: (size) => set({ positionSize: size }),
  setRiskControl: (key, value) => set({ [key]: value }),
  toggleFilter: (filterName) => set((state) => ({ [filterName]: !state[filterName] })),
  setConnected: (status) => set({ connected: status }),
  toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),

  addTrade: (trade) => set((state) => ({
    recentTrades: [trade, ...state.recentTrades].slice(0, 20)
  })),

  executeTrade: async (action) => {
    const state = get();
    try {
      const res = await fetch('/api/execute', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action,
          symbol: state.activeAsset,
          lot: state.positionSize,
          mode: state.mode,
          sl: state.stopLoss,
          tp: state.takeProfit
        })
      });
      const result = await res.json();
      if (result.status === 'ok') {
        state.addTrade({
          time: new Date().toLocaleTimeString(),
          asset: state.activeAsset,
          action,
          size: state.positionSize,
          source: 'MANUAL'
        });
      }
    } catch (e) {
      console.error('Failed to execute trade', e);
    }
  },

  closeAll: async () => {
    try {
      await fetch('/api/control', { 
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'CLOSE_ALL' })
      });
    } catch (e) {
      console.error('Failed to close positions', e);
    }
  },

  closePosition: async (ticket, portion = 1.0) => {
    try {
      await fetch('/api/control', { 
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'CLOSE_POSITION', ticket, portion })
      });
    } catch (e) {
      console.error('Failed to close position', e);
    }
  },

  startAgent: async () => {
    try {
      await fetch('/api/control', { 
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'START' })
      });
      set({ agentRunning: true, mode: 'AUTO', allowAITrades: true });
    } catch (e) {
      console.error('Failed to start agent', e);
    }
  },

  shutdown: async () => {
    try {
      await fetch('/api/control', { 
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'STOP' })
      });
      set({ mode: 'MANUAL', allowAITrades: false, agentRunning: false });
    } catch (e) {
      console.error('Failed to shutdown', e);
    }
  },

  resumeSafeMode: async () => {
    try {
      await fetch('/api/control', { 
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'RESUME_SAFE_MODE' })
      });
      // the socket state update will flip safeMode back to false
    } catch (e) {
      console.error('Failed to resume safe mode', e);
    }
  }
}));
