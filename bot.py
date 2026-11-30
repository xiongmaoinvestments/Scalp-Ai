import argparse
from datetime import datetime, timezone
import json
import os
import requests
from config import BotConfig
from strategy_scorer import infer_structure_from_closes, score_strategies
from telegram_notifier import format_signal_message, send_telegram_message


def is_in_active_session(session_window: str) -> tuple[bool, str]:
    try:
        start_str, end_str = session_window.split("-")
        sh, sm = map(int, start_str.strip().split(":"))
        eh, em = map(int, end_str.strip().split(":"))
    except Exception:
        return True, "Custom Window"

    now_utc = datetime.now(timezone.utc)
    now_mins = now_utc.hour * 60 + now_utc.minute
    start_mins = sh * 60 + sm
    end_mins = eh * 60 + em
    active = start_mins <= now_mins <= end_mins
    label = f"London/NY ({session_window} UTC)" if active else f"Off-Session ({now_utc.strftime('%H:%M')} UTC)"
    return active, label


def append_signal_log(entry: dict, log_path: str = "signals_log.json") -> None:
    logs = []
    if os.path.exists(log_path):
        try:
            with open(log_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, list):
                    logs = loaded
        except Exception:
            logs = []
    logs.append(entry)
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(logs, f, indent=2)


def fetch_twelvedata_snapshot(api_key: str, period: int = 14) -> dict:
    """Fetch live XAU/USD M15 and H1 candles from Twelve Data REST API."""
    m15_resp = requests.get(
        "https://api.twelvedata.com/time_series",
        params={"symbol": "XAU/USD", "interval": "15min", "outputsize": 40, "apikey": api_key},
        timeout=20,
    )
    m15_resp.raise_for_status()
    m15_data = m15_resp.json()
    m15_values = list(reversed(m15_data.get("values", [])))

    h1_resp = requests.get(
        "https://api.twelvedata.com/time_series",
        params={"symbol": "XAU/USD", "interval": "1h", "outputsize": 24, "apikey": api_key},
        timeout=20,
    )
    h1_resp.raise_for_status()
    h1_data = h1_resp.json()
    h1_values = list(reversed(h1_data.get("values", [])))

    highs = [float(bar["high"]) for bar in m15_values]
    lows = [float(bar["low"]) for bar in m15_values]
    closes = [float(bar["close"]) for bar in m15_values]
    h1_closes = [float(bar["close"]) for bar in h1_values]

    return {
        "h1_bias": infer_structure_from_closes(h1_closes, lookback=10),
        "m15_structure": infer_structure_from_closes(closes, lookback=12),
        "wpr_period": period,
        "highs": highs,
        "lows": lows,
        "closes": closes,
        "price": closes[-1] if closes else 0.0,
    }


def get_market_snapshot(cfg: BotConfig, snapshot_file: str | None = None) -> dict:
    if snapshot_file and os.path.exists(snapshot_file):
        with open(snapshot_file, "r", encoding="utf-8") as f:
            return json.load(f)

    td_key = os.getenv("TWELVEDATA_API_KEY", "").strip()
    if td_key:
        return fetch_twelvedata_snapshot(td_key, period=cfg.wpr_period)

    return {
        "h1_bias": "BULLISH",
        "m15_structure": "BULLISH",
        "wpr_period": cfg.wpr_period,
        "wpr_prev": -84.2,
        "wpr_curr": -74.5,
        "sweep_wick": False,
        "closed_back_inside": False,
        "divergence_detected": False,
        "structure_shift": False,
        "price": 2645.00,
        "atr": 6.5,
        "swing_low": 2638.00,
        "swing_high": 2656.00,
    }


def run_once(
    cfg: BotConfig,
    spread_points: float,
    daily_loss_pct: float,
    snapshot: dict,
    ignore_session: bool = False,
) -> None:
    session_ok, session_label = is_in_active_session(cfg.active_sessions_utc)
    if ignore_session:
        session_ok = True
        session_label = f"Test Override ({cfg.active_sessions_utc} UTC)"

    spread_ok = spread_points <= cfg.max_spread_points
    daily_cap_ok = daily_loss_pct < cfg.max_daily_loss_pct

    if not session_ok or not spread_ok or not daily_cap_ok:
        print(
            f"Skipped alert -> session_ok={session_ok} ({session_label}), "
            f"spread_ok={spread_ok} ({spread_points}), daily_cap_ok={daily_cap_ok} ({daily_loss_pct}%)"
        )
        return

    payload = score_strategies(snapshot)
    payload["auto_execute"] = cfg.auto_execute
    payload["timestamp_utc"] = datetime.now(timezone.utc).isoformat()

    if payload["best_score"] < cfg.min_confidence_score:
        print(f"No signal above threshold ({payload['best_score']} < {cfg.min_confidence_score}).")
        append_signal_log({"status": "SKIPPED_LOW_SCORE", **payload})
        return

    msg = format_signal_message(
        payload=payload,
        risk_pct=cfg.default_risk_pct,
        session_label=session_label,
        daily_stop_active=True,
    )
    result = send_telegram_message(cfg.bot_token, cfg.chat_id, msg)
    append_signal_log({"status": "SENT_TELEGRAM", "telegram_ok": result.get("ok"), **payload})
    print("Telegram alert sent:", result.get("ok"))


def main() -> None:
    parser = argparse.ArgumentParser(description="XAUUSD Williams %R(14) Telegram Signal Bot")
    parser.add_argument("--test-alert", action="store_true", help="Send a sample XAUUSD signal alert right away")
    parser.add_argument("--snapshot-file", type=str, default=None, help="Path to JSON candle/indicator snapshot")
    args = parser.parse_args()

    cfg = BotConfig.from_env()
    snapshot = get_market_snapshot(cfg, snapshot_file=args.snapshot_file)

    run_once(
        cfg=cfg,
        spread_points=18.0,
        daily_loss_pct=0.0,
        snapshot=snapshot,
        ignore_session=args.test_alert,
    )


if __name__ == "__main__":
    main()
