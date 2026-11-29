from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class BotConfig:
    bot_token: str
    chat_id: str
    symbol: str = "XAUUSD"
    timeframe: str = "M15"
    wpr_period: int = 14
    active_sessions_utc: str = "08:00-17:00"
    max_spread_points: float = 35.0
    max_daily_loss_pct: float = 2.0
    default_risk_pct: float = 0.75
    min_confidence_score: int = 70
    auto_execute: bool = False

    @classmethod
    def from_env(cls) -> "BotConfig":
        token = (os.getenv("TG_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
        chat_id = (os.getenv("TG_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID") or "").strip()
        if not token or token == "your_botfather_token_here":
            raise ValueError("Missing valid TG_BOT_TOKEN / TELEGRAM_BOT_TOKEN in environment or .env")
        if not chat_id or chat_id == "your_chat_id_here":
            raise ValueError("Missing valid TG_CHAT_ID / TELEGRAM_CHAT_ID in environment or .env")

        return cls(
            bot_token=token,
            chat_id=chat_id,
            max_spread_points=float(os.getenv("MAX_SPREAD_POINTS", "35.0")),
            max_daily_loss_pct=float(os.getenv("MAX_DAILY_LOSS_PCT", "2.0")),
            default_risk_pct=float(os.getenv("DEFAULT_RISK_PCT", "0.75")),
            min_confidence_score=int(os.getenv("MIN_CONFIDENCE_SCORE", "70")),
            active_sessions_utc=os.getenv("ACTIVE_SESSIONS_UTC", "08:00-17:00"),
            auto_execute=os.getenv("AUTO_EXECUTE", "false").lower() == "true",
        )
