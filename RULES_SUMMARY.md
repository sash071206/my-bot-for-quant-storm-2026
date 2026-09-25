# RULES_SUMMARY.md — Divided Oracle, explained from scratch

This explains the game well enough to follow `STRATEGY.md` without having read
the organisers' rulebook. It describes public rules only, in my own words —
not the engine's source code.

## The core idea

Two bots play a **two-player, zero-sum game of incomplete information**.

A hidden number `S` is the sum of **40 coins**, each independently `+1` or
`-1`. You hold 20 of them, your opponent holds the other 20 — so
`S = (sum of your 20) + (sum of their 20)`, and `S` is always an even number.

Neither player ever sees the other's coins directly. What you *do* get, each
round, is 4 more of your **own** coins revealed to you — so after 5 rounds
you've seen all 20 of your own, and (by default) none of theirs.

At the very end, `S` is revealed and every contract from the deal settles at
once. If you're long (bought) below `S`, or short (sold) above it, you profit
— your opponent loses exactly what you gain.

## One deal, five rounds

Each round follows the same pattern:

```
4 new coins revealed  →  blind auction on one "power"  →  negotiation (up to 6 turns)  →  1 contract
```

One player is **Maker** for the round (opens the negotiation with a two-sided
quote); the other is **Taker**. Maker/Taker roles rotate across the five
rounds of a deal.

Every deal is also played a second time as a **mirror**: the same 40-coin
vector, but with the two hands swapped and Maker/Taker roles inverted. This is
purely a fairness device — both bots end up playing both hands from both
seats, so no result depends on who happened to be dealt what.

## The auction: five "powers"

Each round, **one power** is drawn at random and put up for a **blind,
simultaneous first-price auction** — both bots submit a bid at once, the
higher bid wins and pays exactly what it bid, the loser pays nothing. You
start each deal with a shared **24-point budget** ("Tactical Energy") that
must last all five rounds — it doesn't refill between rounds or carry over
between deals.

| Power | What it does |
|---|---|
| `FORESIGHT` | Secretly shows you some of your opponent's *already-revealed* coins for that round only. |
| `TRICK_ROOM` | If this round ends in a forced fill, shifts the price in your favour. |
| `SUBSTITUTE` | Caps your loss on this round's contract; profit stays uncapped. |
| `STEALTH_ROCK` | Like `TRICK_ROOM`, but persists for the rest of the deal once won. |
| `TRANSFORM` | Gives you the *option* to swap your entire 20-coin hand with your opponent's. The power is used up whether you swap or not. |

Winning an auction is public — your opponent learns you hold the power and
what you paid — but what the power actually shows you stays private.

## The negotiation

The Maker opens with a two-sided quote `(bid, ask)`, choosing the width within
rules that tighten as the deal progresses (round 1 allows the widest spread,
round 5 the narrowest). From there, the two sides alternate for up to 6 turns:
accept the current bid or ask, or counter with a tighter range.

If nobody has accepted by the final turn, the contract **auto-executes at the
midpoint** of whatever range is left — a "forced fill." Whoever quoted last
becomes the seller, and countering instead of accepting on that very last turn
costs a small fee paid to the other side.

## Scoring

The tournament runs up to three stages: a **gate round** (beat a hidden
baseline bot or you're out), an optional **Swiss cut** for large fields, and a
**round robin** where every surviving bot plays every other. In the round
robin, your score is simply the **sum of your PnL across every match** — no
normalisation, no adjustment for opponent strength. Every matchup is repeated
the same fixed number of times for every pairing, purely to reduce the
influence of luck, not to react to how anyone is performing.

## Why this reduces to two skills

1. **Pricing** — estimating `S` better than your opponent, from what you've
   revealed to yourself plus anything you can infer about them.
2. **Bidding** — knowing what each power is actually worth to you *this
   round*, and not overpaying for it.

`STRATEGY.md` walks through how my bot approaches both.
