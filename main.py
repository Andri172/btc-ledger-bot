#!/usr/bin/env python3
"""BTC Ledger bot — patient trend following with drawdown control.

Reads one JSON candle line per asset on stdin, answers one JSON decision
per line on stdout. Protocol: agent-fun/btc-ledger/v1.

Score = final BTC x (1 - worst drawdown), so a loss hurts twice: once in
the final balance and once through the drawdown multiplier. The final
window is recorded after entries close, so nothing here is fitted to it:
every parameter was picked for behaving the same way across six different
three-day windows (the kit practice window plus five Binance windows),
favouring shallow drawdowns and few trades over squeezing one window.

How it decides
---------------
* Enter only on a confirmed uptrend in the asset's BTC-quoted price:
  close above both a fast (8-candle) and a slow (32-candle) moving
  average, the fast average above the slow one, the slow average
  rising, and 4-hour momentum of at least +2%. The bar is deliberately
  high: in flat or drifting markets the bot simply stays in BTC, which
  scores 1.0, instead of churning away 0.6% per round trip in fees.
* One position per asset, 30% of total holdings each, total alt
  exposure capped at 90%.
* Exit on a trailing stop (5% below the highest close since entry) or
  on a confirmed trend break (close under the slow average with
  momentum turned negative, after a 48-candle minimum hold). A
  16-candle cooldown after every exit stops re-entry whipsaw.
* From step 286 any open position is closed, so nothing is left to the
  end-of-window forced sale while it is still falling.
* Fallback for the minimum bar: if no trade has filled by step 200 and
  an asset is at worst flat over the last 4 hours, take one small
  (20%) trend-aligned position — never into a clear downtrend. An
  entry with zero filled trades ranks below every traded entry and
  takes no prize, so this guarantees the bot is at least eligible.

The bot keeps its own exact integer ledger (BTC balance, position
quantities, pending fills) mirroring the house engine, so every
decision is sized off true total holdings. Deterministic, stdlib only,
no network, no randomness, no environment input.
"""

import json
import sys

PBTC = 10 ** 12
FEE_NUM = 9970  # 0.3% fee: keep 9970/10000
FEE_DEN = 10000

ASSETS = ("ETH", "SOL", "RAY")

# --- parameters (tuned only for robustness across six windows) ---
WARMUP = 48         # candles of history before any trade (12h)
FAST = 8            # fast moving-average length (candles)
SLOW = 32           # slow moving-average length (candles)
MOM_N = 16          # momentum lookback (candles, 4h)
MOM_MIN = 0.02      # minimum momentum to enter (+2% over 4h)
SLOPE_MIN = 0.001   # slow MA must be rising by this much over MOM_N candles
BUY_PCT = 30        # percent of total holdings per entry
MAX_ALT_PCT = 90    # cap total alt exposure (% of holdings)
MIN_HOLD = 48       # candles before a trend-break exit may fire
COOLDOWN = 16       # candles after a sell before re-entering same asset
STOP_PCT = 0.05     # trailing stop from peak close since entry (5%)
EXIT_MOM = -0.01    # trend-break exit also needs momentum below this (-1%)
LAST_BUY_STEP = 272  # no new entries after this step
EXIT_STEP = 286     # from here, close every open position
FALLBACK_STEP = 200  # if no filled trade yet, relax the entry bar
FALLBACK_MOM = -0.002  # fallback: short momentum no worse than -0.2%
FALLBACK_PCT = 20


def after_fee(x):
    return (x * FEE_NUM) // FEE_DEN


def value(qty, price):
    return (qty * price) // PBTC


class AssetState:
    __slots__ = ("closes", "qty", "entry_step", "peak", "last_sell_step",
                 "pending")

    def __init__(self):
        self.closes = []        # float closes, oldest first
        self.qty = 0            # position, 1e-12 units
        self.entry_step = -1    # step the current position was filled
        self.peak = 0.0         # highest close since entry
        self.last_sell_step = -10 ** 9
        self.pending = None     # ("buy", spend_pbtc) | ("sell", qty) | None


class Bot:
    def __init__(self):
        self.btc = PBTC         # BTC balance, pBTC
        self.latest = {}        # asset -> latest close (int pBTC)
        self.state = {a: AssetState() for a in ASSETS}
        self.step = -1          # current step index (0-based)
        self.last_t = None      # close time of the step being processed
        self.filled_trades = 0
        self.pending_buy_spend = 0  # pBTC committed by buys awaiting fill

    # --- ledger: apply fills for this asset at this candle's open ---
    def _apply_fill(self, asset, open_price):
        st = self.state[asset]
        if st.pending is None:
            return
        side, amount = st.pending
        st.pending = None
        if side == "buy":
            self.pending_buy_spend -= amount
            qty = (after_fee(amount) * PBTC) // open_price
            if qty == 0:
                return
            self.btc -= amount
            st.qty += qty
            st.entry_step = self.step
            st.peak = float(open_price)
            self.filled_trades += 1
        else:  # sell
            qty = amount
            if qty <= 0 or qty > st.qty:
                qty = st.qty
            if qty == 0:
                return
            self.btc += after_fee(value(qty, open_price))
            st.qty -= qty
            if st.qty == 0:
                st.entry_step = -1
                st.peak = 0.0
            self.filled_trades += 1

    def equity(self):
        e = self.btc
        for a in ASSETS:
            q = self.state[a].qty
            if q and a in self.latest:
                e += value(q, self.latest[a])
        return e

    def _ma(self, closes, n):
        return sum(closes[-n:]) / n

    def decide(self, asset, close_f):
        st = self.state[asset]
        closes = st.closes
        step = self.step
        n = len(closes)

        def mom16():
            return close_f / closes[-MOM_N] - 1.0 if n >= MOM_N else 0.0

        if st.qty > 0 and close_f > st.peak:
            st.peak = close_f

        # --- exits -----------------------------------------------------
        if st.qty > 0:
            if step >= EXIT_STEP:
                return self._sell(asset, 100, step)
            if close_f < st.peak * (1.0 - STOP_PCT):
                return self._sell(asset, 100, step)
            if (step - st.entry_step >= MIN_HOLD and n >= SLOW
                    and close_f < self._ma(closes, SLOW)
                    and mom16() < EXIT_MOM):
                return self._sell(asset, 100, step)
            return {"action": "hold"}

        # --- entries ---------------------------------------------------
        if n < WARMUP or step > LAST_BUY_STEP:
            return {"action": "hold"}
        if step - st.last_sell_step <= COOLDOWN:
            return {"action": "hold"}
        if st.pending is not None:
            return {"action": "hold"}

        e = self.equity()
        alt_value = e - self.btc
        if alt_value * 100 >= MAX_ALT_PCT * e:
            return {"action": "hold"}

        fast_ma = self._ma(closes, FAST)
        slow_ma = self._ma(closes, SLOW)
        mom = mom16()
        # Slow-MA slope: the 32-candle average now vs 16 candles ago.
        slow_old = self._ma(closes[:-MOM_N], SLOW) if n >= SLOW + MOM_N else slow_ma
        slope = slow_ma / slow_old - 1.0

        relaxed = self.filled_trades == 0 and step >= FALLBACK_STEP
        mom_min = FALLBACK_MOM if relaxed else MOM_MIN
        pct = FALLBACK_PCT if relaxed else BUY_PCT

        if (close_f > fast_ma and close_f > slow_ma and fast_ma > slow_ma
                and mom >= mom_min and slope >= SLOPE_MIN):
            return self._buy(asset, pct, e)
        if (relaxed and self.pending_buy_spend == 0
                and close_f > fast_ma and mom >= mom_min):
            # Last-resort entry: above the fast average, not falling.
            # One asset only (a pending buy suppresses the rest of the step).
            return self._buy(asset, pct, e)
        return {"action": "hold"}

    def _buy(self, asset, pct, e):
        spend = (e * pct) // 100
        if spend > self.btc - self.pending_buy_spend:
            return {"action": "hold"}
        if spend <= 0:
            return {"action": "hold"}
        self.state[asset].pending = ("buy", spend)
        self.pending_buy_spend += spend
        return {"action": "buy", "pct": pct}

    def _sell(self, asset, pct, step):
        st = self.state[asset]
        e = self.equity()
        want = (e * pct) // 100
        close = self.latest[asset]
        qty = (want * PBTC) // close
        if qty <= 0:
            return {"action": "hold"}
        qty = min(qty, st.qty)
        st.pending = ("sell", qty)
        st.last_sell_step = step
        return {"action": "sell", "pct": pct}

    # --- main loop -----------------------------------------------------
    def run(self):
        out = sys.stdout
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
                asset = msg["asset"]
                t = msg["t"]
                close = int(msg["close"])
                open_price = int(msg["open"])
            except Exception:
                out.write('{"action":"hold"}\n')
                out.flush()
                continue
            if asset not in self.state:
                out.write('{"action":"hold"}\n')
                out.flush()
                continue
            if t != self.last_t:
                self.step += 1
                self.last_t = t
            self.latest[asset] = close
            self._apply_fill(asset, open_price)
            st = self.state[asset]
            st.closes.append(float(close))
            ans = self.decide(asset, float(close))
            out.write(json.dumps(ans, separators=(",", ":")) + "\n")
            out.flush()


def main():
    Bot().run()


if __name__ == "__main__":
    main()
