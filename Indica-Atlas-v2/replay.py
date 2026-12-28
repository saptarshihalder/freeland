"""Masked, retrospective replay on the two historically paired Hooghly releases."""

from pathlib import Path
import json, argparse
import numpy as np

ROOT = Path(__file__).resolve().parent
SEED = 1228
RUNS = 2048


def earlier(data):
    # Eligibility depends on February alone. The June coverage assertion belongs to evaluation.
    records = []
    for e in data:
        first = e["versions"][0]
        if first["wave"] != "Feb":
            continue
        if {"Date review", "Share sum", "Share area", "Check extraction"} & set(
            first["flags"]
        ):
            continue
        records.append((first["src"], first["page"], first["entries"]))
    return sorted(records)


def examples():
    events = json.loads((ROOT / "data/events.json").read_text())
    x = earlier(events)
    y = {
        (e["versions"][0]["src"], e["versions"][0]["page"]): e["delta"] for e in events
    }
    if len(x) != len(set(r[:2] for r in x)) or any(y[r[:2]] is None for r in x):
        raise ValueError(
            "Coverage changed. Report unresolved cases before repeating the experiment."
        )
    return np.asarray(x), np.asarray([int(y[r[:2]] > 0) for r in x])


def orders(x, y, runs=RUNS, seed=SEED):
    """Tie breaks are coupled. Only the chosen outcome can update posterior scores."""
    n = len(x)
    rng = np.random.default_rng(seed)
    # Smaller is earlier. The same keys break ties for every policy.
    u = rng.random((runs, n))
    file = np.broadcast_to(np.arange(n), (runs, n))
    shuffle = u.argsort(axis=1)
    entries = (u - x[None, :, 2]).argsort(axis=1)
    yield "file", file
    yield "shuffle", shuffle
    yield "entries", entries
    _, groups = np.unique(x[:, 0], return_inverse=True)
    m = int(groups.max()) + 1
    batches = np.arange(runs)
    for label in ["update", "updateEntries", "neighbours"]:
        res = np.zeros((runs, n), dtype=int)
        # Beta(1,1) prior. For the local heuristic, nearby pages contribute fractional counts.
        local = label == "neighbours"
        if local:
            affinity = (groups[:, None] == groups[None, :]) * (
                0.5 + 0.5 * 2.0 ** (-np.abs(x[:, 1, None] - x[None, :, 1]) / 5.0)
            )
        hits = np.ones((runs, n if local else m), float)
        total = 2 * hits
        tried = np.zeros((runs, n), bool)
        tie = (
            u if label != "updateEntries" else (u - x[None, :, 2]) / (1 + x[:, 2].max())
        )
        for step in range(n):
            v = hits / total
            score = v if local else v[:, groups]
            pick = (score - 1e-8 * tie - 2 * tried).argmax(axis=1)
            res[:, step] = pick
            tried[batches, pick] = True
            z = y[pick]
            if local:
                weights = affinity[pick, :]
                hits += weights * z[:, None]
                total += weights
            else:
                hits[batches, groups[pick]] += z
                total[batches, groups[pick]] += 1
        yield label, res


def evaluate(x, y, runs=RUNS, seed=SEED, details=True):
    out = {}
    for name, traces in orders(x, y, runs, seed):
        assert np.all(np.sort(traces, axis=1) == np.arange(len(x))[None, :])
        counts = y[traces].cumsum(axis=1)

        def avg(a):
            return np.round(a.mean(axis=0), 4).tolist()

        first = (counts >= 1).argmax(1) + 1
        half = (counts >= (y.sum() + 1) // 2).argmax(1) + 1
        out[name] = dict(at40=avg(counts[:, 39]), first=avg(first), half=avg(half))
        if details:
            out[name].update(
                mean=avg(counts),
                lo=np.quantile(counts, 0.1, axis=0, method="lower").tolist(),
                hi=np.quantile(counts, 0.9, axis=0, method="higher").tolist(),
                trace=traces[0].tolist(),
            )
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "rebuild")
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    x, y = examples()
    values = evaluate(x, y)
    print("N", len(y), "changes", int(y.sum()), "runs", RUNS)
    for k, r in values.items():
        print(
            k,
            [round(r["mean"][j - 1], 2) for j in [10, 20, 40, 80]],
            "10–90% at 40",
            r["lo"][39],
            r["hi"][39],
            "first",
            r["first"],
            "half",
            r["half"],
        )
    # Sensitivity to the one mouza where all six eligible comparisons differ.
    keep = x[:, 0] != 28
    sensitivity = evaluate(x[keep], y[keep], runs=RUNS, details=False)
    print("Without Madhusudanpur", [(k, v["at40"]) for k, v in sensitivity.items()])
    output = dict(
        seed=SEED,
        runs=RUNS,
        examples=x.tolist(),
        labels=y.tolist(),
        scores=values,
        sensitivity=sensitivity,
    )
    (args.out / "replay.json").write_text(json.dumps(output, separators=(",", ":")))


if __name__ == "__main__":
    main()
