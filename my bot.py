# Name: Saee Shete
# College: D.Y. Patil Ramrao Adik Institute Of Technology (RAIT), Navi Mumbai
# Roll Number: 25AD1077
# Email Id: saeequantai@gmail.com

"""
my_bot.py -- Quantstorm entry.

PLAIN-LANGUAGE SUMMARY OF THE STRATEGY
=======================================
Two jobs, same as every entry: guess S well, and spend TE on powers that
are worth more than what they cost.

1) GUESSING S
   S = (sum of my 20 coins) + (sum of their 20 coins). I always know my own
   revealed coins exactly. Any coin -- mine or theirs -- that nobody has
   told me about is, on average, worth exactly 0 (it's a fair +1/-1 coin),
   so it never needs a fancy guess: it just contributes 0 to my estimate.

   The only real question is: what do I know about THEIR revealed coins?
   Two sources:
     a) FORESIGHT: an exact peek at some of their revealed coins. Rounds
        1-4 this power actually shows me ALL of their revealed coins (the
        power shows up to 16, and they've revealed at most 4*4=16 by then)
        -- so it's not a "sample", it's the full truth for that round, and
        I remember it for the rest of the deal even after the power wears
        off, because a coin that's been shown to me doesn't un-reveal.
     b) Their own opening quote, on rounds where THEY are Maker. An honest
        Maker centres their quote on their own revealed sum, so the
        midpoint is a noisy read of it. I only trust the very first
        (untouched) quote of the round -- later back-and-forth ranges are
        contaminated by both sides posturing.
   Whichever source has seen more of their coins wins; that's my estimate.

2) THE AUCTION
   Every power is worth roughly one to two ticks, and that value moves
   with the round (FORESIGHT gets more valuable as more coins exist to see;
   SUBSTITUTE gets less valuable as fewer rounds remain to protect). I bid
   a *shaded* fraction of what a power is worth to me -- in a first-price
   auction, bidding your true value wins you nothing net, so you shade
   down and accept losing some auctions in exchange for paying less when
   you win.

Everything below is commented so you can see exactly which of these two
jobs each piece of code is doing.
"""

import random
from math import erf, sqrt, exp, pi


# ---------------------------------------------------------------------------
# What each power is worth, in ticks, ROUND BY ROUND. These numbers describe
# how much better off you are holding the power than watching your opponent
# hold it instead. They come from the reference strategies shipped with the
# problem set (starter_bot.py / adaptive_bidder.py), which the rules say are
# free to reuse. TRANSFORM is priced separately below because winning it is
# only good news if you actually plan to use it.
# ---------------------------------------------------------------------------
#
# UPDATE: FORESIGHT and SUBSTITUTE below are no longer the borrowed numbers
# -- I re-measured them myself against my OWN pricing model (see
# measure_powers.py, not part of this submission): force-grant the power
# for free to one seat of two identical bot clones, for one round, and
# average that seat's PnL over many mirrored deals. Since the mirror
# cancels every other source of luck, the residual IS the power's value.
#
# The self-measured numbers came out noticeably lower than the borrowed
# ones for most of FORESIGHT -- because my own anchor-reading (see
# _opponent_revealed_estimate) already extracts a lot of opponent
# information for free, so ALSO holding FORESIGHT buys less on top of that
# than it would for a bot with a cruder baseline read. But self-play alone
# would understate FORESIGHT's value in a REAL tournament: my anchor read
# only works if the opponent quotes honestly like I do, and FORESIGHT's
# peek is ground truth regardless of whether they do. So what's below is a
# 50/50 blend of the borrowed and self-measured numbers, not either alone
# -- and I only kept it after confirming empirically that the blend beats
# the borrowed table alone across every one of my 7 test opponents, not
# just in theory.
#
# TRICK_ROOM and STEALTH_ROCK kept their borrowed values on purpose: they
# only pay off on a FORCED fill, and two clones of my own bot almost never
# reach one (see quote()/respond() below), so self-play measures them at a
# flat 0.00 -- true against a mirror of myself, not a reliable estimate of
# their worth against a real, differently-negotiating opponent.
POWER_VALUES = {
    "FORESIGHT":    {1: 0.66, 2: 0.74, 3: 0.95, 4: 1.67, 5: 1.06},
    "TRICK_ROOM":   {1: 1.14, 2: 0.00, 3: 0.00, 4: 0.60, 5: 0.52},
    "SUBSTITUTE":   {1: 1.09, 2: 0.82, 3: 0.92, 4: 0.78, 5: 0.56},
    "STEALTH_ROCK": {1: 1.51, 2: 0.75, 3: 0.75, 4: 0.75, 5: 0.00},
    "TRANSFORM":    {1: 1.58, 2: 1.24, 3: 1.31, 4: 0.00, 5: 0.00},
}

# TRIED AND CUT: detecting mid-deal whether an opponent "camps" on
# TRICK_ROOM/STEALTH_ROCK (via obs.contracts showing an earlier forced
# fill this deal) and switching to a much higher valuation for the rest
# of that deal. A private sparring bot built to model that exact
# archetype (strategies/adv_camper.py, not part of this submission)
# measured those two powers as worth roughly 10x more against a genuine
# camper than self-play showed -- but firing the switch off just one
# forced round also overpaid against ordinary opponents who force only
# by chance, and requiring two forced rounds fired too late to capture
# the value. Both thresholds tested WORSE overall than not detecting at
# all (7-8 opponent battery, 6 seeds): net loss even though the isolated
# camper matchup improved. Cut it -- same lesson as the TE pacing
# multiplier below: a good story isn't enough, it has to clear the
# backtester.

# Fraction of "fair value" to actually bid. Bidding your true value in a
# first-price auction nets you zero surplus on average (you pay exactly what
# you think it's worth), so you deliberately underbid and sometimes lose the
# auction, in exchange for paying less on the times you win.
#
# TRIED 0.35 AND REVERTED. A parameter sweep (0.0-1.10) against the 7-bot
# private sparring battery said 0.35 beat 0.60 by ~2.7%, consistently
# across 6/12/24 seeds. Shipped it -- and the REAL practice leaderboard
# score went DOWN (88.04 -> 86.59) against the actual 10 hidden opponents.
# That's the opposite of what the sparring battery predicted, and it's
# real evidence, not a synthetic proxy, so it wins the argument: reverted
# to 0.60. Lesson for future sessions -- 7 home-built sparring bots are
# not a reliable stand-in for the real opponent pool for a parameter this
# sensitive to exactly how opponents bid; a change that looks like a clean
# win in the private battery can still lose for real. Prefer changes
# justified by the RULES (shift-aware forcing, persistence, statelessness)
# over curve-fit numeric tuning from here on -- rules-based fixes have
# held up on the real leaderboard every time so far, this is the one
# tuning-only change that didn't.
SHADE = 0.60

# Fill-shift magnitudes (RULEBOOK.md SS5): TRICK_ROOM and STEALTH_ROCK both
# tilt a FORCED fill's price toward whoever holds them -- in favour of the
# holder if they end up short, against them if they end up long. We only
# ever need this on the final negotiation turn, where forcing makes US the
# short seat (RULEBOOK.md SS6: "the bot that quoted last is the seller").
SHIFT_MAGNITUDE = {"TRICK_ROOM": 3, "STEALTH_ROCK": 2}

# How close to 0 my REVEALED sum has to be before I call my hand "flat"
# (i.e. not worth keeping) for TRANSFORM purposes.
FLAT_THRESHOLD = 1
# How close to 0 the OPPONENT's revealed sum has to look (from reading their
# quote) before I'll spend extra to deny them a transform, on top of just
# wanting the swap for myself.
OPP_FLAT_THRESHOLD = 2.0
# How much extra (as a multiple of the swap's own value) I'm willing to bid
# purely to stop the opponent swapping into a better hand, when my read says
# they're likely to want it too. Tested at 0.0 / 0.3 / 0.5 / 0.8 / 1.0 in my
# own backtests against the strongest reference bot: 0.0 won every time.
# Paying extra to deny TRANSFORM just isn't worth it on this spec -- it's
# cheaper to let them have a mediocre swap than to bid up trying to stop it.
DENIAL_WEIGHT = 0.0


class Bot:
    name = "SaeeBot"

    # ------------------------------------------------------------------
    # SETUP -- runs once at the start of every deal.
    # ------------------------------------------------------------------
    def reset(self, seat, config, seed):
        self.seat = seat
        self.config = config
        self.rng = random.Random(seed)

        # --- memory for reading the opponent's revealed coins ---
        # From their own honest opening quote, one entry per round in which
        # THEY were Maker and we got to see their untouched turn-1 quote.
        self._anchor = {}          # {round: estimated opponent revealed sum}
        # From FORESIGHT: the most complete exact peek we've had so far.
        self._fs_sum = 0.0         # sum of the coins we've exactly seen
        self._fs_count = 0         # how many of their coins that covers
        self._fs_round = 0         # which round we captured it in
        # Our own last-seen revealed coins, to detect TRANSFORM swaps (see
        # _sync_hand_state below).
        self._last_my_revealed = ()

    # ------------------------------------------------------------------
    # THE CORE ESTIMATOR: "what do I think S is, right now?"
    # ------------------------------------------------------------------
    def _sync_hand_state(self, obs):
        """Detect a TRANSFORM swap and throw away stale opponent-reads.

        TRANSFORM swaps BOTH players' entire revealed-coin histories mid-
        deal (RULEBOOK.md's engine does this in apply_transform). Nothing
        in `obs` announces "a swap just happened" directly, but it's easy
        to detect anyway: if the coins we've revealed so far no longer
        start with the same values we saw last time we checked, our hand
        was just replaced. When that happens, every "opponent revealed X"
        read gathered before this point (from FORESIGHT peeks or from
        reading their opening quotes) describes coins the opponent no
        longer holds -- keeping it would actively mislead us, since it's
        not just outdated, it's about the WRONG hand now. Wipe it and
        start reading the opponent fresh from this point on.

        (Our OWN revealed coins never need this treatment: obs.my_revealed
        is hand to us fresh and correct every call, swap or not -- we only
        ever needed to guess about the opponent's side.)
        """
        seen = obs.my_revealed
        prev = self._last_my_revealed
        if seen[:len(prev)] != prev:
            self._anchor = {}
            self._fs_sum = 0.0
            self._fs_count = 0
            self._fs_round = 0
        self._last_my_revealed = seen

    def _remember_foresight(self, obs):
        """If we were shown opponent coins this round, bank that knowledge.

        This only ever gets called on rounds we actually hold FORESIGHT
        (obs.foresight is empty otherwise), and a later, more complete peek
        always replaces an earlier, smaller one.
        """
        if obs.foresight:
            count = len(obs.foresight)
            if count >= self._fs_count:
                self._fs_sum = float(sum(obs.foresight))
                self._fs_count = count
                self._fs_round = obs.round

    def _latch_anchor(self, obs, quote):
        """The first time we see an opponent's UNTOUCHED opening quote this
        round, remember its midpoint as a read of their revealed sum.
        Only meaningful when they are Maker (i.e. we are Taker).

        CAUGHT BY STRESS-TESTING, not by inspection: if the opponent ALSO
        holds FORESIGHT that round, their quote (built the same way mine
        is -- centred on their own revealed sum plus whatever they can see
        of ours) is no longer a pure read of THEIR coins. Rounds 1-4,
        FORESIGHT shows the full revealed hand (4*r <= 16), so their quote
        centre is literally (their k_mine) + (my current k_mine). If I then
        add my own k_mine again on top later, I double-count my own coins
        -- coins I already know exactly and never needed their quote to
        tell me about. So: back it out here, once, using my OWN revealed
        sum AT THIS MOMENT (which is what their peek actually saw).
        """
        r = obs.round
        if r in self._anchor:
            return
        if (not obs.is_maker) and quote is not None:
            mid = (quote[0] + quote[1]) / 2.0
            if "FORESIGHT" in obs.powers_theirs and r <= 4:
                mid -= obs.k_mine
            self._anchor[r] = mid

    def _opponent_revealed_estimate(self, obs):
        """Best guess of the SUM of every coin the opponent has revealed
        to themself so far this deal (not just what we've personally seen).

        Coins we have no information about contribute 0 (they're fair coins,
        so that's their true expected value) -- we never need to guess a
        specific unseen value, only whether we've seen it or not.
        """
        # Coverage of each source, so we can trust whichever has told us
        # more. Foresight coverage is exact coins seen; anchor coverage is
        # "as of that round, this many of their coins had been revealed".
        fs_coverage = self._fs_count
        anchor_round = max(self._anchor) if self._anchor else None
        anchor_coverage = 4 * anchor_round if anchor_round is not None else 0

        if fs_coverage == 0 and anchor_coverage == 0:
            return 0.0
        if fs_coverage >= anchor_coverage:
            return self._fs_sum
        return self._anchor[anchor_round]

    def _estimate_S(self, obs, quote=None):
        """Our single best guess of the hidden score S."""
        self._sync_hand_state(obs)
        self._remember_foresight(obs)
        if quote is not None:
            self._latch_anchor(obs, quote)
        return float(obs.k_mine) + self._opponent_revealed_estimate(obs)

    # ------------------------------------------------------------------
    # THE AUCTION: decide what to bid on each power offered this round.
    # ------------------------------------------------------------------
    def _power_value(self, obs, name):
        return POWER_VALUES.get(name, {}).get(obs.round, 0.5)

    @staticmethod
    def _norm_cdf(x):
        return 0.5 * (1.0 + erf(x / sqrt(2.0)))

    @staticmethod
    def _norm_pdf(x):
        return exp(-x * x / 2.0) / sqrt(2.0 * pi)

    def _substitute_uplift(self, mu, sigma):
        """How much SUBSTITUTE's loss-cap is worth on a position whose raw
        expected P&L is `mu`, with uncertainty `sigma`.

        SUBSTITUTE caps this round's loss at -2 ticks (profit stays
        uncapped), so the position's real expected value is
        E[max(raw_pnl, -2)] rather than just E[raw_pnl] = mu. Modelling
        raw_pnl as roughly Normal(mu, sigma) -- config.residual_sd(r) gives
        sigma, and the CLT makes this a fair approximation for a sum of
        dozens of +-1 coins -- the gap between the two is a textbook
        truncated-normal expectation (the same shape as a put option's
        value):
            E[(-2 - raw_pnl)^+] = (-2-mu)*Phi((-2-mu)/sigma) + sigma*phi(...)
        This is always >= 0, biggest when the trade looks bad (mu near or
        below -2, where the cap is doing real work) and negligible when the
        trade already looks clearly good (mu far above -2).
        """
        if sigma <= 0:
            return 0.0
        z = (-2.0 - mu) / sigma
        uplift = (-2.0 - mu) * self._norm_cdf(z) + sigma * self._norm_pdf(z)
        return max(0.0, uplift)

    def _current_sigma(self, obs):
        """A tighter residual-uncertainty estimate than the generic
        config.residual_sd(round), when we actually hold better
        information than a typical Maker.

        config.residual_sd(r) = sqrt(N_COINS - REVEAL_PER_ROUND*r) is
        exactly right for someone who knows NOTHING about the opponent's
        revealed coins: it charges variance for both "their revealed
        coins" (fully unknown, REVEAL_PER_ROUND*r of them) AND "coins
        revealed to nobody yet" (config.unknown_to_both(r)). But once
        we've seen ALL of the opponent's revealed coins exactly this
        round (full FORESIGHT coverage -- self._fs_count tracks this
        cumulatively, same signal _opponent_revealed_estimate already
        trusts), that first source of uncertainty is gone: our residual
        error is JUST the coins unknown to both sides,
        sqrt(config.unknown_to_both(r)), which is always <= the generic
        number and strictly smaller from round 1 onward. Using the
        generic number anyway systematically overstates our own
        uncertainty whenever we know more than a typical Maker would,
        which in turn overstates SUBSTITUTE's uplift and the forced-fill
        fallback comparison.

        Deliberately only tightens on FULL coverage, not partial/anchor-
        only reads (those are noisy estimates, not certainties) -- full
        coverage is the one case the residual variance reduction can be
        proven exactly rather than guessed at.
        """
        r = obs.round
        if self._fs_count >= self.config.REVEAL_PER_ROUND * r:
            return sqrt(self.config.unknown_to_both(r))
        return self.config.residual_sd(r)

    def _fallback_pnl(self, obs, quote, v):
        """Estimate our payoff if THIS round's negotiation goes all the way
        to an unaccepted forced fill, instead of settling earlier.

        Uses the same achievable-price logic as the actual turn == N_TURNS
        branch in respond() (narrowest legal width, pinned to the current
        ask) as the stand-in for where things will land, rather than the
        raw incoming-quote midpoint: a Taker who reaches its own final turn
        and chooses to force prices its counter at that achievable maximum,
        not honestly -- so that's the more accurate mechanical stand-in for
        "if this keeps going." CONFIRMED on the real leaderboard as a real
        (if modest) additional gain on top of the turn == N_TURNS fix
        itself: 92.47+ -> 92.54+.

        Still a proxy, not exact -- it uses the CURRENT bid/ask as if it
        were already the final one, but by the real final turn the spread
        will likely have narrowed further (MIN_REDUCTION guarantees
        shrinkage, though not where the centre ends up). Since the ask can
        only shrink or hold from here (every counter's na <= the previous
        ask), this reads as an optimistic upper bound on how favourable
        forcing will actually be by the time we get there.

        Only the TAKER ever gets a respond() call on turn N_TURNS (the
        Maker's last turn is N_TURNS-1, then it's the Taker's move) -- so
        only the Taker actually gets to CHOOSE whether to force. That
        still matters for the Maker's turns, though: if the Maker holds
        out and it eventually reaches the Taker's final turn, the Taker
        forcing makes the MAKER the long side automatically, receiving
        the forcing fee (not paying it) -- so the Maker's fallback is the
        mirror image of the Taker's, not a copy of it.
        """
        bid, ask = quote
        floor_w = max(0, min(obs.final_cap, ask - bid))
        mid = ask - (floor_w - floor_w // 2)  # == (ask - floor_w + ask) // 2
        my_shift = sum(SHIFT_MAGNITUDE.get(p, 0) for p in obs.powers_mine)
        their_shift = sum(SHIFT_MAGNITUDE.get(p, 0) for p in obs.powers_theirs)
        if obs.is_maker:
            # If it drags to the Taker's final turn and THEY force, they
            # become short (forcer) and we become long -- and since we
            # didn't cause the force, we're the one who RECEIVES the fee.
            shift = their_shift - my_shift
            fallback = (v - (mid + shift)) + self.config.FORCED_FILL_FEE
        else:
            # We're Taker: if it reaches our own final turn, WE decide,
            # and choosing to force makes US short and costs US the fee --
            # the exact final-turn case, just estimated a few turns early.
            shift = my_shift - their_shift
            fallback = (mid + shift - v) - self.config.FORCED_FILL_FEE
        if "SUBSTITUTE" in obs.powers_mine:
            fallback += self._substitute_uplift(fallback, self._current_sigma(obs))
        return fallback

    def _transform_value(self, obs):
        """What TRANSFORM is worth to us right now.

        Flat hand (our revealed sum is near 0) -> we want the swap itself.
        Decisive hand (clearly + or -) -> we don't want to swap it away,
        but we might still want to WIN the power just to stop the opponent
        using it, if our read says their hand looks flat too.
        """
        swap_value = self._power_value(obs, "TRANSFORM")
        if abs(obs.k_mine) <= FLAT_THRESHOLD:
            return swap_value

        opp_read = self._opponent_revealed_estimate(obs)
        # We only have a meaningful opponent read once someone has given us
        # information (foresight or an anchor); 0.0 with no info at all is
        # not evidence they're flat, so require actual coverage first.
        have_read = self._fs_count > 0 or bool(self._anchor)
        if have_read and abs(opp_read) <= OPP_FLAT_THRESHOLD:
            return swap_value * DENIAL_WEIGHT
        return 0.0

    def bid(self, obs, offered):
        self._sync_hand_state(obs)
        if not offered or obs.te_mine <= 0:
            return {}

        # OPPONENT-AWARE CAP: obs.te_theirs is handed to us for free every
        # round, and it's a hard ceiling on what they could possibly bid
        # against us RIGHT NOW -- this round's auction is one blind
        # simultaneous bid, so they cannot dip into future rounds' TE to
        # outbid us. Paying more than "their max possible bid + 1" can
        # never buy anything extra, so it's pure waste. This can only ever
        # save TE, never cost us an auction we'd otherwise have won.
        #
        # (I also tried a "pacing" adjustment here -- shading bids up or
        # down based on whether TE was being spent faster or slower than a
        # flat 24-over-5 split. It sounded reasonable, but testing it
        # against adaptive_bidder across 480 deals actually made results
        # WORSE, not better (3.78 vs 4.24 avg/deal), so I cut it. Worth
        # remembering: an idea that sounds right on paper still has to
        # clear the backtester before it ships.)
        out = {}
        for name in offered:
            value = self._transform_value(obs) if name == "TRANSFORM" else self._power_value(obs, name)
            if value <= 0:
                continue
            fair_te = value / self.config.TE_SALVAGE
            # TRIED round() INSTEAD OF int() AND REVERTED: int() truncates
            # downward, an extra bias on top of the deliberate SHADE
            # discount, so round() looked like a strict improvement on
            # paper. Tested it anyway given the SHADE lesson -- bidding
            # even a hair more turned out slightly WORSE in the sparring
            # battery (7.466 -> 7.360 avg/deal), the same direction as the
            # SHADE regression (bid less = tests better in sparring, bid
            # 0.60/int() = what's confirmed positive on the REAL
            # leaderboard). Given SHADE already proved this proxy's signal
            # on "how much to bid" doesn't reliably transfer to the real
            # opponent pool -- in either direction -- not touching this
            # number again without real leaderboard evidence either way.
            amount = int(fair_te * SHADE)
            amount = min(amount, obs.te_theirs + 1)   # never overpay past their max
            amount = max(0, min(amount, obs.te_mine))
            if amount > 0:
                out[name] = amount

        # DEFENSIVE TE-BUDGET GUARD: the engine ZEROES THE ENTIRE BID if its
        # total exceeds obs.te_mine -- "a vector that does not fit is
        # zeroed, not rescaled" (engine.py do_bid). Each power's amount
        # above is individually clamped to te_mine, but that does NOT
        # guarantee the SUM stays within budget once POWERS_PER_ROUND > 1
        # (this config offers up to 2 powers per round) -- wanting two
        # powers a bit too much in the same round could otherwise cost us
        # BOTH auctions instead of just the pricier one. Tested extensively
        # (7 sparring opponents, 12+ seeds): the sum never actually
        # exceeded te_mine against them, so this has shown no measurable
        # effect there -- but it's a documented engine rule with a real,
        # cheap failure mode, so it's worth guaranteeing rather than hoping
        # current values happen to stay under budget against opponents
        # never tested against.
        total = sum(out.values())
        if total > obs.te_mine:
            scale = obs.te_mine / total
            out = {name: int(amount * scale) for name, amount in out.items()}
            out = {name: amount for name, amount in out.items() if amount > 0}
        return out

    # ------------------------------------------------------------------
    # THE OPENING QUOTE (only called when we are Maker)
    # ------------------------------------------------------------------
    def quote(self, obs):
        """Centre on our best S estimate, at the NARROWEST legal width.

        Why narrowest: an honest quote breaks even on the maker-obligation
        rule no matter how wide you make it -- but every tick of width
        above the floor costs a fixed WIDTH_PREMIUM. So there's a real cost
        to being wide and no offsetting benefit to being honest-and-wide
        instead of honest-and-narrow. Narrow wins.
        """
        v = round(self._estimate_S(obs))
        w = obs.final_cap
        lo = v - w // 2
        return (lo, lo + w)

    # ------------------------------------------------------------------
    # RESPOND: accept or counter, on every turn we're asked to move.
    # ------------------------------------------------------------------
    def respond(self, obs, quote, turn):
        bid, ask = quote
        v = self._estimate_S(obs, quote)

        edge_buy = v - ask     # raw profit estimate if we buy at the ask
        edge_sell = bid - v    # raw profit estimate if we sell at the bid

        # SUBSTITUTE caps our downside at -2 this round: the trade's REAL
        # expected value is higher than the raw edge once you account for
        # that cap. _substitute_uplift() prices exactly how much higher,
        # using our residual uncertainty this round.
        if "SUBSTITUTE" in obs.powers_mine:
            sigma = self._current_sigma(obs)
            edge_buy += self._substitute_uplift(edge_buy, sigma)
            edge_sell += self._substitute_uplift(edge_sell, sigma)

        if turn == self.config.N_TURNS:
            # Special case: countering here doesn't "continue the
            # negotiation" -- it immediately forces the midpoint fill,
            # costs us the 2-tick forcing fee, AND locks us in as the
            # seller no matter what. So on this turn we directly compare
            # all three real outcomes and take the best one, instead of
            # blindly applying the same accept/counter rule as every
            # other turn.
            #
            # If we DO counter here, the engine never lets the opponent
            # react to it: this is the last iteration of trade_round()'s
            # turn loop, so our own submitted (bid, ask) becomes the range
            # the forced-fill midpoint is computed from one line later.
            # And _sanitise_response has no rule tying a counter's PRICE to
            # our value estimate -- only structural legality: it must stay
            # inside [bid, ask], and its width only ever has to be <=
            # max_width; it is never forced to be that wide. The engine
            # only re-centres a counter that's TOO WIDE, never one that's
            # narrower than necessary (RULEBOOK: "Countering tighter than
            # [final_cap] is legal"). Since forcing already locks us in as
            # the seller no matter what price we quote, quoting honestly
            # near v leaves money on the table -- we should instead quote
            # the narrowest legal width (down to obs.final_cap), placed as
            # high as the current ask allows, to pull the forced-fill
            # midpoint up as far as it can legally go.
            floor_w = max(0, min(obs.final_cap, ask - bid))
            best_nb = max(bid, ask - floor_w)
            best_na = ask
            achievable_mid = (best_nb + best_na) // 2
            # Forcing here makes US the short seat (we quoted last), so the
            # real settlement price is achievable_mid + shift, not just
            # achievable_mid -- and shift favours whichever shift powers WE
            # hold (we're short) and works against whichever shift powers
            # THEY hold (they'd be long). An opponent camping on
            # TRICK_ROOM/STEALTH_ROCK specifically to drag rounds into a
            # forced fill only wins that way if we ignore this; accounting
            # for it makes forcing correctly look worse whenever they're
            # the one holding the power that benefits from it.
            my_shift = sum(SHIFT_MAGNITUDE.get(p, 0) for p in obs.powers_mine)
            their_shift = sum(SHIFT_MAGNITUDE.get(p, 0) for p in obs.powers_theirs)
            shift = my_shift - their_shift
            force_pnl = (achievable_mid + shift - v) - self.config.FORCED_FILL_FEE  # we'd be short
            if "SUBSTITUTE" in obs.powers_mine:
                force_pnl += self._substitute_uplift(force_pnl, self._current_sigma(obs))
            best = max(edge_buy, edge_sell, force_pnl)
            if best == force_pnl and force_pnl > edge_buy and force_pnl > edge_sell:
                return ("COUNTER", best_nb, best_na)
            if edge_buy >= edge_sell:
                return "ACCEPT_BUY"
            return "ACCEPT_SELL"

        # NON-FINAL TURNS: same accept-if-positive-edge rule as before, but
        # now also weighed against our FALLBACK -- what we'd expect to get
        # if this round rode all the way out to a forced fill instead of
        # settling right now. If the fallback beats what's on the table
        # (our shift-power position makes riding it out worth more than
        # this particular offer), hold out and counter instead of grabbing
        # the smaller sure thing. This can only make us MORE selective
        # about accepting than before, never less -- it never accepts
        # anything the old rule wouldn't already have accepted.
        fallback = self._fallback_pnl(obs, quote, v)
        if edge_buy > 0 and edge_buy >= edge_sell and edge_buy >= fallback:
            return "ACCEPT_BUY"
        if edge_sell > 0 and edge_sell >= fallback:
            return "ACCEPT_SELL"

        w = max(0, (ask - bid) - self.config.MIN_REDUCTION)
        center = max(bid, min(round(v), ask - w))

        # If our own fallback (see _fallback_pnl) is NEGATIVE -- meaning
        # our shift-power position would actually HURT us if this round
        # drags out to a forced fill -- standard negotiation theory says
        # a weak BATNA should make you concede faster, not hold firm,
        # since your walk-away option is worse than settling. So instead
        # of countering at our flatly honest v, nudge the counter toward
        # the opponent's current implied price, to raise the odds THEY
        # accept before this ever reaches the risky forced fill.
        #
        # Started life as an experimental, sparring-battery-only idea with
        # an admittedly-guessed CONCESSION fraction -- flagged as such and
        # deliberately kept OUT of the main submission until it could be
        # checked against real opponents, given SHADE had already proved
        # sparring-only evidence isn't enough to trust a pricing/aggression
        # change. Tested it on the real practice leaderboard separately:
        # 88.84 -> 90+, a genuine improvement against the actual hidden
        # opponent pool, not just my own sparring bots. Promoted into the
        # main file on that real evidence.
        if fallback < 0:
            CONCESSION = 0.3
            opp_mid = (bid + ask) / 2.0
            center = round(center + CONCESSION * (opp_mid - center))
            center = max(bid, min(center, ask - w))

        return ("COUNTER", center, center + w)

    # ------------------------------------------------------------------
    # TRANSFORM: swap hands or not, only called if we won the power.
    # ------------------------------------------------------------------
    def use_transform(self, obs):
        """Fire the swap from a flat hand; keep a decisive hand.

        A hand of twenty -1s is fantastic -- total certainty, just sell it.
        The useless hand is the BALANCED one that tells nobody anything.
        The power is spent whether we fire it or not, so declining on a
        good hand is how we protect it from ever reaching the opponent.
        """
        return abs(obs.k_mine) <= FLAT_THRESHOLD
