# XAUUSD Williams %R(14) Scalp Bot (Phase 1: Telegram Signals)

Phase 1 signal selector and Telegram alert engine for **XAUUSD** using **Williams %R(14)** on closed **M15** candles, with **H1/H4** for directional bias and key highs/lows. Auto-execution is intentionally disabled (`auto_execute: false`) until signal logs are reviewed.

## Strategies Evaluated
1. **Trend-Pullback Continuation** (Primary default): Aligns with H1/H4 & M15 trend structure; triggers when Williams %R(14) pulls back toward/into extreme or midline (`-80` / `-50` for longs, `-20` / `-50` for shorts) and hooks back in trend direction on a confirming candle.
2. **Liquidity Sweep + Rejection**: Triggers when price sweeps a recent swing/session high or low with Williams %R(14) at an extreme (`0` to `-20` or `-80` to `-100`) and closes back inside range/structure with rejection.
3. **Momentum Divergence / Failure Swing** (Late-move filter): Triggers on price vs. Williams %R(14) divergence or failure swing near key zones accompanied by a local structure/candle shift.

## Setup
1. Copy `.env.example` to `.env` and fill in `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run a test alert or dry-run evaluation:
   ```bash
   python bot.py --test-alert
   ```

## Guardrails
- Focuses alerts on **London** and **London-New York overlap** windows (UTC).
- Blocks alerts if live spread exceeds `MAX_SPREAD_POINTS` or daily loss limit (`MAX_DAILY_LOSS_PCT`) is reached.
- Never commit `.env` or real tokens/chat IDs to version control.
