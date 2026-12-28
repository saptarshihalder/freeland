"""Local comparison of two printed lists. Never write names or person-level keys."""

import argparse
from collections import defaultdict
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import unicodedata
import fitz
from notices import SHARE, share_distance

ROOT = Path(__file__).resolve().parent
REL = re.compile(
    r"\b(?:sons?|daughters?|wives|wife|widow|husband|child|spouse|heir|father|mother)\s+of\b|\b[sdwh]\s*/\s*o\b",
    re.I,
)


def label(s):
    head = s.split(",", 1)[0]
    head = REL.split(head, maxsplit=1)[0]
    return "".join(
        c for c in unicodedata.normalize("NFKC", head).casefold() if c.isalnum()
    )


def parse(t, wave, display=False):
    # Find the row immediately before each printed share, taking the last row marker.
    row = re.compile(
        r"(?m)^[ \t]*(\d{1,3})[ \t]*\)[ \t]*"
        if wave == "Feb"
        else r"(?m)^[ \t]*(\d{1,3})[ \t]*\r?\n"
    )
    found = []
    for m in SHARE.finditer(t):
        start = max(0, m.start() - 500)
        options = list(row.finditer(t, start, m.start()))
        if not options:
            return None
        tag = options[-1]
        raw = t[tag.end() : m.start()].strip()
        if "," not in raw or len(raw) > 400 or int(tag[1]) != len(found) + 1:
            return None
        name = label(raw)
        if not name:
            return None
        if display:
            name = " ".join(REL.split(raw.split(",", 1)[0], maxsplit=1)[0].split())
            if not name or len(name) > 140 or "@" in name or re.search(r"\d{5,}", name):
                return None
        found.append((name, Decimal(m[1])))
    return found


def constrained(a, b):
    # Minimum half-L1 row distance under a same-label constraint. Unused rows match zeros.
    def by_name(rows):
        result = defaultdict(list)
        for k, x in rows:
            if x > 0:
                result[k].append(x)
        return result

    m, n = by_name(a), by_name(b)
    cost = Decimal(0)
    for key in m.keys() | n.keys():
        x, y = m[key], n[key]
        k = max(len(x), len(y))
        X = sorted(x, reverse=True) + [0] * (k - len(x))
        Y = sorted(y, reverse=True) + [0] * (k - len(y))
        cost += sum(abs(i - j) for i, j in zip(X, Y))
    return float(cost / 2)


def collect(cache):
    ev = json.loads((ROOT / "data/events.json").read_text())
    pairs = [e for e in ev if e["delta"] is not None]
    meta = json.loads((ROOT / "data/manifest.json").read_text())
    required = {v["src"] for e in pairs for v in e["versions"]}
    grouped = {}
    for i in sorted(required):
        blob = (cache / f"{i}.pdf").read_bytes()
        if hashlib.sha256(blob).hexdigest() != meta[str(i)]["sha256"]:
            raise ValueError(f"Unexpected PDF version {i}")
        with fitz.open(stream=blob, filetype="pdf") as doc:
            pages = [p.get_text() for p in doc]
            starts = [j for j, s in enumerate(pages) if "LAND SCHEDULE" in s] + [
                len(pages)
            ]
            grouped[i] = {
                j + 1: "\n".join(pages[j:k]) for j, k in zip(starts, starts[1:])
            }
    for e in pairs:
        rows = []
        for v in e["versions"]:
            text = grouped[v["src"]][v["page"]]
            r = parse(text, v["wave"])
            if not r or len(r) != v["entries"] or sum(z[1] for z in r) != 10000:
                r = None
            rows.append(r)
        yield e, rows


def generate(cache):
    results = []
    for e, (a, b) in collect(cache):
        key = [e["versions"][0][x] for x in ("src", "page")]
        if a is None or b is None:
            results.append([*key, None])
            continue
        assert share_distance([v for _, v in a], [v for _, v in b]) == e["delta"]
        value = constrained(a, b)
        assert value >= e["delta"]
        results.append([*key, value])
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=ROOT / "private-cache")
    cli.add_argument("--out", type=Path, default=ROOT / "rebuild")
    opt = cli.parse_args()
    results = generate(opt.cache)
    opt.out.mkdir(exist_ok=True, parents=True)
    (opt.out / "labels.json").write_text(json.dumps(results, separators=(",", ":")))
    print(
        "Compared", sum(r[2] is not None for r in results), "of", len(results), "pairs."
    )
    print("Pairs with different positive rows", sum(bool(r[2]) for r in results))
