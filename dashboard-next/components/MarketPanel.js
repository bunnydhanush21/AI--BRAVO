import { useEffect, useRef, useState } from 'react';
import { createChart, CandlestickSeries, HistogramSeries, CrosshairMode } from 'lightweight-charts';
import { useTradingStore } from '../store/tradingStore';

const TIMEFRAMES = ['M1', 'M5', 'M15', 'H1', 'H4', 'D1'];
const TF_MAP = { M1: '1m', M5: '5m', M15: '15m', H1: '1h', H4: '4h', D1: '1d' };

export default function MarketPanel({ asset }) {
  const chartContainerRef = useRef(null);
  const tooltipRef = useRef(null);
  const chartRef = useRef(null);
  const seriesRef = useRef(null);
  const priceLinesRef = useRef([]);

  const { activeAsset, market, execution, decision } = useTradingStore();
  const symbol = asset || activeAsset;
  
  const [chartData, setChartData] = useState([]);
  const [volumeData, setVolumeData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [timeframe, setTimeframe] = useState('M5');

  // Helper to format currency/prices
  const formatPrice = (price) => {
    if (!price) return '0.00000';
    return price.toFixed(5);
  };

  // Fetch MT5 Candles
  useEffect(() => {
    let isMounted = true;
    setLoading(true);

    const fetchCandles = async () => {
      try {
        const res = await fetch(`/api/candles/${symbol}?interval=${TF_MAP[timeframe] || '5m'}`);
        if (!res.ok) {
          console.warn(`Candles API returned ${res.status}`);
          if (isMounted) setLoading(false);
          return;
        }
        const text = await res.text();
        if (!text || text.trim().length === 0) {
          if (isMounted) setLoading(false);
          return;
        }
        let data;
        try { data = JSON.parse(text); } catch { 
          console.warn("Candles API returned non-JSON:", text.slice(0, 100));
          if (isMounted) setLoading(false);
          return;
        }
        if (data && Array.isArray(data)) {
          const formattedCandles = [];
          const formattedVolume = [];
          
          data.forEach(d => {
            const time = Math.floor(new Date(d.time || d.timestamp || d.t * 1000 || Date.now()).getTime() / 1000);
            formattedCandles.push({
              time,
              open: d.open,
              high: d.high,
              low: d.low,
              close: d.close,
            });
            formattedVolume.push({
              time,
              value: d.volume || 0,
              color: d.close >= d.open ? 'rgba(8, 153, 129, 0.4)' : 'rgba(242, 54, 69, 0.4)'
            });
          });
          
          // Deduplicate and Sort
          const uniqueCandles = formattedCandles.filter((v, i, a) => a.findIndex(t => (t.time === v.time)) === i).sort((a, b) => a.time - b.time);
          const uniqueVolume = formattedVolume.filter((v, i, a) => a.findIndex(t => (t.time === v.time)) === i).sort((a, b) => a.time - b.time);

          if (isMounted) {
            setChartData(uniqueCandles);
            setVolumeData(uniqueVolume);
            setLoading(false);
          }
        }
      } catch (err) {
        console.error("Failed to fetch MT5 candles", err);
        if (isMounted) setLoading(false);
      }
    };

    fetchCandles();
    // Fast polling for active interval updates
    const interval = setInterval(fetchCandles, timeframe === 'M1' ? 1000 : 3000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [symbol, timeframe]);

  // Render Premium Chart
  useEffect(() => {
    if (!chartContainerRef.current || chartData.length === 0) return;

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { type: 'solid', color: 'transparent' },
        textColor: '#8a8f98',
      },
      grid: {
        vertLines: { color: 'rgba(255, 255, 255, 0.02)', style: 1 },
        horzLines: { color: 'rgba(255, 255, 255, 0.02)', style: 1 },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: {
          width: 1,
          color: 'rgba(255, 255, 255, 0.1)',
          style: 3,
          labelBackgroundColor: '#1e222d',
        },
        horzLine: {
          width: 1,
          color: 'rgba(255, 255, 255, 0.1)',
          style: 3,
          labelBackgroundColor: '#1e222d',
        },
      },
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
        borderColor: 'rgba(255, 255, 255, 0.1)',
      },
      rightPriceScale: {
        borderColor: 'rgba(255, 255, 255, 0.1)',
        autoScale: true,
      },
      width: chartContainerRef.current.clientWidth,
      height: chartContainerRef.current.clientHeight,
    });

    const candlestickSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#089981',
      downColor: '#f23645',
      borderVisible: false,
      wickUpColor: '#089981',
      wickDownColor: '#f23645',
    });
    candlestickSeries.setData(chartData);
    seriesRef.current = candlestickSeries;
    chartRef.current = chart;

    const volumeSeries = chart.addSeries(HistogramSeries, {
      priceFormat: { type: 'volume' },
      priceScaleId: '',
      scaleMargins: {
        top: 0.85, // volume takes bottom 15%
        bottom: 0,
      },
    });
    volumeSeries.setData(volumeData);

    // Crosshair Tooltip Sync
    chart.subscribeCrosshairMove(param => {
      if (!tooltipRef.current) return;
      if (
        param.point === undefined ||
        !param.time ||
        param.point.x < 0 ||
        param.point.x > chartContainerRef.current.clientWidth ||
        param.point.y < 0 ||
        param.point.y > chartContainerRef.current.clientHeight
      ) {
        tooltipRef.current.style.display = 'none';
      } else {
        const data = param.seriesData.get(candlestickSeries);
        const vol = param.seriesData.get(volumeSeries);
        if (data) {
          tooltipRef.current.style.display = 'block';
          tooltipRef.current.innerHTML = `
            <div class="flex gap-3 text-[11px] font-mono leading-relaxed">
              <div><span class="text-white/40">O</span> <span class="text-white/90">${data.open.toFixed(5)}</span></div>
              <div><span class="text-white/40">H</span> <span class="text-[#089981]">${data.high.toFixed(5)}</span></div>
              <div><span class="text-white/40">L</span> <span class="text-[#f23645]">${data.low.toFixed(5)}</span></div>
              <div><span class="text-white/40">C</span> <span class="text-white/90">${data.close.toFixed(5)}</span></div>
              ${vol ? `<div><span class="text-white/40">Vol</span> <span class="text-white/70">${vol.value}</span></div>` : ''}
            </div>
          `;
        }
      }
    });

    const handleResize = () => {
      if (chartContainerRef.current) {
        chart.applyOptions({ 
          width: chartContainerRef.current.clientWidth,
          height: chartContainerRef.current.clientHeight
        });
      }
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
      priceLinesRef.current = [];
    };
  }, [chartData, volumeData, symbol]);

  // Render Overlays (Positions & Decisions)
  useEffect(() => {
    if (!seriesRef.current) return;
    const series = seriesRef.current;

    // Clear old lines
    priceLinesRef.current.forEach(line => series.removePriceLine(line));
    priceLinesRef.current = [];

    // 1. Draw Active Positions
    if (execution?.positions) {
      execution.positions.forEach(pos => {
        if (pos.symbol === symbol || pos.asset === symbol) {
          const isBuy = pos.action === 'BUY' || pos.type === 'BUY';
          const entryColor = isBuy ? '#089981' : '#f23645';
          
          priceLinesRef.current.push(series.createPriceLine({
            price: pos.entry_price || pos.entry,
            color: entryColor,
            lineWidth: 2,
            lineStyle: 0, // Solid
            axisLabelVisible: true,
            title: `${isBuy ? 'LONG' : 'SHORT'} ENTRY`,
          }));

          if (pos.sl && pos.sl > 0) {
            priceLinesRef.current.push(series.createPriceLine({
              price: pos.sl,
              color: '#f23645',
              lineWidth: 1,
              lineStyle: 1, // Dotted
              axisLabelVisible: true,
              title: 'SL',
            }));
          }

          if (pos.tp && pos.tp > 0) {
            priceLinesRef.current.push(series.createPriceLine({
              price: pos.tp,
              color: '#089981',
              lineWidth: 1,
              lineStyle: 1, // Dotted
              axisLabelVisible: true,
              title: 'TP',
            }));
          }
        }
      });
    }

    // 2. Draw AI Decision Edge (if no active position for it)
    if (decision && decision.action !== 'HOLD' && decision.entry) {
      const isBuy = decision.action === 'BUY';
      
      // Order Block Zone (Simplified via Price Lines for visual cue)
      if (decision.orderBlock) {
        priceLinesRef.current.push(series.createPriceLine({
          price: decision.orderBlock.high || decision.entry * 1.001,
          color: 'rgba(59, 130, 246, 0.3)',
          lineWidth: 4,
          lineStyle: 0,
          title: 'OB HIGH',
        }));
        priceLinesRef.current.push(series.createPriceLine({
          price: decision.orderBlock.low || decision.entry * 0.999,
          color: 'rgba(59, 130, 246, 0.3)',
          lineWidth: 4,
          lineStyle: 0,
          title: 'OB LOW',
        }));
      }

      // Projected SL/TP
      if (decision.sl) {
        priceLinesRef.current.push(series.createPriceLine({
          price: decision.sl,
          color: 'rgba(242, 54, 69, 0.6)',
          lineWidth: 1,
          lineStyle: 2, // Dashed
          title: 'AI SL',
        }));
      }
      if (decision.tp) {
        priceLinesRef.current.push(series.createPriceLine({
          price: decision.tp,
          color: 'rgba(8, 153, 129, 0.6)',
          lineWidth: 1,
          lineStyle: 2, // Dashed
          title: 'AI TP',
        }));
      }
    }

  }, [execution, decision, symbol]);

  const priceColor = market.change >= 0 ? 'text-[#089981]' : 'text-[#f23645]';

  return (
    <div className="glass rounded-xl h-full flex flex-col overflow-hidden border border-white/5 relative">
      
      {/* ── Top Header Bar ── */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center px-4 py-2 border-b border-white/5 bg-black/20">
        
        {/* Asset Identity & Live Price */}
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-3">
            <div className="w-6 h-6 rounded-full bg-gradient-to-tr from-blue-500 to-purple-500 flex items-center justify-center font-bold text-[10px] shadow-[0_0_15px_rgba(59,130,246,0.3)]">
              {symbol.substring(0,2)}
            </div>
            <div>
              <div className="text-sm font-bold text-white tracking-wide">{symbol}</div>
            </div>
          </div>
          
          <div className="h-6 w-px bg-white/10 mx-1 hidden md:block"></div>
          
          <div>
            <div className={`text-lg font-mono font-bold tracking-tight ${priceColor}`}>
              {formatPrice(market.price)}
            </div>
            <div className={`text-[10px] font-mono mt-0.5 ${priceColor}`}>
              {market.change >= 0 ? '+' : ''}{(market.change || 0).toFixed(2)}%
            </div>
          </div>
        </div>

        {/* Timeframe Selectors */}
        <div className="flex items-center bg-[#0f111a]/80 p-1 rounded-lg border border-white/5 mt-3 md:mt-0">
          {TIMEFRAMES.map((tf) => (
            <button
              key={tf}
              onClick={() => setTimeframe(tf)}
              className={`px-3 py-1 text-xs font-mono rounded-md transition-all duration-200 ${
                timeframe === tf 
                  ? 'bg-white/10 text-white shadow-sm' 
                  : 'text-white/40 hover:text-white hover:bg-white/5'
              }`}
            >
              {tf}
            </button>
          ))}
        </div>
      </div>

      {/* ── Chart Area ── */}
      <div className="flex-1 w-full relative bg-[#0a0b10]">
        
        {/* Tooltip Overlay */}
        <div 
          ref={tooltipRef}
          className="absolute top-2 left-2 z-20 pointer-events-none"
          style={{ display: 'none' }}
        />
        
        {/* Loading Overlay */}
        {loading && chartData.length === 0 && (
          <div className="absolute inset-0 z-20 flex items-center justify-center bg-[#0a0b10]/90 backdrop-blur-sm">
            <div className="text-xs font-mono text-blue-400 animate-pulse tracking-widest">
              SYNCING {timeframe} MARKET DATA...
            </div>
          </div>
        )}

        {/* Watermark */}
        <div className="absolute inset-0 z-0 flex items-center justify-center pointer-events-none opacity-[0.03] select-none">
          <h1 className="text-[80px] md:text-[120px] font-black tracking-tighter text-white">{symbol}</h1>
        </div>
        
        {/* Chart Canvas */}
        <div className="absolute inset-0 z-10" ref={chartContainerRef} />
      </div>
    </div>
  );
}
