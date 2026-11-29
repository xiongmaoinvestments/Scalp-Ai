import requests


def format_signal_message(payload: dict, risk_pct: float, session_label: str, daily_stop_active: bool) -> str:
    ez_low, ez_high = payload["entry_zone"]
    scores = payload["scores"]
    return (
        f"XAUUSD [{payload['timeframe']}] — {payload['direction']} (#{payload['selected_strategy']})\n"
        f"Score: {payload['best_score']}/100 | Pullback {scores['trend_pullback']} | "
        f"Sweep {scores['liquidity_sweep']} | Div {scores['divergence_failure_swing']}\n"
        f"W%R(14): {payload['wpr_prev']:.1f} -> {payload['wpr_curr']:.1f}\n"
        f"Entry Zone: {ez_low:.2f} - {ez_high:.2f}\n"
        f"Stop Loss: {payload['stop_loss']:.2f}\n"
        f"TP1: {payload['tp1']:.2f} (~1.8R) | TP2: {payload['tp2']:.2f} (~3.0R)\n"
        f"Risk: {risk_pct:.2f}% | Session: {session_label} | Daily Stop: {'ON' if daily_stop_active else 'OFF'}\n"
        f"Note: {payload['rationale']}"
    )


def send_telegram_message(bot_token: str, chat_id: str, text: str) -> dict:
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    response = requests.post(
        url,
        json={"chat_id": chat_id, "text": text},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()
