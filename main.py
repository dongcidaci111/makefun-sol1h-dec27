"""Year-End Lantern Rotation (Dec 27): deterministic hourly-bar paper bot.

Every four bars the seven Solana symbols are scored by 2h
log-momentum plus a small bonus for a washed-out name (down over
24h) whose latest bar turned up.  The best two names clearing a
positive hurdle are held at about 25% of equity each; when nothing
clears the hurdle, cash is the position.  A holding leaves on a 4%
stop, a 4% take-profit, after forty-eight bars, or when its score
fades to -0.001 or below outside the target list.  A fallback that
counts filled trades, not submitted orders, buys several names at
once if needed to keep the entry above the minimum-trade guardrail.
The bot reads no clock, environment or randomness, so identical bars
always produce identical orders.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

REBALANCE_EVERY = 4        # bars between rotation checks
TOP_N = 2                  # names held at once
WEIGHT = 0.25
ENTRY_HURDLE = 0.007
EXIT_SCORE = -0.001
VOL_PENALTY = 0.0
DIP_BONUS = 0.01
DIP_24H = -0.02
STOP_LOSS = 0.96
TAKE_PROFIT = 1.04
MAX_HOLD_BARS = 48
SLIPPAGE_BPS = 800
MIN_NOTIONAL = 1_000_000
GUARDRAIL_MIN_TRADES = 8
GUARDRAIL_START_SEQ = 20
GUARDRAIL_WEIGHT = 0.07
GUARDRAIL_MAX_NAMES = 3
CASH_HEAVY_RATIO = 0.35
MAX_ORDERS_PER_BATCH = 16

closes = {}
entry_seq = {}
orders_sent = 0
fills_done = 0


def log_ratio(series, back):
    if len(series) <= back or series[-1 - back] <= 0 or series[-1] <= 0:
        return None
    return math.log(series[-1] / series[-1 - back])


def volatility(series, window=24):
    rets = []
    tail = series[-(window + 1):]
    for prev, cur in zip(tail, tail[1:]):
        if prev > 0 and cur > 0:
            rets.append(math.log(cur / prev))
    if len(rets) < 8:
        return None
    mean = sum(rets) / len(rets)
    return math.sqrt(sum((r - mean) ** 2 for r in rets) / len(rets))


def score(symbol):
    series = closes.get(symbol, [])
    fast = log_ratio(series, 2)
    day = log_ratio(series, 24)
    last = log_ratio(series, 1)
    vol = volatility(series)
    if fast is None or day is None or last is None or vol is None:
        return None
    value = 0.5 * fast - VOL_PENALTY * vol
    if day < DIP_24H and last > 0:
        value += DIP_BONUS
    return value


def ranked(state):
    scored = []
    for symbol in sorted(state.symbols):
        value = score(symbol)
        if value is not None:
            scored.append((value, symbol))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return scored


def sell_order(state, symbol):
    holding = state.positions.get(symbol)
    if holding is None or holding.qty <= 0:
        return None
    return {"side": "sell", "symbol": symbol, "qty": holding.qty,
            "max_slippage_bps": SLIPPAGE_BPS}


def buy_order(state, symbol, fraction):
    budget = int(state.equity * fraction)
    budget = min(budget, state.cash, state.weight_room(symbol))
    if budget < MIN_NOTIONAL:
        return None
    return {"side": "buy", "symbol": symbol,
            "notional_quote_units": budget, "max_slippage_bps": SLIPPAGE_BPS}


def on_batch(state, batch):
    global orders_sent, fills_done
    fills_done += sum(1 for fill in batch.get("fills", [])
                      if fill.get("status") == "filled")
    for bar in batch["bars"]:
        closes.setdefault(bar["symbol"], []).append(int(bar["c"]))
    if state.warming_up:
        return []

    trading_seq = state.seq - state.warmup_bars
    orders = []
    leaving = set()

    for symbol in sorted(state.positions):
        holding = state.positions[symbol]
        if holding.cost <= 0:
            continue
        value = state.value(symbol, holding.qty)
        held = trading_seq - entry_seq.get(symbol, trading_seq)
        if (value < holding.cost * STOP_LOSS
                or value > holding.cost * TAKE_PROFIT
                or held >= MAX_HOLD_BARS):
            order = sell_order(state, symbol)
            if order:
                orders.append(order)
                leaving.add(symbol)

    board = ranked(state)
    scores = {symbol: value for value, symbol in board}
    targets = [symbol for value, symbol in board[:TOP_N] if value > ENTRY_HURDLE]

    rotation_bar = trading_seq % REBALANCE_EVERY == 0

    if rotation_bar:
        for symbol in sorted(state.positions):
            if symbol in leaving:
                continue
            if symbol not in targets and scores.get(symbol, 0.0) <= EXIT_SCORE:
                order = sell_order(state, symbol)
                if order:
                    orders.append(order)
                    leaving.add(symbol)
        spent = 0
        for symbol in targets:
            if symbol in state.positions or symbol in leaving:
                continue
            order = buy_order(state, symbol, WEIGHT)
            if order and spent + order["notional_quote_units"] <= state.cash:
                orders.append(order)
                entry_seq[symbol] = trading_seq
                spent += order["notional_quote_units"]

    # Guardrail: count filled trades, not submitted orders, and buy
    # several names at once so a flat market still reaches the minimum
    # trade count well inside the window.  Late on, churn the weakest
    # holding if buys alone cannot close the gap.
    if (trading_seq >= GUARDRAIL_START_SEQ and board
            and fills_done + len(orders) < GUARDRAIL_MIN_TRADES
            and not orders):
        needed = GUARDRAIL_MIN_TRADES - fills_done
        spent = 0
        bought = 0
        for _, symbol in board:
            if bought >= min(GUARDRAIL_MAX_NAMES, needed):
                break
            if symbol in state.positions or symbol in leaving:
                continue
            order = buy_order(state, symbol, GUARDRAIL_WEIGHT)
            if order and spent + order["notional_quote_units"] <= state.cash:
                orders.append(order)
                entry_seq[symbol] = trading_seq
                spent += order["notional_quote_units"]
                bought += 1
        if not orders and trading_seq >= 40 and state.positions:
            weakest = min(sorted(state.positions),
                          key=lambda s: scores.get(s, 0.0))
            order = sell_order(state, weakest)
            if order:
                orders.append(order)

    orders_sent += len(orders)
    return orders[:MAX_ORDERS_PER_BATCH]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
