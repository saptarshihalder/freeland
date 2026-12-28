"""Blind relative registration of map windows. Source pixels and person names are never exported."""

from pathlib import Path
import cv2, numpy as np, json, csv, argparse, itertools, math
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parent


def encode(path):
    raw = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), 0)
    # Mask the title, LR caption and legend as well as the printed border.
    win = cv2.resize(raw, (360, 360), interpolation=cv2.INTER_CUBIC)[51:328, 15:345]
    sift = cv2.SIFT_create(nfeatures=120, contrastThreshold=0.025, edgeThreshold=9)
    kp, desc = sift.detectAndCompute(win, None)
    if desc is None:
        return None
    desc = np.sqrt(desc / (desc.sum(1, keepdims=True) + 1e-9))
    return np.array([k.pt for k in kp], np.float32), desc, win


def align(a, b):
    if a is None or b is None or len(a[0]) < 10 or len(b[0]) < 10:
        return
    matcher = cv2.BFMatcher(cv2.NORM_L2)
    pairs = matcher.knnMatch(a[1], b[1], k=2)
    top = [m for m, n in pairs if m.distance < 0.73 * n.distance]
    if len(top) < 10:
        return
    x = np.array([a[0][m.queryIdx] for m in top])
    y = np.array([b[0][m.trainIdx] for m in top])
    M, mask = cv2.estimateAffinePartial2D(
        x,
        y,
        method=cv2.RANSAC,
        ransacReprojThreshold=2.6,
        maxIters=800,
        confidence=0.995,
    )
    if M is None or mask.sum() < 10 or mask.mean() < 0.68:
        return
    if not (0.76 <= M[0, 0] <= 1.3 and abs(M[1, 0]) < 0.025):
        return
    use = mask.ravel() > 0
    if min(cv2.contourArea(cv2.convexHull(z[use])) for z in (x, y)) < 4200:
        return
    target = b[2]
    h, w = target.shape
    aligned = cv2.warpAffine(a[2], M, (w, h), borderValue=255)
    valid = cv2.warpAffine(np.ones_like(a[2]), M, (w, h), flags=cv2.INTER_NEAREST) > 0
    if valid.mean() < 0.32:
        return

    # Measure dense, normalized high-pass agreement in the region of overlap.
    def details(z):
        z = z.astype(np.float32)
        return (cv2.GaussianBlur(z, (5, 5), 1.0) - cv2.GaussianBlur(z, (15, 15), 3.5))[
            valid
        ]

    u, v = details(aligned), details(target)
    denom = math.sqrt(float((u * u).sum()) * float((v * v).sum()))
    corr = float((u * v).sum()) / max(denom, 1e-8)
    if corr < 0.73:
        return
    return [
        int(mask.sum()),
        round(corr, 4),
        round(float(valid.mean()), 4),
        [round(float(q), 6) for q in M.ravel()],
    ]


def network(tiles, out, workers=4):
    cv2.setNumThreads(1)
    with (out / "schedules.csv").open(encoding="utf8") as f:
        rows = [r for r in csv.DictReader(f) if r["wave"] == "May"]
    groups = defaultdict(list)
    feats = []
    for r in rows:
        groups[int(r["src"])].append(len(feats))
        feats.append(encode(tiles / (r["src"] + "-" + r["page"] + ".bin")))

    def compare(i, j):
        a = align(feats[i], feats[j])
        if a:
            return [int(rows[i]["page"]), int(rows[j]["page"]), *a]

    def batch(pairs):
        return [c for i, j in pairs if (c := compare(i, j))]

    def run(test):
        return list(
            itertools.chain.from_iterable(
                pool.map(batch, [test[k : k + 180] for k in range(0, len(test), 180)])
            )
        )

    rng = np.random.default_rng(691)
    with ThreadPoolExecutor(workers) as pool:
        negatives = set()
        while len(negatives) < 10000:
            i, j = sorted(map(int, rng.integers(0, len(feats), 2)))
            if rows[i]["src"] != rows[j]["src"]:
                negatives.add((i, j))
        false = run(sorted(negatives))
        print("Cross-file controls", len(negatives), "passing", len(false), flush=True)
        result = {"controls": len(negatives), "passing": len(false), "by_file": {}}
        for src, ids in groups.items():
            pairs = list(itertools.combinations(ids, 2))
            edges = run(pairs)
            result["by_file"][src] = {
                "n": len(ids),
                "pairs": len(pairs),
                "edges": edges,
            }
            print(src, len(ids), len(pairs), len(edges), flush=True)
    (out / "overlap.json").write_text(
        json.dumps(result, separators=(",", ":")), encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tiles", type=Path, default=ROOT / "private-cache" / "tiles")
    parser.add_argument("--out", type=Path, default=ROOT / "rebuild")
    parser.add_argument("--workers", type=int, default=4)
    a = parser.parse_args()
    network(a.tiles, a.out, a.workers)
