import argparse
from datetime import datetime, timezone
from config import BotConfig
from strategy_scorer import score_strategies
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


def run_once(cfg: BotConfig, spread_points: float, daily_loss_pct: float, sample_snapshot: dict, ignore_session: bool = False) -> None:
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

    payload = score_strategies(sample_snapshot)
    if payload["best_score"] < cfg.min_confidence_score:
        print(f"No signal above threshold ({payload['best_score']} < {cfg.min_confidence_score}).")
        return

    msg = format_signal_message(
        payload=payload,
        risk_pct=cfg.default_risk_pct,
        session_label=session_label,
        daily_stop_active=True,
    )
    result = send_telegram_message(cfg.bot_token, cfg.chat_id, msg)
    print("Telegram alert sent:", result.get("ok"))


def main() -> None:
    parser = argparse.ArgumentParser(description="XAUUSD Williams %R(14) Telegram Signal Bot")
    parser.add_argument("--test-alert", action="store_true", help="Send a sample XAUUSD signal alert right away")
    args = parser.parse_args()

    cfg = BotConfig.from_env()
    sample_snapshot = {
        "h1_bias": "BULLISH",
        "m15_structure": "BULLISH",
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

    run_once(
        cfg=cfg,
        spread_points=18.0,
        daily_loss_pct=0.0,
        sample_snapshot=sample_snapshot,
        ignore_session=args.test_alert,
    )


if __name__ == "__main__":
    main()
