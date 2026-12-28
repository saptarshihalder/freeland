"""Cycle tests and anchor-constrained similarity fit for local, non-metric window diagrams."""

from pathlib import Path
import numpy as np, csv, json, argparse
from collections import defaultdict
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).parent
P = np.array([[0, 0, 1], [330, 0, 1], [0, 277, 1], [330, 277, 1], [165, 138.5, 1.0]]).T


def affine(v):
    return np.vstack([np.asarray(v).reshape(2, 3), [0.0, 0.0, 1.0]])


def design(x, y):
    return np.array([[x, -y, 1.0, 0.0], [y, x, 0.0, 1.0]])


def pose(v):
    a, b, x, y = v
    return np.array([[a, -b, x], [b, a, y], [0.0, 0.0, 1.0]])


def fit_group(nodes, transforms):
    ids = sorted(nodes)
    root = ids[0]
    shifts = {a: i * 4 for i, a in enumerate(ids[1:])}
    edges = [
        (i, j, M)
        for (i, j), M in transforms.items()
        if i < j and i in nodes and j in nodes
    ]
    X = []
    Y = []
    for i, j, M in edges:
        for u, v in zip(P.T, (M @ P).T):
            mat = np.zeros((2, 4 * len(shifts)))
            rhs = np.zeros(2)
            for node, point, sign in [(i, u, 1), (j, v, -1)]:
                if node == root:
                    rhs -= sign * point[:2]
                else:
                    a = shifts[node]
                    mat[:, a : a + 4] += sign * design(*point[:2])
            X.append(mat)
            Y.append(rhs)
    designmat = np.vstack(X)
    sol, _, rank, _ = np.linalg.lstsq(designmat, np.concatenate(Y), rcond=None)
    if rank != len(sol):
        raise ValueError("Unanchored registration")
    poses = {root: np.eye(3)}
    for i, j in shifts.items():
        poses[i] = pose(sol[j : j + 4])
    errs = np.concatenate(
        [
            np.linalg.norm((poses[i] @ P - poses[j] @ M @ P)[:2], axis=0)
            for i, j, M in edges
        ]
    )
    return {
        "anchor": root,
        "edges": len(edges),
        "rms": round(float(np.sqrt(np.mean(errs**2))), 4),
        "max": round(float(errs.max()), 4),
        "poses": {i: list(np.round(poses[i][:2].ravel(), 6)) for i in ids},
    }


def analyze(out):
    vals = json.loads((out / "overlap.json").read_text(encoding="utf8"))
    with (out / "schedules.csv").open(encoding="utf8") as file:
        rows = {(r["src"], int(r["page"])): r for r in csv.DictReader(file)}
    result = {}
    for src, record in vals["by_file"].items():
        trans = {}
        adj = defaultdict(set)
        for i, j, num, corr, fraction, m in record["edges"]:
            if any("Shared inset" in rows[src, n]["flags"] for n in [i, j]):
                continue
            trans[i, j] = affine(m)
            trans[j, i] = np.linalg.inv(trans[i, j])
            adj[i].add(j)
            adj[j].add(i)
        kept = set()
        triangles = 0
        total = 0
        for i, j in trans:
            if i >= j:
                continue
            for k in adj[i] & adj[j]:
                if k <= j:
                    continue
                total += 1
                # The direct and two-step transforms must agree at all corners and the center.
                gap = (trans[j, k] @ trans[i, j] - trans[i, k]) @ P
                if np.linalg.norm(gap[:2], axis=0).max() <= 3:
                    triangles += 1
                    kept.update([(i, j), (j, k), (i, k)])
        usable = {e: trans[e] for e in sorted(kept)}
        graph = defaultdict(set)
        for i, j in usable:
            graph[i].add(j)
            graph[j].add(i)
        left = set(graph)
        groups = []
        while left:
            pending = [min(left)]
            members = set()
            while pending:
                a = pending.pop()
                if a in left:
                    left.remove(a)
                    members.add(a)
                    pending.extend(graph[a])
            groups.append(fit_group(members, usable))
        groups.sort(key=lambda g: -len(g["poses"]))
        result[src] = {
            "mouza": next(r["mouza"] for (s, _), r in rows.items() if s == src),
            "windows": record["n"],
            "pairs": record["pairs"],
            "raw": len(record["edges"]),
            "triangles": triangles,
            "tested": total,
            "retained": len(kept),
            "covered": len(graph),
            "groups": groups,
        }
        print(
            src,
            len(record["edges"]),
            len(kept),
            len(graph),
            len(groups),
            [len(g["poses"]) for g in groups[:5]],
        )
    print(
        "Totals",
        {
            k: sum(b[k] for b in result.values())
            for k in (
                "windows",
                "pairs",
                "raw",
                "triangles",
                "tested",
                "retained",
                "covered",
            )
        },
    )
    print("Local frames", sum(len(b["groups"]) for b in result.values()))
    (out / "frames.json").write_text(
        json.dumps(result, separators=(",", ":")), encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "rebuild")
    with threadpool_limits(limits=1):
        analyze(parser.parse_args().out)
