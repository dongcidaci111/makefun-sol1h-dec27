# Year-End Lantern Rotation (Dec 27)

[![make.fun competition](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-4f6b32c7.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-4f6b32c7?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-4f6b32c7)
[![rank](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-4f6b32c7/dongcidaci111/makefun-sol1h-dec27/rank.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-4f6b32c7/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-4f6b32c7)
[![reward](https://make.fun/badge/u-bryanphan-solana-1h-bar-paper-4f6b32c7/dongcidaci111/makefun-sol1h-dec27/reward.svg)](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-4f6b32c7?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-solana-1h-bar-paper-4f6b32c7)

A deterministic paper-trading bot for the make.fun bounty
[Solana 1H Bar Paper Sprint (Dec 27): Free Entry, Top 10 Paid](https://make.fun/bounty/u-bryanphan-solana-1h-bar-paper-4f6b32c7).

Every three bars it scores the seven symbols by 3h/12h log-momentum
minus recent hourly volatility, with a small bonus for a washed-out
name whose latest bar turned up, and holds the best three names
clearing a small positive hurdle at about 20% of equity each;
otherwise it stays in cash. Holdings leave on a 4% stop, a 4%
take-profit, after twelve bars, or when their score fades; a late
fallback position keeps the entry above the minimum-trade guardrail.
No clock, environment or randomness is read, so identical bars always
produce identical orders.

Run it (it speaks the bars-replay/v1 line protocol on stdin/stdout):

```sh
python3 main.py
```
