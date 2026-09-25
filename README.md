# QuantStorm 2026 — Divided Oracle Submission

## Event

QuantStorm 2026, organised by QATC IIT Delhi, FEC IIT Guwahati, and Quant Club
IIT Bombay. Title sponsors: Jane Street and Optiver. Associate title sponsor:
QRT.

The problem set, **Divided Oracle**, is a two-player, zero-sum trading game of
incomplete information. A hidden score `S` — the sum of 40 secret +1/-1 coins
split evenly between the two players — is negotiated over five rounds without
either side ever fully knowing it, using a blind tactical-energy auction for
information-and-settlement-altering "powers," and a turn-based negotiation
that can end in acceptance or a forced fill. Full mechanics are in
[`RULES_SUMMARY.md`](RULES_SUMMARY.md).

## Result

| | |
|---|---|
| Rank | 129th of 365 finalists (top ~35%) |
| Avg. PnL / deal | 0.26 |
| Field | 440 total entrants; 365 advanced past the Stage 1 gate round into the final round robin |

Scoring was the tournament's Stage 3 rule: total PnL summed across every match
against every other finalist in the round robin, no normalisation or
adjustment, ties broken on head-to-head PnL — matches were repeated the same
number of times for every pairing (700 deals per matchup) to reduce the
influence of luck.

## What's in this repo

| File | Contents |
|---|---|
| `my_bot.py` | The bot as submitted. |
| [`STRATEGY.md`](STRATEGY.md) | Detailed walkthrough of how the bot works: the estimator, the auction layer, the negotiation layer, and one parameter change that was reverted after real leaderboard evidence contradicted my own backtests. |
| [`RULES_SUMMARY.md`](RULES_SUMMARY.md) | A self-contained explanation of the game itself, for anyone reading this without prior context. |

The official engine and full rulebook belong to the QuantStorm organisers and
aren't reproduced here.

## Summary of the strategy

Every decision the bot makes — how to quote, what to bid, when to accept, when
to force — comes from one continuously updated estimate of `S`, built from my
own revealed coins plus whatever I can infer about my opponent's, from either
an exact peek (`FORESIGHT`) or their own honest opening quote. On top of that
sit an auction layer that shades bids below estimated value and prices two of
the five powers from my own self-play measurements rather than borrowed
numbers, and a negotiation layer that compares every offer against the
expected payoff of letting the round run to a forced fill instead of just
checking whether the current price looks profitable. Full detail, including
the one change I shipped, watched fail on the real leaderboard, and reverted,
is in [`STRATEGY.md`](STRATEGY.md).
