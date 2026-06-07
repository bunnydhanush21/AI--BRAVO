from pydantic import BaseModel, Field
from typing import List, Optional, Literal

# ── Extraction Layer (Gemini / Local) ──

class TelegramSignal(BaseModel):
    asset: str = Field(..., description="The trading asset, e.g., BTCUSDT or EURUSD")
    direction: Literal["LONG", "SHORT", "NEUTRAL"]
    entry_zone: List[float] = Field(default_factory=list)
    stop_loss: Optional[float] = None
    take_profits: List[float] = Field(default_factory=list)
    source_reputation: int = Field(0, description="Reputation score of the Telegram group (0-100)")
    confidence: int = Field(..., description="0-100 AI assigned confidence of signal validity")

class MarketContext(BaseModel):
    asset: str
    regime: Literal["TRENDING_UP", "TRENDING_DOWN", "RANGING", "VOLATILE_CHOP"]
    support_levels: List[float]
    resistance_levels: List[float]
    order_blocks: List[float] = Field(default_factory=list)

class TAContext(BaseModel):
    asset: str
    confluence_score: int = Field(0, description="0-100 score of indicator alignment across MTF")
    key_observations: List[str]

class NewsContext(BaseModel):
    sentiment: Literal["BULLISH", "BEARISH", "NEUTRAL"]
    black_swan_risk: bool = Field(False)
    impact_summary: str

# ── Reasoning Layer (Claude) ──

class ResearchThesis(BaseModel):
    asset: str
    bullish_evidence: List[str]
    bearish_evidence: List[str]
    provenance_ids: List[str] = Field(..., description="Array of source citations (e.g., telegram_msg_id, news_feed_id)")
    verdict: Literal["FAVORS_LONG", "FAVORS_SHORT", "NO_TRADE"]
    confidence: int = Field(..., description="0-100")

class TradeProposal(BaseModel):
    asset: str
    direction: Literal["LONG", "SHORT"]
    confidence: int = Field(..., description="0-100")
    entry_type: Literal["MARKET", "LIMIT"]
    entry_price: Optional[float] = None
    stop_loss: float
    take_profits: List[float]
    reasoning_summary: str
    provenance_ids: List[str]

# ── Evolution Layer (Claude) ──

class EvolutionProposal(BaseModel):
    issue_diagnosed: str
    proposed_tweak: dict
    backtest_confidence: int = Field(..., description="0-100 expected improvement score")
