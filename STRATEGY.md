# STRATEGY.md — how the bot works

Everything the bot does traces back to one number: its current best estimate
of `S`. This file walks through how that estimate is built, how it drives the
auction, and how it drives the negotiation — then covers the one change I
shipped, watched fail on the real leaderboard, and reverted.

## 1. The estimator

Any coin — mine or my opponent's — that nobody has told me about is worth **0
on average**, since it's a fair `+1`/`-1` coin. That means I never need to
guess a specific unseen value; I only need to track *which* coins I actually
know something about. My own revealed coins I always know exactly
(`obs.k_mine`). For my opponent's revealed coins, I combine two sources and
trust whichever has told me more so far:

- **`FORESIGHT`**, when I hold it: an exact peek at some of the opponent's
  currently-revealed coins. In rounds 1–4 the power's cap (16 coins) actually
  covers their *entire* revealed hand, so it isn't a sample — it's the full
  truth for that round, and I keep it in memory even after the power itself
  wears off, since a coin that's been shown to me doesn't un-reveal.
- **Their own opening quote**, on rounds they're Maker: an honest Maker
  centres their two-sided quote on their own revealed sum, so the midpoint is
  a noisy read of it. I only trust the *first, untouched* quote of the round —
  later back-and-forth is contaminated by both sides posturing, and if the
  opponent also holds `FORESIGHT` that round, their quote is centred on *both*
  hands, so I back out my own known contribution before trusting it as a read
  of theirs.

One extra piece of bookkeeping: `TRANSFORM` can swap both players' entire
revealed-coin histories mid-deal, with nothing in the game state announcing
that it happened. I detect it by checking whether my own revealed coins still
start with what I saw last time I checked — if they don't, my hand was just
replaced, and every opponent-read gathered before that point describes coins
the opponent no longer holds. I wipe it and start reading them fresh.

## 2. The auction layer

Each power has a value, priced round-by-round (a power like `FORESIGHT` is
worth more later in the deal, when there's more to see; `SUBSTITUTE` is worth
less as fewer rounds remain to protect). In a first-price auction, bidding
your true estimate of that value wins you zero surplus on average — you pay
exactly what you think it's worth — so I deliberately bid a **shaded fraction**
of the estimated value, accepting that I'll lose some auctions in exchange for
paying less on the ones I win.

Two of the five powers' values (`FORESIGHT`, `SUBSTITUTE`) aren't the numbers
that ship with the starter code — I re-measured them myself: force-grant the
power to one seat of two identical bot clones for a single round, and average
that seat's PnL over many mirrored deals. Because the mirror cancels out every
other source of luck, the residual left over *is* the power's value. I then
blended that self-measured number 50/50 with the reference value, rather than
using either alone — self-play alone understates `FORESIGHT` specifically,
because it implicitly assumes the opponent quotes as honestly as I do, which a
real opponent won't always do.

Two defensive details in the bidding code: I cap every bid at the opponent's
maximum possible counter-bid plus one (`obs.te_theirs`, handed to me for free
each round) — paying more than that can never buy anything extra, so it's pure
waste. And I rescale my whole bid vector if its total would exceed my
remaining budget, because the engine's actual rule is to **zero the entire
bid** if the total doesn't fit — not rescale it for me — so a single
over-eager round could otherwise cost me every auction that round instead of
just the one I couldn't really afford.

## 3. The negotiation layer

As Maker, I quote at the **narrowest legal width**, centred on my current `S`
estimate — an honest quote breaks even on the maker-obligation rule regardless
of width, but every tick of extra width above the floor costs a fixed penalty,
so there's no benefit to being wider.

As Taker (or on later turns as either side), I don't just check whether the
current bid or ask looks profitable — I compare it against what I'd expect to
get if the round instead ran all the way to a forced fill. That comparison
uses my own residual uncertainty about `S` and accounts for which side of the
forced-fill price shift (from powers like `TRICK_ROOM`/`STEALTH_ROCK`) I'd
actually be on if it got there. Only when the current offer beats that
fallback do I accept; otherwise I counter — narrowing the range as required,
but centred to make the eventual forced-fill outcome as good for me as
possible if it comes to that.

On the very last turn, the choice isn't "accept, or continue negotiating" —
countering here *is* what triggers the forced fill, and locks me in as the
seller regardless of price. So that turn is a direct three-way comparison
(buy now, sell now, or force) rather than the same rule as every other turn.

## 4. One change I shipped, then reverted

A parameter sweep against my own 7-bot private sparring battery said shading
bids down to **35%** of estimated value beat my existing **60%** by a clear,
consistent margin across every seed I tried. I shipped it — and the real
practice leaderboard score *dropped* against the actual hidden opponent pool
(88.04 → 86.59), the opposite of what my own backtests predicted.

That's real evidence, not a synthetic proxy, so I reverted to 60%. The lesson
I took from it: seven home-built sparring bots aren't a reliable stand-in for
the real opponent pool for a parameter this sensitive to exactly how opponents
bid. A change that looks like a clean win in a private battery can still lose
for real — so from that point on, I preferred changes justified by the rules
themselves (how forced fills are priced, what persists across rounds, what
survives being replayed under tournament isolation) over numbers that only
looked good against opponents I'd built myself.
