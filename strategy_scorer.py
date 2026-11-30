from typing import Any, Dict, List


def calculate_williams_r_series(
    highs: List[float], lows: List[float], closes: List[float], period: int = 14
) -> List[float]:
    """Compute Williams %R on [-100, 0] for each bar where `period` candles exist."""
    if len(highs) < period or len(lows) < period or len(closes) < period:
        raise ValueError(f"Need at least {period} bars to compute Williams %R({period})")
    if not (len(highs) == len(lows) == len(closes)):
        raise ValueError("highs, lows, and closes must have equal length")

    series: List[float] = []
    for idx in range(period - 1, len(closes)):
        hh = max(highs[idx - period + 1 : idx + 1])
        ll = min(lows[idx - period + 1 : idx + 1])
        c = closes[idx]
        if hh == ll:
            series.append(-50.0)
        else:
            val = ((hh - c) / (hh - ll)) * -100.0
            series.append(max(-100.0, min(0.0, val)))
    return series


def calculate_williams_r(
    highs: List[float], lows: List[float], closes: List[float], period: int = 14
) -> float:
    """Compute Williams %R on [-100, 0] for the latest bar."""
    return calculate_williams_r_series(highs, lows, closes, period)[-1]


def calculate_atr(
    highs: List[float], lows: List[float], closes: List[float], period: int = 14
) -> float:
    """Compute simple Average True Range over recent bars."""
    if len(closes) < 2:
        return 5.0
    trs: List[float] = []
    for i in range(1, len(closes)):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
    window = trs[-period:] if len(trs) >= period else trs
    return sum(window) / len(window)


def infer_structure_from_closes(closes: List[float], lookback: int = 12) -> str:
    """Infer directional structure (BULLISH | BEARISH | RANGE) from recent closes."""
    if len(closes) < lookback:
        return "RANGE"
    recent = closes[-lookback:]
    mid = len(recent) // 2
    first_avg = sum(recent[:mid]) / mid
    second_avg = sum(recent[mid:]) / (len(recent) - mid)
    diff = second_avg - first_avg
    if diff > 1.5:
        return "BULLISH"
    if diff < -1.5:
        return "BEARISH"
    return "RANGE"


def extract_candle_features(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Derive Williams %R series, sweeps, divergences, and structure shifts from OHLCV if provided."""
    highs = snapshot.get("highs")
    lows = snapshot.get("lows")
    closes = snapshot.get("closes")
    period = int(snapshot.get("wpr_period", 14))

    if highs and lows and closes and len(closes) >= period + 4:
        h = [float(x) for x in highs]
        l = [float(x) for x in lows]
        c = [float(x) for x in closes]
        wpr_series = calculate_williams_r_series(h, l, c, period=period)
        wpr_curr = wpr_series[-1]
        wpr_prev = wpr_series[-2]
        atr = float(snapshot["atr"]) if snapshot.get("atr") is not None else calculate_atr(h, l, c, period=14)

        prior_highs = h[-10:-1] if len(h) >= 10 else h[:-1]
        prior_lows = l[-10:-1] if len(l) >= 10 else l[:-1]
        swing_high = float(snapshot["swing_high"]) if snapshot.get("swing_high") is not None else max(prior_highs)
        swing_low = float(snapshot["swing_low"]) if snapshot.get("swing_low") is not None else min(prior_lows)

        curr_high, curr_low, curr_close = h[-1], l[-1], c[-1]
        prev_high, prev_low, prev_close = h[-2], l[-2], c[-2]

        # Liquidity sweep: wick pierces prior swing high/low while closing back inside
        swept_high = curr_high > swing_high and curr_close < swing_high
        swept_low = curr_low < swing_low and curr_close > swing_low
        sweep_wick = bool(snapshot.get("sweep_wick", swept_high or swept_low))
        closed_back_inside = bool(snapshot.get("closed_back_inside", swept_high or swept_low))

        # Momentum divergence check between recent closes and Williams %R
        price_higher_high = c[-1] > max(c[-6:-1]) and wpr_series[-1] < max(wpr_series[-6:-1])
        price_lower_low = c[-1] < min(c[-6:-1]) and wpr_series[-1] > min(wpr_series[-6:-1])
        divergence_detected = bool(snapshot.get("divergence_detected", price_higher_high or price_lower_low))

        # Local structure shift against prior bar range
        bullish_shift = curr_close > prev_high and wpr_curr > wpr_prev
        bearish_shift = curr_close < prev_low and wpr_curr < wpr_prev
        structure_shift = bool(snapshot.get("structure_shift", bullish_shift or bearish_shift))

        m15_structure = snapshot.get("m15_structure") or infer_structure_from_closes(c)
        price = float(snapshot["price"]) if snapshot.get("price") is not None else curr_close
    else:
        wpr_prev = float(snapshot.get("wpr_prev", -50.0))
        wpr_curr = float(snapshot.get("wpr_curr", -50.0))
        atr = float(snapshot.get("atr", 5.0))
        price = float(snapshot.get("price", 0.0))
        swing_low = float(snapshot.get("swing_low", price - 6.0))
        swing_high = float(snapshot.get("swing_high", price + 6.0))
        sweep_wick = bool(snapshot.get("sweep_wick", False))
        closed_back_inside = bool(snapshot.get("closed_back_inside", False))
        divergence_detected = bool(snapshot.get("divergence_detected", False))
        structure_shift = bool(snapshot.get("structure_shift", False))
        m15_structure = snapshot.get("m15_structure", "RANGE")

    return {
        "h1_bias": snapshot.get("h1_bias", "NEUTRAL"),
        "m15_structure": m15_structure,
        "wpr_prev": wpr_prev,
        "wpr_curr": wpr_curr,
        "sweep_wick": sweep_wick,
        "closed_back_inside": closed_back_inside,
        "divergence_detected": divergence_detected,
        "structure_shift": structure_shift,
        "price": price,
        "atr": atr,
        "swing_low": swing_low,
        "swing_high": swing_high,
    }


def score_strategies(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Score the 3 Williams %R(14) strategies on XAUUSD and return structured signal payload."""
    f = extract_candle_features(snapshot)
    h1_bias = f["h1_bias"]
    m15_structure = f["m15_structure"]
    wpr_prev = f["wpr_prev"]
    wpr_curr = f["wpr_curr"]
    sweep_wick = f["sweep_wick"]
    closed_back_inside = f["closed_back_inside"]
    divergence_detected = f["divergence_detected"]
    structure_shift = f["structure_shift"]
    price = f["price"]
    atr = f["atr"]
    swing_low = f["swing_low"]
    swing_high = f["swing_high"]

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
