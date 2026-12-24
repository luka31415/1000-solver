"""Recompute exact two-player win-probability tables in Python.

NumPy stores the states as arrays; Numba accelerates the Python loops.
Running the solver with the supplied tables does not require either package.
"""
import argparse
from pathlib import Path
from time import perf_counter

import numpy as np
from numba import njit

from solver import outcomes

ROOT = Path(__file__).resolve().parent
SCORE_STEP = 5
TARGET = 1000


def probability_arrays():
    """Use the same exhaustive roll probabilities as the interactive solver."""
    transitions = [()] + [outcomes(n) for n in range(1, 6)]
    width = max(len(row) for row in transitions)
    gains = np.zeros((6, width), dtype=np.int64)
    remaining = np.zeros((6, width), dtype=np.int64)
    probabilities = np.zeros((6, width), dtype=np.float64)
    counts = np.zeros(6, dtype=np.int64)
    bust = np.zeros(6, dtype=np.float64)
    for n in range(1, 6):
        for gain, left, probability in transitions[n]:
            if gain == 0:
                bust[n] += probability
                continue
            j = counts[n]
            gains[n, j] = gain // SCORE_STEP
            remaining[n, j] = left
            probabilities[n, j] = probability
            counts[n] += 1
    return gains, remaining, probabilities, counts, bust


@njit(cache=True)
def minimum_to_bank(score, pits):
    """Minimum turn score in units of five points."""
    if pits:
        if score == 0:
            return 10  # 50-point opening
        if 40 <= score < 60:
            return 60 - score
        if 120 <= score < 140:
            return 140 - score
    return 1


@njit(cache=True)
def turn_value(a, b, q, table, pits, hot, gains, remaining, probs, counts, bust):
    """Compute optimal turn value and derivative with respect to bust value q.

    A chosen deterministic policy is affine in q. Its slope is the
    probability of ending the turn without banking. The maximum over policies
    is piecewise linear, which enables the two-player policy iteration below.
    """
    cap = table.shape[0] - a
    minimum = minimum_to_bank(a, pits)
    value = np.zeros((cap + 1, 6), dtype=np.float64)
    slope = np.zeros_like(value)
    stop = np.empty(cap + 1, dtype=np.float64)

    for t in range(cap):
        stop[t] = 1.0 - table[b, a + t]
    stop[cap] = 1.0

    # All totals at or above the target have the same continuation value.
    value[cap, 1:6] = 1.0
    if hot:
        p_hot = 0.0
        for j in range(counts[5]):
            if remaining[5, j] == 5:
                p_hot += probs[5, j]
        p_bust = bust[5]
        value[cap, 5] = (1.0 - p_bust - p_hot + p_bust * q) / (1.0 - p_hot)
        slope[cap, 5] = p_bust / (1.0 - p_hot)

    # Every scoring transition strictly increases the unbanked score.
    for t in range(cap - 1, -1, -1):
        for dice in range(1, 6):
            if t == 0 and dice != 5:
                continue
            roll_value = q * bust[dice]
            roll_slope = bust[dice]
            for j in range(counts[dice]):
                next_t = min(t + gains[dice, j], cap)
                next_dice = remaining[dice, j]
                p = probs[dice, j]
                roll_value += p * value[next_t, next_dice]
                roll_slope += p * slope[next_t, next_dice]

            can_bank = t >= minimum and (not hot or dice != 5)
            if can_bank and stop[t] >= roll_value:
                value[t, dice] = stop[t]
                slope[t, dice] = 0.0
            else:
                value[t, dice] = roll_value
                slope[t, dice] = roll_slope

    return value[0, 5], slope[0, 5]


@njit(cache=True)
def solve_table(n, pits, hot, gains, remaining, probs, counts, bust):
    """Solve the alternating-turn game for every pair of banked scores."""
    table = np.zeros((n, n), dtype=np.float64)
    max_iterations = 0
    max_residual = 0.0
    # Positive-score banking leads to pairs solved earlier in this order.
    for a in range(n - 1, -1, -1):
        for b in range(n - 1, a - 1, -1):
            va = vb = 0.5
            converged = False
            for iteration in range(60):
                x, dx = turn_value(a, b, 1 - vb, table, pits, hot,
                                   gains, remaining, probs, counts, bust)
                if a == b:
                    y, dy = x, dx
                else:
                    y, dy = turn_value(b, a, 1 - va, table, pits, hot,
                                       gains, remaining, probs, counts, bust)

                residual = max(abs(x - va), abs(y - vb))
                if residual < 1e-12:
                    max_iterations = max(max_iterations, iteration + 1)
                    max_residual = max(max_residual, residual)
                    converged = True
                    break

                # Solve the two currently selected affine policies together:
                # va = A - dx * vb; vb = B - dy * va.
                A = x + dx * vb
                B = y + dy * va
                denominator = 1 - dx * dy
                if denominator < 1e-12:
                    raise RuntimeError("Singular policy system")
                if a == b:
                    va = vb = A / (1 + dx)
                else:
                    va = min(1.0, max(0.0, (A - dx * B) / denominator))
                    vb = min(1.0, max(0.0, (B - dy * A) / denominator))

            if not converged:
                raise RuntimeError("Policy iteration failed to converge")
            table[a, b] = va
            table[b, a] = vb

    return table, max_iterations, max_residual


def build(profile):
    """Return a float64 table, maximum iterations and maximum residual."""
    if profile not in ("core", "basic"):
        raise ValueError(f"Unknown profile: {profile}")
    pits = hot = profile == "core"
    return solve_table(TARGET // SCORE_STEP, pits, hot, *probability_arrays())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=["core", "basic", "both"], default="both")
    parser.add_argument("--output-dir", type=Path, default=ROOT)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    profiles = ("core", "basic") if args.profile == "both" else (args.profile,)
    for profile in profiles:
        start = perf_counter()
        print(f"Computing {profile} (first run includes JIT compilation)...", flush=True)
        table, iterations, residual = build(profile)
        if not np.all(np.isfinite(table)) or np.any((table < 0) | (table > 1)):
            raise RuntimeError("Invalid probability table")
        output = args.output_dir / f"{profile}.bin"
        table.astype("<f4").tofile(output)
        print(f"{profile}: W(0,0)={table[0, 0]:.10f}, "
              f"max iterations={iterations}, max residual={residual:.3g}, "
              f"elapsed={perf_counter() - start:.1f}s → {output}", flush=True)


if __name__ == "__main__":
    main()
