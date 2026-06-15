'use client';
/* eslint-disable @typescript-eslint/no-explicit-any */
import React, { createContext, useContext, useEffect, useState } from 'react';
import { API } from '@/lib/api';

// Define the exact state structure built by fastapi_server.py
export interface BackendState {
  bridge_connected: boolean;
  account: any;
  user_state: {
    balance: number;
    total_value: number;
    equity?: number;
    positions: any[];
  };
  risk: any;
  latency: any;
  cycle: number;
  agent_running: boolean;
  activity: string[];
  ai_intelligence: {
    params?: any;
    regimes?: any;
    metrics?: any;
    latest_decisions?: any[];
    equity_status?: string;
    model_drift?: string;
    reasoning?: string;
    omni?: any;
    reasoning_context?: any;
    sniper_data?: any;
    tqi_score?: string;
  };
  news_events?: any[];
  balance_usd?: number;
  delta_exchange?: {
    balance: number;
    positions: any[];
  };
}

const defaultState: BackendState = {
  bridge_connected: false,
  account: {},
  user_state: { balance: 0, total_value: 0, positions: [] },
  risk: {},
  latency: {},
  cycle: 0,
  agent_running: false,
  activity: [],
  ai_intelligence: {}
};

interface BackendContextProps {
  state: BackendState;
  isConnected: boolean;
  executeTrade: (action: 'BUY' | 'SELL', symbol: string, lot: number) => Promise<any>;
  controlAgent: (action: 'START' | 'STOP') => Promise<any>;
  closePosition: (ticket: string, portion?: number) => Promise<any>;
}

const BackendContext = createContext<BackendContextProps>({
  state: defaultState,
  isConnected: false,
  executeTrade: async () => {},
  controlAgent: async () => {},
  closePosition: async () => {}
});

export function BackendProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<BackendState>(defaultState);
  const [isConnected, setIsConnected] = useState(false);

  useEffect(() => {
    let ws: WebSocket;
    let reconnectTimer: NodeJS.Timeout;

    const connect = () => {
      ws = new WebSocket(API.ws);
      
      ws.onopen = () => {
        setIsConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          if (payload.type === 'state_update' && payload.data) {
            setState(payload.data);
          }
        } catch (e) {
          console.error("Failed to parse websocket message", e);
        }
      };

      ws.onclose = () => {
        setIsConnected(false);
        // Attempt to reconnect every 3 seconds
        reconnectTimer = setTimeout(connect, 3000);
      };

      ws.onerror = () => {
        ws.close();
      };
    };

    connect();

    return () => {
      clearTimeout(reconnectTimer);
      if (ws) ws.close();
    };
  }, []);

  const executeTrade = async (action: 'BUY' | 'SELL', symbol: string, lot: number) => {
    try {
      const res = await fetch(API.url('/api/execute'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, symbol, lot })
      });
      return await res.json();
    } catch (e) {
      console.error(e);
      return { status: 'error', message: 'Network error' };
    }
  };

  const controlAgent = async (action: 'START' | 'STOP') => {
    try {
      const res = await fetch(API.url('/api/control'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action })
      });
      return await res.json();
    } catch (e) {
      console.error(e);
      return { status: 'error', message: 'Network error' };
    }
  };

  const closePosition = async (ticket: string, portion: number = 1.0) => {
    try {
      const res = await fetch(API.url('/api/control'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'CLOSE_POSITION', ticket, portion })
      });
      return await res.json();
    } catch (e) {
      console.error(e);
      return { status: 'error', message: 'Network error' };
    }
  };

  return (
    <BackendContext.Provider value={{ state, isConnected, executeTrade, controlAgent, closePosition }}>
      {children}
    </BackendContext.Provider>
  );
}

export const useBackend = () => useContext(BackendContext);
