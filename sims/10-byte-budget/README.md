# 10 · Count cap or byte budget?

Thirteen 43-byte outputs take 559 bytes. How many distinct payouts can every block include if the rule uses the actual output sizes? We compare two rules on the synthetic 1,000-miner mainnet population, keeping the same 559 bytes for miner outputs.

## Choose the count before the draw

For a proposed count `K`, give each miner an interval of length `p_i` proportional to work divided by output size (per-byte), or just work (equal-prize). Cap lengths at one and redistribute the remaining slots until the lengths sum to `K`. Miners at one receive their exact work share. Everyone else enters the raffle for the remaining `M` slots.

Order the raffle intervals by decreasing output size, shuffling ties. Take the intervals containing `u, u+1, …, u+M−1`, with `0 ≤ u < 1`. Each can win at most once. A prefix of length `L` contains at most `ceil(L)` points. Offset zero attains every prefix maximum together, including at all size boundaries. This gives the largest possible byte total. Each length increases with `K` until capped, so we can binary search for the largest count that always fits this draw.

## Pay exactly one reward

With a uniform offset, paying each winner `v_i = w_i / p_i` gives the right average but a varying total when prizes differ. Scaling every draw to the available reward alone changes the averages.

Instead, choose a point uniformly in the tail's work, map it linearly into the corresponding interval, and take its fractional part as `u`. Let `T` be total tail work and `S(u)` the sum of `v_i` over that draw's winners. Each winning interval contributes density `v_i / T`, so the offset has density `S(u) / T`. Pay each winner `T × v_i / S(u)`. The payments sum to `T` and multiplying by the density gives `v_i`. Integrating over the offsets where miner `i` wins gives `p_i × v_i = w_i`. Equal prizes give a uniform offset.

## Results

The table uses per-byte prizes. The last two columns estimate days between payouts for a miner with 0.1% of the pool. The count is for the original population. As in `miner_stats`, each wait estimate replaces the smallest miner with the example miner and recomputes the rule. The miner's script can change the count.

| Script mix | Recipients | P2WPKH days | Taproot days |
|---|---:|---:|---:|
| Count cap, any mix | 13 | 451 | 451 |
| All P2WPKH | 18 | 290 | 421 |
| Top 10 on 43-byte multisig, rest P2WPKH | 15 | 343 | 472 |
| 30% taproot, rest P2WPKH | 15 | 334 | 462 |
| 60% P2WPKH, 15% P2SH, 10% P2PKH, 15% taproot | 17 | 296 | 408 |
| All taproot | 13 | 336 | 451 |

### Payout variance and one S19 in the four-script mix

| Rule | Recipients | Reduction in summed variance | No payout in 365 days, P2WPKH | No payout in 365 days, Taproot |
|---|---:|---:|---:|---:|
| Count cap of 13 | 13 | Baseline | 92.6% | 92.6% |
| 559 bytes, equal prizes | 17 | 36% | 89.5% | 89.5% |
| 559 bytes, per-byte prizes | 17 | 35% | 88.9% | 91.8% |

Most of the variance reduction comes from fitting four more recipients. At 17 recipients, equal prizes give the lower sum of variances and a 0.1% miner waits 313 days on average with either script. Per-byte prizes shorten that wait to 296 days for P2WPKH and extend it to 408 for Taproot. Expected earnings stay the same.

Following [07](../07-optimality-and-reference/README.md), we sum the variances of individual miners' shares of one block reward. We average the sum of squared payouts over draws and subtract the sum of squared work shares. For equal prizes the result must match the adaptive count rule at the same recipient count.

The last two columns use a 95 TH/s S19 in a 1 EH/s pool. With independent draws and Poisson pool blocks (0.144 per day, as in [14](../14-earnings/README.md)), the chance of no payout in a year is `exp(-365 / mean days between payouts)`. This uses the S19's own wait, with its work share held constant.

## Checks and limits

- A byte budget adds consensus rules for output sizes and ordering. Large outputs consume more space even when the miner receives its exact work share.
- [run.py](run.py) checks bytes, recipient count and total reward for every draw, 20,000 blocks per row. [Full results](output.txt) include both rules. Per-byte wait estimates average the offset density over 4,096 points in the example miner's interval with random tie order.
- [The model](../../lib/payout_model.py) uses exact fractions to plan the count and floating-point reward shares to simulate draws. A consensus implementation would need integer arithmetic and satoshi rounding. Address splitting has not been retested for this rule.
- The budget is fixed before the draw. Letting a finder choose between budgets raises the [selection problem](../06-dynamic-cap/README.md). See [09](../09-firmware-caps/README.md) for the firmware assumptions.

Run in this directory with Python and NumPy.

```sh
python3 test_byte_budget.py
python3 run.py > output.txt
```

Back to the [report](../../REPORT.md).
