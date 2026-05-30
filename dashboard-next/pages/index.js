import { useEffect } from 'react';
import { useTradingStore } from '../store/tradingStore';
import Sidebar from '../components/Sidebar';
import HeaderBar from '../components/HeaderBar';
import DecisionPanel from '../components/DecisionPanel';
import ControlPanel from '../components/ControlPanel';
import MarketPanel from '../components/MarketPanel';
import NewsTicker from '../components/NewsTicker';
import RecentTrades from '../components/RecentTrades';
import TelegramFeed from '../components/TelegramFeed';
import OmniIntelligencePanel from '../components/OmniIntelligencePanel';
import { PerformancePanel, LatencyChart, Heatmap } from '../components/Charts';

export default function Terminal() {
  const { updateState, setConnected, addTrade, viewMode, availableAssets } = useTradingStore();

  useEffect(() => {
    let ws = null;
    let reconnectTimer = null;
    let isComponentMounted = true;
    let attempt = 0;

    const connect = () => {
      // Use wss if on https, otherwise ws
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      // The API server runs on port 5000 according to docker-compose / next.config.ts
      ws = new WebSocket('ws://localhost:5000/ws');

      ws.onopen = () => {
        if (!isComponentMounted) return;
        console.log('🟢 Connected to AI Bravo backend');
        setConnected(true);
        attempt = 0;
      };

      ws.onclose = () => {
        if (!isComponentMounted) return;
        console.log('🔴 Disconnected from backend');
        setConnected(false);
        // Exponential backoff
        const timeout = Math.min(1000 * Math.pow(1.5, attempt), 10000);
        attempt++;
        reconnectTimer = setTimeout(connect, timeout);
      };

      ws.onmessage = (event) => {
        if (!isComponentMounted) return;
        try {
          const msg = JSON.parse(event.data);
          
          if (msg.type === 'state_update') {
            const data = msg.data;
            const decisions = data.ai_intelligence?.latest_decisions || {};
            const activeAsset = useTradingStore.getState().activeAsset;
            const activeDecision = decisions[activeAsset];

            const latencyData = data.latency?.signal_gen || {};
            const avgLatencyMs = latencyData.avg ? latencyData.avg / 1000 : 0;

            const mappedData = {
              balance: data.user_state?.balance || 100000,
              equity: data.user_state?.total_value || data.user_state?.balance || 100000,
              pnl: (data.user_state?.total_value || 0) - (data.user_state?.balance || 0),
              winrate: data.ai_intelligence?.metrics?.win_rate || 0,
              latency: avgLatencyMs,
              execution: { 
                activePositions: data.user_state?.positions?.length || 0,
                positions: data.user_state?.positions || []
              },
              agentRunning: data.agent_running || false,
              cycle: data.cycle || 0,
              news: (data.activity || []).slice(0, 10).map(a => ({
                headline: a,
                impact: a.includes('HIGH') || a.includes('🔴') ? 'HIGH' : 'LOW',
                source: a.includes('Manual') ? 'MANUAL' : 'ATLAS'
              })),
              dailyDD: data.risk?.daily_loss_pct || 0,
              totalDD: data.risk?.total_dd_pct || 0,
              dailyLimitRemaining: data.risk?.daily_limit_buffer_pct || 0,
              safeMode: data.risk?.trading_halted || false,
              safeModeReason: data.risk?.halt_reason || null,
              riskStatus: data.risk?.status || '✅ SAFE',
              activeEAs: activeDecision?.ea_consensus?.active_eas || [],
              telegramSignals: data.telegram_signals || [],
              omniIntelligence: data.ai_intelligence?.omni || {},
            };

            if (data.market_prices && data.market_prices[activeAsset]) {
                const currentPrice = data.market_prices[activeAsset];
                const prevPrice = useTradingStore.getState().market?.price || currentPrice;
                const change = prevPrice !== 0 ? ((currentPrice - prevPrice) / prevPrice) * 100 : 0;
                mappedData.market = {
                    price: currentPrice,
                    change: change,
                    high: Math.max(currentPrice, useTradingStore.getState().market?.high || currentPrice),
                    low: Math.min(currentPrice, useTradingStore.getState().market?.low || currentPrice),
                };
            }

            if (activeDecision) {
              mappedData.decision = {
                action: activeDecision.action || 'HOLD',
                confidence: activeDecision.composite_confidence || activeDecision.confidence || 0,
                riskLevel: activeDecision.risk_level || 'UNKNOWN',
                reason: activeDecision.rationale || 'Awaiting signal...',
                sl: activeDecision.sl || 0,
                tp: activeDecision.tp || 0,
                entry: activeDecision.price || 0,
                orderBlock: activeDecision.order_block || null,
              };
            }

            updateState(mappedData);
          } else if (msg.type === 'toast') {
             if (msg.data && msg.data.msg && msg.data.msg.includes('Executed')) {
              addTrade({
                time: new Date().toLocaleTimeString(),
                asset: 'EURUSD',
                action: msg.data.msg.includes('BUY') ? 'BUY' : 'SELL',
                size: 0.1,
                source: 'AI'
              });
            }
          }
        } catch (err) {
          console.error("Error parsing websocket message", err);
        }
      };
    };

    connect();

    return () => {
      isComponentMounted = false;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws) {
        ws.onclose = null; // Prevent reconnect logic on unmount
        ws.close();
      }
    };
  }, [updateState, setConnected, addTrade]);

  return (
    <div className="h-screen w-full bg-[var(--bg-deep)] text-[var(--text-primary)] p-2 flex gap-2 overflow-hidden">
      
      {/* LEFT: Sidebar */}
      <Sidebar />

      {/* CENTER: Main Content */}
      <div className="flex-1 flex flex-col gap-2 min-w-0">
        
        {/* Header */}
        <HeaderBar />

        {/* Main Grid */}
        <div className="flex-1 flex gap-2 min-h-0">
          
          {/* Left/Center Content based on View Mode */}
          {viewMode === 'SINGLE' ? (
            <div className="flex-1 flex flex-col gap-2 min-w-0">
              {/* TradingView + AI Panel */}
              <div className="flex-[3] flex gap-2 min-h-0">
                <div className="flex-[2.5] min-w-0">
                  <MarketPanel />
                </div>
                <div className="flex-1 min-w-0">
                  <OmniIntelligencePanel />
                </div>
              </div>

              {/* News Ticker */}
              <NewsTicker />

              {/* Bottom Row */}
              <div className="flex-1 flex gap-2 min-h-0">
                <div className="flex-1 min-w-0">
                  <Heatmap />
                </div>
                <div className="flex-1 min-w-0">
                  <LatencyChart />
                </div>
                <div className="flex-1 min-w-0">
                  <PerformancePanel />
                </div>
              </div>
            </div>
          ) : (
            <div className="flex-1 grid grid-cols-2 grid-rows-2 gap-2 min-w-0">
              {availableAssets.slice(0, 4).map(asset => (
                <div key={asset} className="min-w-0 min-h-0">
                  <MarketPanel asset={asset} />
                </div>
              ))}
            </div>
          )}

          {/* RIGHT: Controls + Telegram */}
          <div className="w-72 shrink-0 flex flex-col gap-2">
            <div className="flex-[1] min-h-0">
              <ControlPanel />
            </div>
            <div className="flex-[2] min-h-0">
              <TelegramFeed />
            </div>
          </div>

        </div>
      </div>
    </div>
  );
}
