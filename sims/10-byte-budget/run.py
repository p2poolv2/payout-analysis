#!/usr/bin/env python3
"""Count cap or byte budget? The firmware limit is in bytes and payout scripts
differ in size (31 to 43 bytes), so a count cap has to assume the largest
script for every output. This compares a count of 13 taproot-size outputs
with a byte budget of the same size (559 bytes) under several script mixes.

Both rules pay the exact head and share the remainder among the winners.
"Per-byte" prizes are proportional to output size. "Equal-prize" uses one
prize size. The offset law in byte_draw keeps both unbiased."""
import sys
import pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "lib"))
import numpy as np
from payout_model import (get_population, miner_stats, marginals, spec, byte_rule,
                          byte_draw, BLOCKS_PER_DAY, CAP_OLD, S19)

BUDGET = CAP_OLD * 43          # 559 bytes
BATCHES, BATCH_SIZE = 20, 1000


def cap_variance(w, count):
    """Sum of per-miner payout variances for the adaptive count rule."""
    return (marginals(w, *spec(w, count, "adaptive"))["ex2"] - w**2).sum()


def wait(w, s, lam, x, size, per_byte):
    """Replace the smallest miner by a miner of weight x, as in miner_stats."""
    w = np.r_[w[:-1] * ((1 - x) / w[:-1].sum()), x]
    s = np.r_[s[:-1], size]
    exact, p, _ = byte_rule(w, s, BUDGET, per_byte)
    if exact[-1] or not per_byte:
        return 1 / (lam * p[-1])

    # The new offset density is bytes hit / mean bytes hit. Average it on
    # the tagged miner's interval, shuffling ties exactly as in byte_draw.
    rng = np.random.default_rng(10)
    n = 4096
    s, p = s[~exact], p[~exact]
    tied = p[:-1][s[:-1] == size]
    before = rng.random((n, len(tied))) < rng.random((n, 1))
    u = (p[s > size].sum() + before @ tied + rng.random(n) * p[-1]) % 1
    widths = np.unique(s)
    used = sum(delta * np.ceil(p[s >= width].sum() - u)
               for width, delta in zip(widths, np.diff(widths, prepend=0)))
    return 1 / (lam * p[-1] * used.mean() / (p @ s))


def sizes(rng, w, name):
    s = np.full(len(w), 31.0)
    order = np.argsort(-w)
    if name == "top 10 on 43-byte multisig, rest P2WPKH":
        s[order[:10]] = 43
    elif name == "30% of miners on taproot, rest P2WPKH":
        s[rng.random(len(w)) < 0.30] = 43
    elif name == "60% P2WPKH, 15% P2SH, 10% P2PKH, 15% taproot":
        r = rng.random(len(w))
        s[r > 0.60] = 32
        s[r > 0.75] = 34
        s[r > 0.85] = 43
    elif name == "everyone on taproot":
        s[:] = 43
    return s


def main():
    rng = np.random.default_rng(77)
    w, _, _ = get_population("mainnet")
    lam = BLOCKS_PER_DAY["mainnet"]
    baseline = cap_variance(w, CAP_OLD)
    p0 = np.exp(-365 * lam * miner_stats(w, S19, CAP_OLD, "adaptive")["p_pay"])
    risks = [(f"count cap {CAP_OLD}, any mix", "equal-prize", baseline, p0, p0)]
    a = miner_stats(w, 1e-3, CAP_OLD, "adaptive")
    print(f"count cap {CAP_OLD} (every output assumed taproot size), prize "
          f"{a['prize'] * 100:.2f}% of the block, a 0.1% miner averages "
          f"{1 / (lam * a['p_pay']):.0f} days between payouts")
    print(f"\nbyte budget {BUDGET} bytes: mean days between payouts for a 0.1% "
          "miner, by its own script type")
    print(f"  {'script mix':46s}{'rule':>12s}{'exact':>6s}{'raffled':>8s}"
          f"{'total':>7s}{'P2WPKH':>8s}{'taproot':>9s}{'max bytes used':>16s}{'paid/fair':>10s}")
    for nm in ("everyone on P2WPKH", "top 10 on 43-byte multisig, rest P2WPKH",
               "30% of miners on taproot, rest P2WPKH",
               "60% P2WPKH, 15% P2SH, 10% P2PKH, 15% taproot",
               "everyone on taproot"):
        s = sizes(rng, w, nm)
        for lab, per_byte in (("per-byte", True), ("equal-prize", False)):
            ex, p, prize = byte_rule(w, s, BUDGET, per_byte)
            t = ~ex
            big = t & (s == 43)
            grp = big if big.any() else (t if t.any() else ex)
            paid = peak = squares = 0
            count = round(p.sum())
            for _ in range(BATCHES):
                pay, used = byte_draw(w, s, ex, p, prize, BATCH_SIZE, rng)
                assert used.max() <= BUDGET, (nm, lab, used.max())
                assert np.all(pay >= 0)
                assert np.allclose(pay.sum(axis=1), 1, rtol=0, atol=1e-12)
                assert np.all((pay > 0).sum(axis=1) == count)
                paid += pay[:, grp].sum()
                squares += (pay**2).sum()
                peak = max(peak, used.max())
            # Each miner's expected payout is its work share.
            variance = squares / (BATCHES * BATCH_SIZE) - w @ w
            if not per_byte:
                assert np.isclose(variance, cap_variance(w, count), atol=1e-12, rtol=0)
            # Poisson pool blocks with independent draws, as in simulation 14.
            no_payout = [np.exp(-365 / wait(w, s, lam, S19, size, per_byte))
                         for size in (31, 43)]
            risks.append((nm, lab, variance, *no_payout))
            bias = paid / (BATCHES * BATCH_SIZE * w[grp].sum())
            print(f"  {nm:46s}{lab:>12s}{ex.sum():6d}{count - ex.sum():8d}"
                  f"{count:7d}{wait(w, s, lam, 1e-3, 31, per_byte):8.0f}"
                  f"{wait(w, s, lam, 1e-3, 43, per_byte):9.0f}"
                  f"{peak:16.0f}{bias:10.3f}")
    print("  'paid/fair' compares sample payouts with work for 43-byte tail "
          "miners or the full tail if none.\n  "
          f"{BATCHES * BATCH_SIZE:,} simulated blocks per row. The run checks "
          "the byte limit, payout sum and recipient count on every draw.")
    print(f"\nSum of per-miner variances per block, reduction vs cap {CAP_OLD}, "
          "and chance of no S19 payout in 365 days by script")
    print(f"  {'script mix':46s}{'rule':>12s}{'variance':>11s}{'reduction':>12s}"
          f"{'P2WPKH':>9s}{'taproot':>9s}")
    for name, rule, var, p2wpkh, taproot in risks:
        print(f"  {name:46s}{rule:>12s}{var:11.6f}{1 - var / baseline:12.0%}"
              f"{p2wpkh:9.1%}{taproot:9.1%}")


if __name__ == "__main__":
    main()
