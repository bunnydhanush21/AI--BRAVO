// Freqtrade Visual Dashboard Controller

const API_BASE = window.location.origin;
const charts = {}; // Holds chart configurations for panels 1, 2, 3, and 4
const websockets = {}; // Holds active websocket connections
const stockPollers = {}; // Holds active yfinance polling timers
let activeLayout = "1";

// Chart styling config
const chartOptions = {
    layout: {
        background: { color: '#161e2e' },
        textColor: '#9ca3af',
        fontSize: 11,
        fontFamily: 'Space Grotesk',
    },
    grid: {
        vertLines: { color: 'rgba(255, 255, 255, 0.04)' },
        horzLines: { color: 'rgba(255, 255, 255, 0.04)' },
    },
    crosshair: {
        mode: 1, // Normal crosshair
    },
    timeScale: {
        borderColor: 'rgba(255, 255, 255, 0.08)',
        timeVisible: true,
        secondsVisible: false,
    },
};

// Initialize lightweight charts on DOM load
document.addEventListener("DOMContentLoaded", () => {
    initCharts();
    setupLayoutControls();
    setupIndicatorControls();
    setupSimulator();
    loadTables();
    
    // Refresh tables every 15 seconds
    setInterval(loadTables, 15000);
});

// Initialize chart wrappers
function initCharts() {
    const wrappers = document.querySelectorAll(".chart-wrapper");
    wrappers.forEach(wrapper => {
        const id = wrapper.dataset.chartId;
        const container = document.getElementById(`chart-container-${id}`);
        
        // 1. Create main price chart
        const chart = LightweightCharts.createChart(container, {
            ...chartOptions,
            width: container.clientWidth,
            height: 350
        });

        // Add main candlestick series
        const candleSeries = chart.addCandlestickSeries({
            upColor: '#10b981',
            downColor: '#ef4444',
            borderVisible: false,
            wickUpColor: '#10b981',
            wickDownColor: '#ef4444',
        });

        // Bollinger Bands lines overlay
        const bbUpper = chart.addLineSeries({ color: 'rgba(6, 182, 212, 0.3)', lineWidth: 1, title: 'BB Upper' });
        const bbMiddle = chart.addLineSeries({ color: 'rgba(255, 255, 255, 0.2)', lineWidth: 1, title: 'BB Basis' });
        const bbLower = chart.addLineSeries({ color: 'rgba(6, 182, 212, 0.3)', lineWidth: 1, title: 'BB Lower' });

        // 2. Create independent RSI sub-panel chart
        const rsiContainer = document.getElementById(`rsi-container-${id}`);
        const rsiChart = LightweightCharts.createChart(rsiContainer, {
            ...chartOptions,
            width: rsiContainer.clientWidth,
            height: 120,
            timeScale: { visible: false } // Sync with main chart
        });
        const rsiSeries = rsiChart.addLineSeries({ color: '#f59e0b', lineWidth: 1.5, title: 'RSI (14)' });
        // Add RSI baseline levels
        rsiSeries.createPriceLine({ price: 70, color: 'rgba(239, 68, 68, 0.25)', lineWidth: 1, lineStyle: 2, axisLabelVisible: true });
        rsiSeries.createPriceLine({ price: 30, color: 'rgba(16, 185, 129, 0.25)', lineWidth: 1, lineStyle: 2, axisLabelVisible: true });

        // 3. Create independent MACD sub-panel chart
        const macdContainer = document.getElementById(`macd-container-${id}`);
        const macdChart = LightweightCharts.createChart(macdContainer, {
            ...chartOptions,
            width: macdContainer.clientWidth,
            height: 120,
            timeScale: { visible: false }
        });
        const macdSeries = macdChart.addLineSeries({ color: '#06b6d4', lineWidth: 1.5, title: 'MACD' });
        const macdSignalSeries = macdChart.addLineSeries({ color: '#f43f5e', lineWidth: 1.5, title: 'Signal' });
        const macdHistSeries = macdChart.addHistogramSeries({
            color: '#22c55e',
            base: 0
        });

        // Store configuration references
        charts[id] = {
            chart,
            candleSeries,
            bb: { upper: bbUpper, middle: bbMiddle, lower: bbLower },
            rsi: { chart: rsiChart, series: rsiSeries },
            macd: { chart: macdChart, series: macdSeries, signal: macdSignalSeries, hist: macdHistSeries },
            fvgLines: [],
            priceLines: []
        };

        // Sync timescales between main chart, RSI, and MACD
        chart.timeScale().subscribeVisibleLogicalRangeChange(range => {
            rsiChart.timeScale().setVisibleLogicalRange(range);
            macdChart.timeScale().setVisibleLogicalRange(range);
        });

        // Listen for user configurations on change
        const symbolInput = document.getElementById(`symbol-${id}`);
        const timeframeSelect = document.getElementById(`tf-${id}`);

        symbolInput.addEventListener("change", () => loadChartData(id));
        timeframeSelect.addEventListener("change", () => loadChartData(id));

        // Initial fetch
        loadChartData(id);
    });

    // Resize charts on window resize
    window.addEventListener("resize", resizeAllCharts);
}

// Fetch candles, indicators, signals, and trades for a specific panel
async function loadChartData(id) {
    const symbolInput = document.getElementById(`symbol-${id}`);
    const timeframeSelect = document.getElementById(`tf-${id}`);
    
    let symbol = symbolInput.value.toUpperCase();
    const timeframe = timeframeSelect.value;
    
    // Normalise slash inside crypto symbol inputs
    if (symbol.includes("USDT") && !symbol.includes("/")) {
        symbol = symbol.replace("USDT", "/USDT");
        symbolInput.value = symbol;
    }

    const chartConfig = charts[id];
    if (!chartConfig) return;

    try {
        // 1. Fetch Candle history
        const res = await fetch(`${API_BASE}/api/candles?symbol=${encodeURIComponent(symbol)}&timeframe=${timeframe}`);
        if (!res.ok) throw new Error(await res.text());
        const candles = await res.json();
        
        if (!candles || candles.length === 0) return;
        
        chartConfig.candleSeries.setData(candles);
        chartConfig.chart.timeScale().fitContent();

        // 2. Fetch technical indicators & markings
        const indRes = await fetch(`${API_BASE}/api/indicators?symbol=${encodeURIComponent(symbol)}&timeframe=${timeframe}`);
        const indicators = indRes.ok ? await indRes.json() : {};

        // Draw Bollinger Bands if enabled
        if (indicators.bollinger && document.getElementById("toggle-bb").checked) {
            const upper = indicators.bollinger.map(d => ({ time: d.time, value: d.upper }));
            const middle = indicators.bollinger.map(d => ({ time: d.time, value: d.middle }));
            const lower = indicators.bollinger.map(d => ({ time: d.time, value: d.lower }));
            chartConfig.bb.upper.setData(upper);
            chartConfig.bb.middle.setData(middle);
            chartConfig.bb.lower.setData(lower);
        } else {
            chartConfig.bb.upper.setData([]);
            chartConfig.bb.middle.setData([]);
            chartConfig.bb.lower.setData([]);
        }

        // Draw RSI
        if (indicators.rsi && document.getElementById("toggle-rsi").checked) {
            chartConfig.rsi.series.setData(indicators.rsi);
        } else {
            chartConfig.rsi.series.setData([]);
        }

        // Draw MACD
        if (indicators.macd && document.getElementById("toggle-macd").checked) {
            const macdLine = indicators.macd.map(d => ({ time: d.time, value: d.macd }));
            const signalLine = indicators.macd.map(d => ({ time: d.time, value: d.signal }));
            const histLine = indicators.macd.map(d => {
                let color = 'rgba(16, 185, 129, 0.4)'; // green
                if (d.histogram < 0) color = 'rgba(239, 68, 68, 0.4)'; // red
                return { time: d.time, value: d.histogram, color };
            });
            chartConfig.macd.series.setData(macdLine);
            chartConfig.macd.signal.setData(signalLine);
            chartConfig.macd.hist.setData(histLine);
        } else {
            chartConfig.macd.series.setData([]);
            chartConfig.macd.signal.setData([]);
            chartConfig.macd.hist.setData([]);
        }

        // Clear previous FVG markings
        chartConfig.priceLines.forEach(l => chartConfig.candleSeries.removePriceLine(l));
        chartConfig.priceLines = [];

        // Draw Fair Value Gaps (FVG)
        const activeMarkers = [];
        
        if (indicators.fvg && document.getElementById("toggle-fvg").checked) {
            indicators.fvg.forEach((fvg, idx) => {
                // Find matching candle timestamp
                const candleTime = fvg.time;
                activeMarkers.push({
                    time: candleTime,
                    position: fvg.type === "bullish" ? "belowBar" : "aboveBar",
                    color: fvg.type === "bullish" ? "#10b981" : "#ef4444",
                    shape: "square",
                    text: `FVG: ${fvg.type.toUpperCase()}`
                });
                
                // Draw horizontal support/resistance levels representing FVG top and bottom boundaries
                if (idx === indicators.fvg.length - 1) { // Only draw lines for the most recent FVG to avoid clutter
                    const lineTop = chartConfig.candleSeries.createPriceLine({
                        price: fvg.top,
                        color: fvg.type === "bullish" ? "#10b981" : "#ef4444",
                        lineWidth: 1.5,
                        lineStyle: 1, // Solid
                        axisLabelVisible: true,
                        title: `${fvg.type.toUpperCase()} FVG Top`
                    });
                    const lineBottom = chartConfig.candleSeries.createPriceLine({
                        price: fvg.bottom,
                        color: fvg.type === "bullish" ? "#10b981" : "#ef4444",
                        lineWidth: 1.5,
                        lineStyle: 1,
                        axisLabelVisible: true,
                        title: `${fvg.type.toUpperCase()} FVG Bottom`
                    });
                    chartConfig.priceLines.push(lineTop, lineBottom);
                }
            });
        }

        // 3. Query Trades and Overlay markers
        if (document.getElementById("toggle-trades").checked) {
            const tradesRes = await fetch(`${API_BASE}/api/trades`);
            if (tradesRes.ok) {
                const trades = await tradesRes.json();
                trades.forEach(trade => {
                    if (trade.pair.toUpperCase() === symbol) {
                        // Plot Open Trade Marker
                        if (trade.open_timestamp) {
                            activeMarkers.push({
                                time: trade.open_timestamp,
                                position: 'belowBar',
                                color: '#10b981',
                                shape: 'arrowUp',
                                text: `BUY: $${trade.open_rate.toFixed(2)} [Trade #${trade.id}]`
                            });
                        }
                        // Plot Close Trade Marker
                        if (!trade.is_open && trade.close_timestamp) {
                            activeMarkers.push({
                                time: trade.close_timestamp,
                                position: 'aboveBar',
                                color: '#ef4444',
                                shape: 'arrowDown',
                                text: `EXIT: $${trade.close_rate.toFixed(2)} [${trade.exit_reason}]`
                            });
                        }
                    }
                });
            }
        }

        // 4. Query parsed Telegram signals and Overlay markers
        if (document.getElementById("toggle-signals").checked) {
            const signalsRes = await fetch(`${API_BASE}/api/signals`);
            if (signalsRes.ok) {
                const signals = await signalsRes.json();
                signals.forEach(sig => {
                    if (sig.symbol.toUpperCase() === symbol && sig.timestamp_unix) {
                        activeMarkers.push({
                            time: sig.timestamp_unix,
                            position: 'inBar',
                            color: '#3b82f6', // Bright Neon blue for Telegram signal
                            shape: 'circle',
                            text: `TG ${sig.action}: $${sig.price.toFixed(2)}`
                        });
                    }
                });
            }
        }

        // Apply sorted markers to candlestick series
        activeMarkers.sort((a, b) => a.time - b.time);
        chartConfig.candleSeries.setMarkers(activeMarkers);

        // 5. Setup Live Feeds (WebSocket for Crypto / Poller for Stocks)
        setupLiveFeed(id, symbol, timeframe);

    } catch (e) {
        console.error("Error loading chart data:", e);
    }
}

// Orchestrate real-time price feed
function setupLiveFeed(id, symbol, timeframe) {
    // Clear any previous live connections for this panel
    if (websockets[id]) {
        websockets[id].close();
        delete websockets[id];
    }
    if (stockPollers[id]) {
        clearInterval(stockPollers[id]);
        delete stockPollers[id];
    }

    const chartConfig = charts[id];
    if (!chartConfig) return;

    // Crypto: Use public Binance WebSocket
    if (symbol.includes("/")) {
        const binanceTicker = symbol.replace("/", "").replace(":", "").toLowerCase();
        // timeframe mapping: 1m -> 1m, 1h -> 1h, 1d -> 1d
        const wsUrl = `wss://stream.binance.com:9443/ws/${binanceTicker}@kline_${timeframe}`;
        
        console.log(`Connecting Chart ${id} to Binance WebSocket: ${wsUrl}`);
        const ws = new WebSocket(wsUrl);
        websockets[id] = ws;

        ws.onmessage = (event) => {
            const msg = JSON.parse(event.data);
            const k = msg.k;
            if (k) {
                chartConfig.candleSeries.update({
                    time: Math.floor(k.t / 1000), // ms to seconds
                    open: parseFloat(k.o),
                    high: parseFloat(k.h),
                    low: parseFloat(k.l),
                    close: parseFloat(k.c)
                });
            }
        };

        ws.onerror = (e) => console.error("WebSocket Error:", e);
    } 
    // Stocks: Use polling bridge to Yahoo Finance API (every 10 seconds)
    else {
        console.log(`Setting up Yahoo Finance live price poll for ${symbol} on Chart ${id}`);
        stockPollers[id] = setInterval(async () => {
            try {
                const res = await fetch(`${API_BASE}/api/candles?symbol=${encodeURIComponent(symbol)}&timeframe=${timeframe}&limit=5`);
                if (res.ok) {
                    const candles = await res.json();
                    if (candles && candles.length > 0) {
                        const lastCandle = candles[candles.length - 1];
                        chartConfig.candleSeries.update(lastCandle);
                    }
                }
            } catch (e) {
                console.error("Error polling stock live data:", e);
            }
        }, 10000);
    }
}

// Adjust sizes of all canvas containers
function resizeAllCharts() {
    Object.keys(charts).forEach(id => {
        const wrapper = document.getElementById(`wrapper-chart-${id}`);
        const container = document.getElementById(`chart-container-${id}`);
        const rsiContainer = document.getElementById(`rsi-container-${id}`);
        const macdContainer = document.getElementById(`macd-container-${id}`);
        
        if (wrapper && wrapper.classList.contains("active")) {
            const w = container.clientWidth;
            charts[id].chart.resize(w, 350);
            charts[id].rsi.chart.resize(w, 120);
            charts[id].macd.chart.resize(w, 120);
        }
    });
}

// Layout configuration switches
function setupLayoutControls() {
    const btns = document.querySelectorAll(".layout-btn");
    const grid = document.getElementById("charts-grid");

    btns.forEach(btn => {
        btn.addEventListener("click", () => {
            btns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            
            const layout = btn.dataset.layout;
            activeLayout = layout;
            
            // Update CSS Grid Layout
            grid.className = `charts-container layout-${layout}`;
            
            // Show/Hide active chart wrappers
            const wrappers = document.querySelectorAll(".chart-wrapper");
            wrappers.forEach(wrapper => {
                const id = parseInt(wrapper.dataset.chartId);
                if (layout === "1" && id === 1) {
                    wrapper.classList.add("active");
                } else if (layout === "2" && id <= 2) {
                    wrapper.classList.add("active");
                } else if (layout === "4") {
                    wrapper.classList.add("active");
                } else {
                    wrapper.classList.remove("active");
                }
            });
            
            // Force redraw/realign to new panel widths
            setTimeout(resizeAllCharts, 100);
        });
    });
}

// Handle indicator checkboxes toggles
function setupIndicatorControls() {
    const rsiBox = document.getElementById("toggle-rsi");
    const macdBox = document.getElementById("toggle-macd");
    
    const checkboxes = [
        document.getElementById("toggle-bb"),
        rsiBox,
        macdBox,
        document.getElementById("toggle-volume-profile"),
        document.getElementById("toggle-fvg"),
        document.getElementById("toggle-trades"),
        document.getElementById("toggle-signals")
    ];

    checkboxes.forEach(box => {
        box.addEventListener("change", () => {
            // Adjust height of sub-panels
            Object.keys(charts).forEach(id => {
                const rsiContainer = document.getElementById(`rsi-container-${id}`);
                const macdContainer = document.getElementById(`macd-container-${id}`);

                if (rsiBox.checked) {
                    rsiContainer.classList.add("active");
                } else {
                    rsiContainer.classList.remove("active");
                }

                if (macdBox.checked) {
                    macdContainer.classList.add("active");
                } else {
                    macdContainer.classList.remove("active");
                }
                
                // Refresh data to apply toggled indicator curves
                loadChartData(id);
            });
            setTimeout(resizeAllCharts, 150);
        });
    });
}

// Setup parsed Telegram signal mock simulator
function setupSimulator() {
    const btn = document.getElementById("btn-send-signal");
    
    btn.addEventListener("click", async () => {
        const symbol = document.getElementById("sim-symbol").value;
        const action = document.getElementById("sim-action").value;
        const price = parseFloat(document.getElementById("sim-price").value);
        
        if (isNaN(price) || price <= 0) {
            alert("Please enter a valid signal price to trigger.");
            return;
        }

        const signalBody = {
            symbol: symbol,
            action: action,
            price: price,
            raw_message: `SIMULATED: parsed Telegram recommendation to ${action} ${symbol} at $${price}.`
        };

        try {
            const res = await fetch(`${API_BASE}/api/signals`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(signalBody)
            });
            
            if (res.ok) {
                alert("Telegram signal recorded! Chart overlays will refresh.");
                // Reload active charts and log tables
                Object.keys(charts).forEach(id => loadChartData(id));
                loadTables();
            } else {
                alert("Failed to send simulated signal.");
            }
        } catch (e) {
            console.error("Signal simulator error:", e);
        }
    });
}

// Load bottom data tables (positions, trades, signals)
async function loadTables() {
    // Tab switching listener
    const tabs = document.querySelectorAll(".tab-btn");
    tabs.forEach(tab => {
        tab.onclick = () => {
            tabs.forEach(t => t.classList.remove("active"));
            tab.classList.add("active");
            
            const contents = document.querySelectorAll(".tab-content");
            contents.forEach(c => c.classList.remove("active"));
            
            document.getElementById(`tab-${tab.dataset.tab}`).classList.add("active");
        };
    });

    try {
        // 1. Fetch trades
        const tradesRes = await fetch(`${API_BASE}/api/trades`);
        if (tradesRes.ok) {
            const trades = await tradesRes.json();
            
            const activePosBody = document.getElementById("active-positions-rows");
            const historyBody = document.getElementById("trade-history-rows");
            
            let posHtml = "";
            let histHtml = "";
            
            trades.forEach(t => {
                const profitPct = t.close_rate ? ((t.close_rate - t.open_rate) / t.open_rate * 100) : 0;
                const profitClass = profitPct >= 0 ? "text-green" : "text-red";
                
                if (t.is_open) {
                    posHtml += `
                        <tr>
                            <td>${t.id}</td>
                            <td>${t.pair}</td>
                            <td>${t.open_date}</td>
                            <td>${t.strategy || 'N/A'}</td>
                            <td>$${t.open_rate.toFixed(4)}</td>
                            <td>$${t.open_rate.toFixed(4)} (Live)</td>
                            <td class="text-green">0.00%</td>
                            <td>${t.enter_tag || 'N/A'}</td>
                        </tr>
                    `;
                } else {
                    histHtml += `
                        <tr>
                            <td>${t.id}</td>
                            <td>${t.pair}</td>
                            <td>${t.open_date}</td>
                            <td>${t.close_date}</td>
                            <td>${t.strategy || 'N/A'}</td>
                            <td>$${t.open_rate.toFixed(4)}</td>
                            <td>$${t.close_rate.toFixed(4)}</td>
                            <td class="${profitClass}">${profitPct.toFixed(2)}%</td>
                            <td>${t.exit_reason || 'N/A'}</td>
                        </tr>
                    `;
                }
            });

            activePosBody.innerHTML = posHtml || `<tr><td colspan="8" class="text-center">No active open positions.</td></tr>`;
            historyBody.innerHTML = histHtml || `<tr><td colspan="9" class="text-center">No trade history recorded.</td></tr>`;
        }

        // 2. Fetch Telegram signals
        const sigRes = await fetch(`${API_BASE}/api/signals`);
        if (sigRes.ok) {
            const signals = await sigRes.json();
            const signalBody = document.getElementById("telegram-signals-rows");
            
            let sigHtml = "";
            signals.forEach(s => {
                const actionClass = s.action.upper === "BUY" || s.action === "BUY" ? "text-green" : "text-red";
                sigHtml += `
                    <tr>
                        <td>${s.timestamp}</td>
                        <td>${s.symbol}</td>
                        <td class="${actionClass}">${s.action}</td>
                        <td>$${s.price.toFixed(4)}</td>
                        <td>${s.raw_message}</td>
                    </tr>
                `;
            });
            
            signalBody.innerHTML = sigHtml || `<tr><td colspan="5" class="text-center">No Telegram signals received yet.</td></tr>`;
        }

    } catch (e) {
        console.error("Error loading data tables:", e);
    }
}
