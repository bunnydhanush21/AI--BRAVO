//+------------------------------------------------------------------+
//|                                     AI_Bravo_Mac_Bridge.mq5     |
//|                                  Copyright 2026, AI Bravo Team  |
//|                                             https://aibravo.ai  |
//+------------------------------------------------------------------+
#property copyright "AI Bravo Team"
#property link      "https://aibravo.ai"
#property version   "2.00"
#property strict

//--- Input parameters
input string ServerUrl       = "http://localhost:8080/update";
input int    PollIntervalMS  = 500;
input int    CandleCount     = 120;   // How many M5 bars to send on each tick

//+------------------------------------------------------------------+
//| Initialization                                                    |
//+------------------------------------------------------------------+
int OnInit()
{
   EventSetMillisecondTimer(PollIntervalMS);
   Print("🚀 AI Bravo Mac Bridge v2.00 started. Server: ", ServerUrl);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   Print("⏹ AI Bravo Mac Bridge stopped. Reason: ", reason);
}

void OnTimer()
{
   SendUpdate();
}

//+------------------------------------------------------------------+
//| Build full JSON payload and send to Python                       |
//+------------------------------------------------------------------+
void SendUpdate()
{
   char   data[], result[];
   string result_headers;

   // ── 1. Account ──────────────────────────────────────────────────
   string json = "{";
   json += "\"account\":{";
   json += "\"balance\":"  + DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2) + ",";
   json += "\"equity\":"   + DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY),  2) + ",";
   json += "\"margin\":"   + DoubleToString(AccountInfoDouble(ACCOUNT_MARGIN),  2) + ",";
   json += "\"freemargin\":" + DoubleToString(AccountInfoDouble(ACCOUNT_FREEMARGIN), 2) + ",";
   json += "\"currency\":\"" + AccountInfoString(ACCOUNT_CURRENCY) + "\",";
   json += "\"name\":\""     + AccountInfoString(ACCOUNT_NAME)     + "\",";
   json += "\"server\":\""   + AccountInfoString(ACCOUNT_SERVER)   + "\"";
   json += "},";

   // ── 2. Open Positions ────────────────────────────────────────────
   json += "\"positions\":[";
   for(int i = 0; i < PositionsTotal(); i++)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      if(i > 0) json += ",";
      json += "{";
      json += "\"ticket\":"  + IntegerToString(ticket) + ",";
      json += "\"symbol\":\"" + PositionGetString(POSITION_SYMBOL)            + "\",";
      json += "\"volume\":"  + DoubleToString(PositionGetDouble(POSITION_VOLUME),  2) + ",";
      json += "\"profit\":"  + DoubleToString(PositionGetDouble(POSITION_PROFIT),  2) + ",";
      json += "\"swap\":"    + DoubleToString(PositionGetDouble(POSITION_SWAP),    2) + ",";
      json += "\"open_price\":" + DoubleToString(PositionGetDouble(POSITION_PRICE_OPEN), 5) + ",";
      json += "\"sl\":"      + DoubleToString(PositionGetDouble(POSITION_SL),     5) + ",";
      json += "\"tp\":"      + DoubleToString(PositionGetDouble(POSITION_TP),     5) + ",";
      json += "\"type\":"    + IntegerToString(PositionGetInteger(POSITION_TYPE));
      json += "}";
   }
   json += "],";

   // ── 3. Last-tick prices for all open symbols ─────────────────────
   json += "\"ticks\":[";
   bool first_tick = true;
   for(int i = 0; i < PositionsTotal(); i++)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      string sym = PositionGetString(POSITION_SYMBOL);
      MqlTick last_tick;
      if(!SymbolInfoTick(sym, last_tick)) continue;
      if(!first_tick) json += ",";
      first_tick = false;
      json += "{";
      json += "\"symbol\":\"" + sym + "\",";
      json += "\"bid\":"  + DoubleToString(last_tick.bid, 5) + ",";
      json += "\"ask\":"  + DoubleToString(last_tick.ask, 5);
      json += "}";
   }
   json += "],";

   // ── 4. M5 Candle history for watched symbols ──────────────────────
   // Collect unique symbols from open positions
   string symbols[];
   int    sym_count = 0;
   for(int i = 0; i < PositionsTotal(); i++)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      string sym = PositionGetString(POSITION_SYMBOL);
      bool found = false;
      for(int j = 0; j < sym_count; j++)
         if(symbols[j] == sym) { found = true; break; }
      if(!found)
      {
         ArrayResize(symbols, sym_count + 1);
         symbols[sym_count++] = sym;
      }
   }

   json += "\"candles\":{";
   for(int s = 0; s < sym_count; s++)
   {
      string sym = symbols[s];
      MqlRates rates[];
      int copied = CopyRates(sym, PERIOD_M5, 0, CandleCount, rates);
      if(copied <= 0) continue;
      if(s > 0) json += ",";
      json += "\"" + sym + "\":[";
      for(int k = 0; k < copied; k++)
      {
         if(k > 0) json += ",";
         json += "{";
         json += "\"t\":"  + IntegerToString(rates[k].time)  + ",";
         json += "\"o\":"  + DoubleToString(rates[k].open,  5) + ",";
         json += "\"h\":"  + DoubleToString(rates[k].high,  5) + ",";
         json += "\"l\":"  + DoubleToString(rates[k].low,   5) + ",";
         json += "\"c\":"  + DoubleToString(rates[k].close, 5) + ",";
         json += "\"v\":"  + IntegerToString(rates[k].tick_volume);
         json += "}";
      }
      json += "]";
   }
   json += "}";   // end candles

   json += "}";   // end root

   // ── 5. POST to Python ─────────────────────────────────────────────
   StringToCharArray(json, data, 0, WHOLE_ARRAY, CP_UTF8);
   ResetLastError();
   int res = WebRequest("POST", ServerUrl, NULL, 2000, data, result, result_headers);

   if(res == -1)
   {
      int err = GetLastError();
      Print("❌ Bridge Error: WebRequest failed. Code=", err);
      if(err == 4060)
         Print("👉 Tip: Add 'http://localhost' to 'Allow WebRequest' in MT5 Options > Expert Advisors");
      return;
   }

   // ── 6. Parse and execute orders ───────────────────────────────────
   string response = CharArrayToString(result, 0, WHOLE_ARRAY, CP_UTF8);
   if(StringFind(response, "\"orders\":[") != -1 && StringFind(response, "\"orders\":[]") == -1)
      ExecuteOrders(response);
}

//+------------------------------------------------------------------+
//| Execute orders received from Python                              |
//+------------------------------------------------------------------+
void ExecuteOrders(string json_resp)
{
   // Find the orders array
   int arr_start = StringFind(json_resp, "\"orders\":[");
   if(arr_start == -1) return;
   arr_start += StringLen("\"orders\":[");
   int arr_end = StringFind(json_resp, "]", arr_start);
   if(arr_end == -1) return;

   string orders_str = StringSubstr(json_resp, arr_start, arr_end - arr_start);

   // Split by top-level "{" ... "}" objects
   int pos = 0;
   while(pos < StringLen(orders_str))
   {
      int obj_start = StringFind(orders_str, "{", pos);
      if(obj_start == -1) break;
      int obj_end = StringFind(orders_str, "}", obj_start);
      if(obj_end == -1) break;
      string obj = StringSubstr(orders_str, obj_start, obj_end - obj_start + 1);
      pos = obj_end + 1;

      string action = GetJsonString(obj, "action");
      string sym    = GetJsonString(obj, "symbol");
      double vol    = StringToDouble(GetJsonString(obj, "volume"));
      double sl     = StringToDouble(GetJsonString(obj, "sl"));
      double tp     = StringToDouble(GetJsonString(obj, "tp"));

      if(action == "BUY")       TradeBuy (sym, vol, sl, tp);
      else if(action == "SELL") TradeSell(sym, vol, sl, tp);
      else if(action == "CLOSE_ALL") TradeCloseAll();
      else if(action == "CANCEL_ALL") CancelAllPending();
   }
}

//+------------------------------------------------------------------+
//| JSON string value extractor                                      |
//+------------------------------------------------------------------+
string GetJsonString(string json, string key)
{
   // Tries "key":"value"  and  "key":123 (numeric)
   string search = "\"" + key + "\":\"";
   int start = StringFind(json, search);
   if(start != -1)
   {
      start += StringLen(search);
      int end = StringFind(json, "\"", start);
      return StringSubstr(json, start, end - start);
   }
   // Numeric value
   search = "\"" + key + "\":";
   start  = StringFind(json, search);
   if(start == -1) return "";
   start += StringLen(search);
   // Read until , or }
   string val = "";
   for(int i = start; i < StringLen(json); i++)
   {
      string ch = StringSubstr(json, i, 1);
      if(ch == "," || ch == "}") break;
      val += ch;
   }
   return val;
}

//+------------------------------------------------------------------+
//| Order helpers                                                    |
//+------------------------------------------------------------------+
void TradeBuy(string sym, double vol, double sl, double tp)
{
   if(sym == "" || vol <= 0) { Print("❌ BUY: invalid params"); return; }
   MqlTradeRequest req = {0};
   MqlTradeResult  res = {0};
   req.action    = TRADE_ACTION_DEAL;
   req.symbol    = sym;
   req.volume    = vol;
   req.type      = ORDER_TYPE_BUY;
   req.price     = SymbolInfoDouble(sym, SYMBOL_ASK);
   req.sl        = sl;
   req.tp        = tp;
   req.magic     = 234000;
   req.deviation = 10;
   req.comment   = "AI Bravo";
   if(!OrderSend(req, res))
      Print("❌ BUY failed: ", res.comment, " retcode=", res.retcode);
   else
      Print("✅ BUY ", sym, " vol=", vol, " sl=", sl, " tp=", tp, " ticket=", res.order);
}

void TradeSell(string sym, double vol, double sl, double tp)
{
   if(sym == "" || vol <= 0) { Print("❌ SELL: invalid params"); return; }
   MqlTradeRequest req = {0};
   MqlTradeResult  res = {0};
   req.action    = TRADE_ACTION_DEAL;
   req.symbol    = sym;
   req.volume    = vol;
   req.type      = ORDER_TYPE_SELL;
   req.price     = SymbolInfoDouble(sym, SYMBOL_BID);
   req.sl        = sl;
   req.tp        = tp;
   req.magic     = 234000;
   req.deviation = 10;
   req.comment   = "AI Bravo";
   if(!OrderSend(req, res))
      Print("❌ SELL failed: ", res.comment, " retcode=", res.retcode);
   else
      Print("✅ SELL ", sym, " vol=", vol, " sl=", sl, " tp=", tp, " ticket=", res.order);
}

void TradeCloseAll()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket)) continue;
      MqlTradeRequest req = {0};
      MqlTradeResult  res = {0};
      req.action   = TRADE_ACTION_DEAL;
      req.position = ticket;
      req.symbol   = PositionGetString(POSITION_SYMBOL);
      req.volume   = PositionGetDouble(POSITION_VOLUME);
      req.type     = (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY)
                     ? ORDER_TYPE_SELL : ORDER_TYPE_BUY;
      req.price    = (req.type == ORDER_TYPE_BUY)
                     ? SymbolInfoDouble(req.symbol, SYMBOL_ASK)
                     : SymbolInfoDouble(req.symbol, SYMBOL_BID);
      req.deviation = 10;
      req.comment   = "AI Bravo CloseAll";
      if(!OrderSend(req, res))
         Print("❌ Close failed ticket=", ticket, " retcode=", res.retcode);
   }
   Print("🚨 CLOSE ALL executed.");
}

void CancelAllPending()
{
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      ulong ticket = OrderGetTicket(i);
      MqlTradeRequest req = {0};
      MqlTradeResult  res = {0};
      req.action = TRADE_ACTION_REMOVE;
      req.order  = ticket;
      OrderSend(req, res);
   }
   Print("🗑 All pending orders cancelled.");
}
