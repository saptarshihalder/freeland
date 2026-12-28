"""Learn a tiny visual cross-checker from the redundant LR field in the highway schedule."""

import argparse, csv, json, os, re, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
from sklearn.svm import SVC
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).parent
THRESHOLD = 0.50


def features(img):
    if img is None or img.shape not in [(180, 180), (188, 188), (375, 375)]:
        raise ValueError("Unsupported map crop")
    small = cv2.resize(img, (180, 180), interpolation=cv2.INTER_AREA)
    ink = (255.0 - small[18:23, :]) / 160.0
    # A slash suffix is wider than four slots. Leave long or unrecognisable captions to a reviewer.
    extra = np.max(ink[:, 45:64]) > 0.33
    slots = []
    for j in range(4):
        c = 32.66 + 2.88 * j - (1.44 if ink[:, 30].max() > 0.24 else 0)
        sample = np.array(
            [
                np.interp(np.linspace(c - 1.38, c + 1.38, 6), np.arange(180), row)
                for row in ink
            ]
        )
        sample = sample / max(1.0, np.linalg.norm(sample))
        slots.append([*sample.ravel(), float(len(img) >= 375) * 0.12])
    return np.array(slots), bool(extra)


def fit(x, y):
    net = SVC(C=100, gamma="scale", decision_function_shape="ovo")
    net.fit(
        x.reshape(-1, x.shape[-1]), np.array([c for s in y for c in s.ljust(4, "_")])
    )
    return net


def weights(net):
    return dict(
        labels=net.classes_,
        vectors=net.support_vectors_,
        dual=net.dual_coef_,
        sizes=net.n_support_,
        bias=net.intercept_,
        gamma=net._gamma,
    )


def read(params, x, extra):
    # Explicit one-vs-one RBF evaluator. Weights are plain arrays, never pickles.
    z = x.reshape(-1, x.shape[-1])
    v = params["vectors"]
    k = np.exp(
        -float(params["gamma"])
        * ((z * z).sum(1)[:, None] + (v * v).sum(1) - 2 * z @ v.T)
    )
    sizes = params["sizes"]
    starts = np.r_[0, np.cumsum(sizes)]
    dual = params["dual"]
    bias = params["bias"]
    result = np.zeros((len(z), len(sizes)), dtype=int)
    conf = np.full(result.shape, np.inf)
    t = 0
    for i in range(len(sizes)):
        si = slice(starts[i], starts[i + 1])
        for j in range(i + 1, len(sizes)):
            sj = slice(starts[j], starts[j + 1])
            d = k[:, si] @ dual[j - 1, si] + k[:, sj] @ dual[i, sj] + bias[t]
            result[:, i] += d > 0
            result[:, j] += d <= 0
            conf[:, i] = np.minimum(conf[:, i], d)
            conf[:, j] = np.minimum(conf[:, j], -d)
            t += 1
    pick = result.argmax(axis=1)
    raw = ["".join(a).rstrip("_") for a in params["labels"][pick].reshape(-1, 4)]
    score = conf[np.arange(len(z)), pick].reshape(-1, 4).min(1)
    return [
        (s, float(t)) if s.isdigit() and not e else ("", 0.0)
        for s, t, e in zip(raw, score, extra)
    ]


def external(cache, out, y, x, ok):
    import fitz

    with (out / "schedules.csv").open(encoding="utf8") as f:
        rows = [r for r in csv.DictReader(f) if r["wave"] == "Jun"]
    train = ok & ~np.isin(y, [r["plot"] for r in rows])
    net = fit(x[train], y[train])
    images = []
    track = []
    for i in sorted(set(int(r["src"]) for r in rows)):
        with fitz.open(cache / f"{i}.pdf") as doc:
            for row in [r for r in rows if int(r["src"]) == i]:
                page = doc[int(row["page"]) - 1]
                candidates = [
                    a for a in page.get_images() if a[2] == a[3] and a[2] in (188, 375)
                ]
                if len(candidates) != 1:
                    continue
                images.append(
                    cv2.imdecode(
                        np.frombuffer(
                            doc.extract_image(candidates[0][0])["image"], dtype=np.uint8
                        ),
                        0,
                    )
                )
                track.append(row)
    X, extra = zip(*(features(img) for img in images))
    scored = read(weights(net), np.array(X), extra)
    results = [
        dict(
            src=int(r["src"]),
            page=int(r["page"]),
            truth=r["plot"],
            read=p,
            score=round(c, 6),
            kept=bool(c >= THRESHOLD),
            train=int(train.sum()),
        )
        for (p, c), r in zip(scored, track)
    ]
    print(
        "Railway",
        len(results),
        "agreement",
        sum(r["read"] == r["truth"] for r in results),
        "accepted",
        sum(r["kept"] for r in results),
        "flagged among accepted",
        sum(r["kept"] and r["read"] != r["truth"] for r in results),
    )
    # Adaptation experiment. Refit from scratch on the other villages only.
    # Drop every text ID that occurs in the target village, even if another block uses that ID.
    exy = np.array([r["plot"] for r in track])
    exg = np.array([r["src"] for r in track])
    all_y = np.concatenate([y, exy])
    all_x = np.concatenate([x, np.array(X)])
    allowed = np.array([bool(re.fullmatch("[0-9]{1,4}", v)) for v in all_y])
    for held in np.unique(exg):
        test = exg == held
        mask = allowed & ~np.isin(all_y, exy[test])
        model = fit(all_x[mask], all_y[mask])
        adapted = read(weights(model), np.array(X)[test], np.array(extra)[test])
        for i, (p, c) in zip(np.flatnonzero(test), adapted):
            results[i].update(
                adapt=p,
                adapt_margin=round(c, 6),
                adapt_kept=bool(c >= THRESHOLD),
                adapt_train=int(mask.sum()),
            )
    print(
        "Adapted rail",
        sum(r["adapt"] == r["truth"] for r in results),
        "accepted",
        sum(r["adapt_kept"] for r in results),
        "flagged among accepted",
        sum(r["adapt_kept"] and r["adapt"] != r["truth"] for r in results),
    )
    (out / "external.json").write_text(
        json.dumps(results, separators=(",", ":")), encoding="utf8"
    )


def tesseract(im):
    k = len(im) / 180.0
    win = im[round(17 * k) : round(23 * k), round(30.4 * k) : round(66 * k)]
    win = cv2.resize(win, None, fx=10 / k, fy=10 / k, interpolation=cv2.INTER_CUBIC)
    win = cv2.copyMakeBorder(win, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
    buf = cv2.imencode(".png", win)[1].tobytes()
    ans = subprocess.run(
        [
            "tesseract",
            "stdin",
            "stdout",
            "--psm",
            "7",
            "-l",
            "eng",
            "-c",
            "tessedit_char_whitelist=0123456789/",
        ],
        input=buf,
        capture_output=True,
        check=True,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    return ans.stdout.decode().strip()


def benchmark(tiles, out, baseline=False):
    with (out / "schedules.csv").open(encoding="utf8") as f:
        rows = [r for r in csv.DictReader(f) if r["wave"] == "May"]
    y = np.array([r["plot"] for r in rows])
    g = np.array([int(r["src"]) for r in rows])
    ims = [
        cv2.imdecode(
            np.frombuffer(
                (tiles / (r["src"] + "-" + r["page"] + ".bin")).read_bytes(),
                dtype=np.uint8,
            ),
            0,
        )
        for r in rows
    ]
    x, extra = zip(*(features(a) for a in ims))
    x = np.array(x)
    extra = np.array(extra)
    ok = np.array([bool(re.fullmatch("[0-9]{1,4}", v)) for v in y])
    results = []
    for held in np.unique(g):
        # No occurrence of a test ID is allowed in training, including in other villages.
        test = g == held
        train = (~test) & ok & ~np.isin(y, y[test])
        net = fit(x[train], y[train])
        scored = read(weights(net), x[test], extra[test])
        native = net.predict(x[test].reshape(-1, x.shape[-1])).reshape(-1, 4)
        assert all(
            (not p) or p == "".join(d).rstrip("_") for (p, c), d in zip(scored, native)
        )
        for i, (pred, conf) in zip(np.flatnonzero(test), scored):
            results.append(
                dict(
                    src=int(g[i]),
                    page=int(rows[i]["page"]),
                    truth=y[i],
                    read=pred,
                    score=round(conf, 6),
                    kept=bool(conf >= THRESHOLD),
                    train=int(train.sum()),
                )
            )
        print(
            held,
            train.sum(),
            test.sum(),
            sum(p == s for (p, c), s in zip(scored, y[test])),
            sum(c >= THRESHOLD for p, c in scored),
            flush=True,
        )
    external(tiles.parent, out, y, x, ok)
    net = fit(x[ok], y[ok])
    np.savez_compressed(out / "reader.npz", **weights(net))
    if baseline:
        with ThreadPoolExecutor(4) as pool:
            base = list(pool.map(tesseract, ims))
        for row, pred in zip(results, base):
            row["tesseract"] = pred
        print("Tesseract matches", sum(r["truth"] == r["tesseract"] for r in results))
    print(
        "Overall",
        len(results),
        "agreement",
        sum(r["read"] == r["truth"] for r in results),
        "accepted",
        sum(r["kept"] for r in results),
        "flagged among accepted",
        sum(r["kept"] and r["read"] != r["truth"] for r in results),
    )
    (out / "reader.json").write_text(
        json.dumps(results, separators=(",", ":")), encoding="utf8"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tiles", type=Path, default=ROOT / "private-cache" / "tiles")
    p.add_argument("--out", type=Path, default=ROOT / "rebuild")
    p.add_argument("--tesseract", action="store_true")
    p.add_argument(
        "--read",
        type=Path,
        help="Read one raw 180px, 188px or 375px map inset with the included weights",
    )
    a = p.parse_args()
    with threadpool_limits(limits=1):
        if a.read:
            x, extra = features(
                cv2.imdecode(np.frombuffer(a.read.read_bytes(), dtype=np.uint8), 0)
            )
            with np.load(ROOT / "data" / "reader.npz", allow_pickle=False) as w:
                pred, score = read(w, x[None, ...], [extra])[0]
            print(
                "Caption guess",
                pred,
                "score",
                round(score, 4),
                "review" if score < THRESHOLD else "compare with schedule",
            )
        else:
            benchmark(a.tiles, a.out, a.tesseract)
