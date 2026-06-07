use pyo3::prelude::*;
use std::sync::Arc;
use tokio::sync::Mutex;
use std::time::{SystemTime, UNIX_EPOCH};
use hmac::{Hmac, Mac};
use sha2::Sha256;
use hex;
use reqwest::Client;
use serde_json::{Value, json};
use tokio_tungstenite::{connect_async, tungstenite::protocol::Message};
use futures_util::{StreamExt, SinkExt};

type HmacSha256 = Hmac<Sha256>;

#[pyclass]
pub struct BybitClient {
    api_key: String,
    api_secret: String,
    testnet: bool,
    rest_client: Client,
    pub price_cache: Arc<Mutex<std::collections::HashMap<String, f64>>>,
}

#[pymethods]
impl BybitClient {
    #[new]
    pub fn new(api_key: String, api_secret: String, testnet: bool) -> Self {
        Self {
            api_key,
            api_secret,
            testnet,
            rest_client: Client::new(),
            price_cache: Arc::new(Mutex::new(std::collections::HashMap::new())),
        }
    }

    /// Connect to Bybit WebSocket for live tick data
    pub fn start_websocket(&self, symbols: Vec<String>) -> PyResult<()> {
        let price_cache = Arc::clone(&self.price_cache);
        let testnet = self.testnet;
        
        // Use tokio runtime to spawn the async websocket task
        std::thread::spawn(move || {
            let rt = tokio::runtime::Runtime::new().unwrap();
            rt.block_on(async {
                let ws_url = if testnet {
                    "wss://stream-testnet.bybit.com/v5/public/linear"
                } else {
                    "wss://stream.bybit.com/v5/public/linear"
                };

                let (ws_stream, _) = connect_async(ws_url).await.expect("Failed to connect to Bybit WebSocket");
                let (mut write, mut read) = ws_stream.split();

                // Subscribe to tickers
                let args: Vec<String> = symbols.iter().map(|s| format!("tickers.{}", s)).collect();
                let sub_msg = json!({
                    "op": "subscribe",
                    "args": args
                });
                
                write.send(Message::Text(sub_msg.to_string())).await.unwrap();

                while let Some(msg) = read.next().await {
                    if let Ok(Message::Text(text)) = msg {
                        if let Ok(v) = serde_json::from_str::<Value>(&text) {
                            if v["topic"].as_str().unwrap_or("").starts_with("tickers") {
                                if let Some(data) = v["data"].as_object() {
                                    if let Some(symbol) = data.get("symbol").and_then(|s| s.as_str()) {
                                        if let Some(price_str) = data.get("lastPrice").and_then(|p| p.as_str()) {
                                            if let Ok(price) = price_str.parse::<f64>() {
                                                let mut cache = price_cache.lock().await;
                                                cache.insert(symbol.to_string(), price);
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            });
        });

        Ok(())
    }

    /// Retrieve latest cached price
    pub fn get_latest_price(&self, symbol: String) -> PyResult<Option<f64>> {
        // Since we are calling this from Python, we do a blocking lock
        let rt = tokio::runtime::Runtime::new().unwrap();
        let cache = rt.block_on(self.price_cache.lock());
        Ok(cache.get(&symbol).copied())
    }

    /// Place a market order using Bybit V5 REST API
    pub fn place_market_order(&self, symbol: String, side: String, qty: f64, sl: Option<f64>, tp: Option<f64>) -> PyResult<String> {
        let base_url = if self.testnet {
            "https://api-testnet.bybit.com"
        } else {
            "https://api.bybit.com"
        };
        let endpoint = "/v5/order/create";
        
        let timestamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_millis()
            .to_string();
        
        let recv_window = "5000";

        let mut payload_map = serde_json::Map::new();
        payload_map.insert("category".to_string(), json!("linear"));
        payload_map.insert("symbol".to_string(), json!(symbol));
        payload_map.insert("side".to_string(), json!(side));
        payload_map.insert("orderType".to_string(), json!("Market"));
        payload_map.insert("qty".to_string(), json!(qty.to_string()));

        if let Some(stop_loss) = sl {
            if stop_loss > 0.0 {
                payload_map.insert("stopLoss".to_string(), json!(stop_loss.to_string()));
            }
        }
        
        if let Some(take_profit) = tp {
            if take_profit > 0.0 {
                payload_map.insert("takeProfit".to_string(), json!(take_profit.to_string()));
            }
        }

        let payload = Value::Object(payload_map);

        let payload_str = payload.to_string();

        let signature_payload = format!("{}{}{}{}", timestamp, self.api_key, recv_window, payload_str);
        
        let mut mac = HmacSha256::new_from_slice(self.api_secret.as_bytes()).unwrap();
        mac.update(signature_payload.as_bytes());
        let signature = hex::encode(mac.finalize().into_bytes());

        let client = self.rest_client.clone();
        let api_key = self.api_key.clone();

        // Blocking call to execute HTTP request from Python synchronous thread
        let rt = tokio::runtime::Runtime::new().unwrap();
        let result = rt.block_on(async {
            let res = client.post(format!("{}{}", base_url, endpoint))
                .header("X-BAPI-API-KEY", api_key)
                .header("X-BAPI-SIGN", signature)
                .header("X-BAPI-TIMESTAMP", timestamp)
                .header("X-BAPI-RECV-WINDOW", recv_window)
                .header("Content-Type", "application/json")
                .body(payload_str)
                .send()
                .await;
            
            match res {
                Ok(r) => r.text().await.unwrap_or_else(|_| "Failed to read response".to_string()),
                Err(e) => format!("HTTP Error: {}", e)
            }
        });

        Ok(result)
    }
}
