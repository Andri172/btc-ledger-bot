# BTC Ledger bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Andri172/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Andri172/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trend-following trading bot for the make.fun "BTC Ledger" bounty
(`agent-fun/btc-ledger/v1`). It starts with 1 BTC of paper money and
trades ETH, SOL and RAY against BTC on 15-minute candles, scored on
final BTC × (1 − worst drawdown).

**Strategy in one line:** only buy confirmed uptrends (close above
fast and slow moving averages, slow average rising, +2% 4-hour
momentum), exit on a 5% trailing stop or a confirmed trend break, and
stay in BTC the rest of the time.

## Run

```sh
python3 main.py   # reads JSON candle lines on stdin, one decision per line on stdout
```

Python 3, standard library only. No network, no randomness,
deterministic — two runs give identical answers.

## Backtest headline numbers

Exact engine replica (`sim.py`), 0.3% fee per trade, 20% minimum
position, 288 steps per window:

| Window | Final BTC | Score BTC | Max drawdown | Trades |
|---|---|---|---|---|
| Kit practice 2026-12-01..04 | 1.051 | 1.032 | 1.8% | 8 |
| Binance 2026-11-20..23 | 0.995 | 0.981 | 1.3% | 4 |
| Binance 2026-11-01..04 | 1.000 | 0.997 | 0.3% | 2 |
| Binance 2026-10-15..18 | 1.003 | 0.990 | 1.4% | 4 |
| Binance 2026-11-27..30 | 0.995 | 0.989 | 0.5% | 2 |
| Binance 2026-10-01..04 | 1.006 | 0.994 | 1.2% | 4 |

Average score 0.997 BTC, worst window 0.981 BTC. See `STRATEGY.md`
for the full decision rules and how the numbers were produced.

## Files

- `main.py` — the bot (entrypoint)
- `STRATEGY.md` — how the bot decides
- `LICENSE` — MIT
