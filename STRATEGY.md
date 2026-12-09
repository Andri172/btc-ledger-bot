# Strategy — BTC Ledger bot

## Goal
Maximise `final BTC × (1 − worst drawdown)` over 288 fifteen-minute
candles of ETH, SOL and RAY quoted in BTC, starting from 1 BTC. A loss
hurts twice (final balance and the drawdown multiplier), so the bot is
built to stay out of bad markets first and ride real trends second.
The final window is recorded after entries close, so nothing here is
fitted to it: parameters were chosen for behaving the same way across
six different three-day windows, favouring shallow drawdowns and few
trades over squeezing any single window.

## Entries
A buy is placed only when **all** of these hold for the asset:
- at least 48 candles (12 h) of history have been seen;
- the close is above the 8-candle fast moving average **and** above the
  32-candle slow moving average;
- the fast average is above the slow average (trend regime, not a
  one-candle spike);
- the slow average is rising (its current value is at least 0.1% above
  its value 16 candles ago);
- 4-hour momentum (close vs close 16 candles ago) is at least **+2%**.

The bar is deliberately high: in flat or drifting markets the bot
stays in BTC (which scores 1.0) instead of churning away 0.6% per
round trip in fees. Size is 30% of total holdings per asset, total alt
exposure capped at 90%, no new entries after step 272.

## Exits
A position is closed in full when any of these fires:
- **Trailing stop:** close falls 5% below the highest close since entry.
- **Trend break:** after a 48-candle minimum hold, the close is under
  the slow average **and** 4-hour momentum has turned below −1%.
- **End of window:** from step 286 every open position is closed, so
  nothing is left to the forced end-of-window sale while falling.

A 16-candle cooldown after every sell stops re-entry whipsaw.

## Fallback (minimum-trade bar)
An entry with zero filled trades ranks below every traded entry and
takes no prize. If no trade has filled by step 200 and an asset is at
worst flat over the last 4 hours (momentum ≥ −0.2%) with its close
above the fast average, the bot takes one small 20% position in the
first such asset — never into a clear downtrend.

## Bookkeeping
The bot keeps its own exact integer ledger (BTC balance, position
quantities, pending fills at next-open with the 0.3% fee) mirroring the
house engine, so every decision is sized off true total holdings.
Deterministic, standard library only, no network, no randomness, no
environment input. One full 288-step run takes ~0.25 s.

## Backtests (exact engine replica, 0.3% fee, 20% minimum position)
| Window | Final BTC | Score BTC | Max drawdown | Trades |
|---|---|---|---|---|
| Kit practice 2026-12-01..04 | 1.051 | 1.032 | 1.8% | 8 |
| Binance 2026-11-20..23 | 0.995 | 0.981 | 1.3% | 4 |
| Binance 2026-11-01..04 | 1.000 | 0.997 | 0.3% | 2 |
| Binance 2026-10-15..18 | 1.003 | 0.990 | 1.4% | 4 |
| Binance 2026-11-27..30 | 0.995 | 0.989 | 0.5% | 2 |
| Binance 2026-10-01..04 | 1.006 | 0.994 | 1.2% | 4 |

Average score 0.997 BTC, worst window 0.981 BTC. The five Binance
windows were flat-to-down for alts vs BTC (buy-and-hold of any single
asset scored 0.85–0.99 there), while the practice window rallied late
(+7–10% in its final 12 hours) and the bot captured most of it.
A synthetic dead-flat market scores 0.997 with the fallback trade only.
