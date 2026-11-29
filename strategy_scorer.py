from typing import Any, Dict, List


def calculate_williams_r(highs: List[float], lows: List[float], closes: List[float], period: int = 14) -> float:
    """Compute Williams %R on [-100, 0] for the latest bar."""
    if len(highs) < period or len(lows) < period or len(closes) < period:
        raise ValueError(f"Need at least {period} bars to compute Williams %R({period})")
    highest_high = max(highs[-period:])
    lowest_low = min(lows[-period:])
    current_close = closes[-1]
    if highest_high == lowest_low:
        return -50.0
    return ((highest_high - current_close) / (highest_high - lowest_low)) * -100.0


def score_strategies(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Score the 3 Williams %R(14) strategies on XAUUSD and return structured signal payload."""
    h1_bias = snapshot.get("h1_bias", "NEUTRAL")  # BULLISH | BEARISH | NEUTRAL
    m15_structure = snapshot.get("m15_structure", "RANGE")  # BULLISH | BEARISH | RANGE
    wpr_prev = float(snapshot.get("wpr_prev", -50.0))
    wpr_curr = float(snapshot.get("wpr_curr", -50.0))
    sweep_wick = bool(snapshot.get("sweep_wick", False))
    closed_back_inside = bool(snapshot.get("closed_back_inside", False))
    divergence_detected = bool(snapshot.get("divergence_detected", False))
    structure_shift = bool(snapshot.get("structure_shift", False))
    price = float(snapshot.get("price", 0.0))
    atr = float(snapshot.get("atr", 5.0))
    swing_low = float(snapshot.get("swing_low", price - 6.0))
    swing_high = float(snapshot.get("swing_high", price + 6.0))

    # 1. Trend-Pullback Continuation (primary default)
    pullback_score = 40
    pullback_dir = "BUY" if h1_bias == "BULLISH" else "SELL"
    if pullback_dir == "BUY" and h1_bias == "BULLISH":
        pullback_score += 20
        if m15_structure == "BULLISH":
            pullback_score += 15
        if wpr_prev <= -80.0 and wpr_curr > -80.0:
            pullback_score += 20
        elif -65.0 <= wpr_prev <= -45.0 and wpr_curr > wpr_prev:
            pullback_score += 12
    elif pullback_dir == "SELL" and h1_bias == "BEARISH":
        pullback_score += 20
        if m15_structure == "BEARISH":
            pullback_score += 15
        if wpr_prev >= -20.0 and wpr_curr < -20.0:
            pullback_score += 20
        elif -55.0 <= wpr_prev <= -35.0 and wpr_curr < wpr_prev:
            pullback_score += 12
    if m15_structure == "RANGE":
        pullback_score -= 15

    # 2. Liquidity Sweep + Rejection
    sweep_score = 30
    sweep_dir = "SELL" if wpr_prev >= -20.0 else "BUY"
    if sweep_wick:
        sweep_score += 25
    if closed_back_inside:
        sweep_score += 25
    if (sweep_dir == "SELL" and wpr_prev >= -20.0 and wpr_curr < -20.0) or (
        sweep_dir == "BUY" and wpr_prev <= -80.0 and wpr_curr > -80.0
    ):
        sweep_score += 15

    # 3. Momentum Divergence / Failure Swing
    div_score = 25
    div_dir = "BUY" if wpr_curr > wpr_prev else "SELL"
    if divergence_detected:
        div_score += 35
    if structure_shift:
        div_score += 25
    if m15_structure == "RANGE":
        div_score -= 10

    scores = {
        "trend_pullback": max(0, min(100, pullback_score)),
        "liquidity_sweep": max(0, min(100, sweep_score)),
        "divergence_failure_swing": max(0, min(100, div_score)),
    }

    best_key = max(scores, key=scores.get)
    best_score = scores[best_key]

    strategy_map = {
        "trend_pullback": ("Trend-Pullback Continuation", pullback_dir),
        "liquidity_sweep": ("Liquidity Sweep + Rejection", sweep_dir),
        "divergence_failure_swing": ("Momentum Divergence / Failure Swing", div_dir),
    }
    strategy_name, direction = strategy_map[best_key]

    buffer = round(max(1.5, atr * 0.4), 2)
    if direction == "BUY":
        stop_loss = round(min(swing_low, price - atr * 1.2) - buffer, 2)
        risk_dist = max(1.0, round(price - stop_loss, 2))
        tp1 = round(price + risk_dist * 1.8, 2)
        tp2 = round(price + risk_dist * 3.0, 2)
        entry_zone = [round(price - 0.75, 2), round(price + 0.75, 2)]
    else:
        stop_loss = round(max(swing_high, price + atr * 1.2) + buffer, 2)
        risk_dist = max(1.0, round(stop_loss - price, 2))
        tp1 = round(price - risk_dist * 1.8, 2)
        tp2 = round(price - risk_dist * 3.0, 2)
        entry_zone = [round(price - 0.75, 2), round(price + 0.75, 2)]

    return {
        "symbol": "XAUUSD",
        "timeframe": "M15",
        "bias_tf": ["H1", "H4"],
        "indicator": "Williams_%R(14)",
        "selected_strategy": strategy_name,
        "best_score": best_score,
        "scores": scores,
        "direction": direction,
        "entry_zone": entry_zone,
        "stop_loss": stop_loss,
        "tp1": tp1,
        "tp2": tp2,
        "wpr_prev": round(wpr_prev, 2),
        "wpr_curr": round(wpr_curr, 2),
        "rationale": (
            f"{strategy_name} scored {best_score}/100 with W%R(14) moving from "
            f"{wpr_prev:.1f} to {wpr_curr:.1f} under H1 bias {h1_bias}."
        ),
    }
