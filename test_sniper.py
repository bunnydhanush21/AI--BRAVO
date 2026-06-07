import logging
from datetime import datetime, timezone, timedelta
from ai_layer.gold_sniper import GoldSniper
from infrastructure.database.trade_dna import TradeDNADatabase

logging.basicConfig(level=logging.DEBUG)

def verify_sniper():
    print("--- Verifying Gold Sniper Logic ---")
    sniper = GoldSniper()
    
    # Simulate an optimal London/NY overlap
    # We monkey-patch the time for the test
    optimal_time = datetime(2024, 1, 1, 14, 0, 0, tzinfo=timezone.utc)
    
    # We temporarily override the liquidity evaluate to pass the optimal time
    original_eval = sniper.liquidity_specialist.evaluate
    sniper.liquidity_specialist.evaluate = lambda: original_eval(current_time=optimal_time)
    
    market_data = {
        "current_spread_pips": 0.5, # Excellent
        "current_atr_pips": 35.0, # Excellent
        "trend_score": 90.0 # Excellent
    }
    
    result = sniper.evaluate_opportunity(market_data)
    print(f"Result (Optimal): {result['decision']}, Confidence: {result['confidence_score']}%")
    assert result['decision'] == 'EXECUTE_20_PIP_STRIKE', "Failed to execute on perfect conditions"
    
    # Simulate terrible conditions
    terrible_time = datetime(2024, 1, 1, 23, 0, 0, tzinfo=timezone.utc) # Asian session dead zone
    sniper.liquidity_specialist.evaluate = lambda: original_eval(current_time=terrible_time)
    
    bad_data = {
        "current_spread_pips": 3.0, # Bad
        "current_atr_pips": 10.0, # Bad
        "trend_score": 40.0 # Weak
    }
    
    bad_result = sniper.evaluate_opportunity(bad_data)
    print(f"Result (Terrible): {bad_result['decision']}, Confidence: {bad_result['confidence_score']}%")
    assert bad_result['decision'] == 'WAIT', "Executed on bad conditions!"

    print("\n--- Verifying Trade DNA Logging ---")
    db = TradeDNADatabase(db_path="data/test_trade_dna.sqlite")
    
    db.log_entry(
        ticket_id="TEST-123",
        asset="XAUUSD",
        direction="BUY",
        regime="TREND_EXPANSION",
        context={"market": "optimal"},
        scores={"trend": 90.0},
        exposure=1.0,
        sl=2000.0,
        tp=2002.0,
        entry_price=2001.0,
        tags=["LONDON_NY_OVERLAP"],
        confidence=result["confidence_score"],
        session_quality="Optimal",
        reasoning=result["reasoning"]
    )
    
    db.log_exit(ticket_id="TEST-123", exit_price=2003.0, pnl_usd=50.0)
    
    records = db.fetch_dna(limit=1)
    record = records[0]
    print(f"Logged Trade R-Multiple: {record['r_multiple']}")
    print(f"Logged Reasoning: {record['human_reasoning']}")
    print("Verification complete.")

if __name__ == "__main__":
    verify_sniper()
