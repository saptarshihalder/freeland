"""Local, non-identifying schedule extractor for the Hooghly 2026 templates."""

import argparse, csv, datetime, hashlib, json, re, time, urllib.request
from pathlib import Path
from collections import Counter, defaultdict
from decimal import Decimal
import fitz

ROOT = Path(__file__).parent
SOURCES = json.loads((ROOT / "sources.json").read_text(encoding="utf8"))
FIELDS = re.compile(
    r"LA CASE (.+?) (?:BL & LRO|BLOCK) (.+?) MOUZA \(JL\) (.+?) (\d+) LAND SCHEDULE LR PLOT NO (\S+) PLOT AREA \(ACRES\) ([\d.]+) ACQ AREA \(ACRES\) ([\d.]+) ACQUISITION TYPE \(PART/FULL\) (PART|FULL)"
)
SHARE = re.compile(
    r"\bShare\s*:\s*(\d+(?:\.\d+)?)\s*Share Area\s*:\s*([.\d]+)\s*Acres?", re.I
)


def clean_date(value):
    try:
        day, month, year = map(int, re.split(r"[./-]", value))
        return datetime.date(
            2000 + year if year < 100 else year, month, day
        ).isoformat()
    except ValueError:
        return None


def normalize(text):
    return " ".join(text.upper().split())


def acquire(cache, ids):
    cache.mkdir(exist_ok=True, parents=True)
    for i in ids:
        dest = cache / (i + ".pdf")
        if dest.exists():
            continue
        url = SOURCES[i]["url"]
        if not url.startswith("https://cdn.s3waas.gov.in/"):
            raise ValueError(url)
        print("Downloading", i, SOURCES[i]["label"], flush=True)
        with urllib.request.urlopen(url, timeout=80) as r:
            blob = r.read(60_000_001)
        if len(blob) > 60_000_000 or not blob.startswith(b"%PDF-"):
            raise ValueError("Not a supported PDF")
        dest.write_bytes(blob)
        time.sleep(1)


def parse_block(i, start, text, has_map):
    text = " ".join(text.split())
    match = FIELDS.search(text)
    if not match:
        raise ValueError(f"Unrecognised schedule in source {i} p.{start}")
    case, block, village, jl, plot, area, take, kind = match.groups()
    memo = re.search(r"(?:Memo|Process) No\s*:.*?Date\s*:\s*([\d.\-/]+)", text)
    issued = memo[1] if memo else ""
    flags = []
    if not clean_date(issued):
        flags.append("Date review")
    if Decimal(take) > Decimal(area) or Decimal(take) < 0 or Decimal(area) <= 0:
        flags.append("Area bounds")
    elif (Decimal(take) == Decimal(area)) != (kind == "FULL"):
        flags.append("Full or part")
    if not has_map:
        flags.append("No standard inset")
    shares = None
    if SOURCES[i]["wave"] != "May":
        vals = SHARE.findall(text)
        shares = sorted([Decimal(v) for v, _ in vals], reverse=True)
        if not shares or len(shares) != len(re.findall(r"\bShare\s*:", text, re.I)):
            flags.append("Check extraction")
        if sum(shares) != 10000:
            flags.append("Share sum")
        if any(
            abs(Decimal(v) * Decimal(area) / 10000 - Decimal(a)) > Decimal(".000001")
            for v, a in vals
        ):
            flags.append("Share area")
    return dict(
        src=int(i),
        page=start,
        wave=SOURCES[i]["wave"],
        case=case.replace(" ", ""),
        block=normalize(block),
        mouza=normalize(village),
        jl=jl,
        plot=plot,
        area=area,
        take=take,
        kind=kind,
        issued=issued,
        flags=flags,
        shares=shares,
    )


def rows_for(i, path, tiles=None):
    images = defaultdict(list)
    with fitz.open(path) as doc:
        block = []
        start, ims = 0, []
        rows = []
        for page in doc:
            txt = page.get_text()
            if "LAND SCHEDULE" in txt:
                if block:
                    rows.append(parse_block(i, start, " ".join(block), bool(ims)))
                block = []
                start = page.number + 1
                ims = [
                    x
                    for x in page.get_images()
                    if x[2] == x[3] and x[2] >= 170 and x[2] != 300
                ]
                if len(ims) == 1:
                    buf = doc.extract_image(ims[0][0])["image"]
                    images[hashlib.sha256(buf).hexdigest()].append(start)
                    if tiles and SOURCES[i]["wave"] == "May":
                        name = tiles / f"{i}-{start}.bin"
                        name.write_bytes(buf)
            elif not block:
                raise ValueError(f"Unrecognised first page, source {i}")
            block.append(txt)
        if block:
            rows.append(parse_block(i, start, " ".join(block), bool(ims)))
    if not rows:
        raise ValueError(f"No notices extracted from {i}")
    refs = {r["page"]: r for r in rows}
    for pages in images.values():
        if len({refs[p]["plot"] for p in pages}) > 1:
            for p in pages:
                refs[p]["flags"].append("Shared inset")
                refs[p]["other_pages"] = [q for q in pages if q != p]
    return rows


def key(r):
    return tuple(r[k] for k in ("block", "jl", "mouza", "case", "plot"))


def share_distance(p, q):
    """Return minimum moved units under arbitrary matching, including zero padding."""
    if not p or not q or sum(p) != 10000 or sum(q) != 10000 or min(p + q) < 0:
        return None
    n = max(len(p), len(q))
    a = sorted(p, reverse=True) + [0] * (n - len(p))
    b = sorted(q, reverse=True) + [0] * (n - len(q))
    return float(sum(abs(Decimal(x) - Decimal(y)) for x, y in zip(a, b)) / 2)


def compare(rows):
    groups = defaultdict(dict)
    for row in rows:
        g = groups[key(row)]
        if row["wave"] in g:
            raise ValueError(
                "Duplicate schedule key within wave, resolve before continuing"
            )
        g[row["wave"]] = row
    paired = {k[:-1] for k, g in groups.items() if "Feb" in g} & {
        k[:-1] for k, g in groups.items() if "Jun" in g
    }
    events = []
    for k, g in groups.items():
        before, after = g.get("Feb"), g.get("Jun")
        row = after or before or g.get("May")
        flags = sorted({f for v in g.values() for f in v["flags"]})
        delta = None
        if before and after:
            if (Decimal(before["area"]), Decimal(before["take"]), before["kind"]) != (
                Decimal(after["area"]),
                Decimal(after["take"]),
                after["kind"],
            ):
                flags.append("Schedule change")
            if not {
                "Share sum",
                "Check extraction",
                "Share area",
                "Date review",
                "Schedule change",
            }.intersection(flags):
                delta = share_distance(before["shares"], after["shares"])
                if delta:
                    flags.append("Share change")
            if before["shares"] != after["shares"] and delta is None:
                flags.append("Unscored change")
        elif k[:-1] in paired:
            flags.append("Only in " + row["wave"])
        events.append(
            dict(
                block=row["block"],
                jl=row["jl"],
                mouza=row["mouza"],
                case=row["case"],
                plot=row["plot"],
                flags=flags,
                delta=delta,
                versions=[
                    dict(
                        related=v.get("other_pages", []),
                        src=v["src"],
                        page=v["page"],
                        wave=v["wave"],
                        issued=v["issued"],
                        area=v["area"],
                        take=v["take"],
                        kind=v["kind"],
                        entries=len(v["shares"]) if v["shares"] is not None else None,
                        total=float(sum(v["shares"]))
                        if v["shares"] is not None
                        else None,
                        spectrum=[float(x) for x in v["shares"]] if delta else None,
                        flags=v["flags"],
                    )
                    for w in ["Feb", "May", "Jun"]
                    if (v := g.get(w))
                ],
            )
        )
    return events


def extract(cache, out, ids, tiles=False):
    out.mkdir(exist_ok=True, parents=True)
    tile_path = cache / "tiles" if tiles else None
    if tile_path:
        tile_path.mkdir(exist_ok=True)
    rows = []
    manifest = {}
    for i in ids:
        path = cache / f"{i}.pdf"
        part = rows_for(i, path, tile_path)
        with fitz.open(path) as doc:
            n = len(doc)
        manifest[i] = dict(
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            pages=n,
            records=len(part),
        )
        rows += part
    events = compare(rows)
    for name, data in [("manifest", manifest), ("events", events)]:
        (out / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
        )
    with (out / "schedules.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[k for k in rows[0] if k not in ("shares", "other_pages")]
            + ["entries", "total", "url"],
        )
        w.writeheader()
        for r in sorted(rows, key=lambda x: (x["src"], x["page"])):
            row = r.copy()
            shares = row.pop("shares")
            row.pop("other_pages", None)
            w.writerow(
                dict(
                    row,
                    flags=" | ".join(r["flags"]),
                    entries=len(shares) if shares is not None else "",
                    total=sum(shares) if shares is not None else "",
                    url=SOURCES[str(r["src"])]["url"] + "#page=" + str(r["page"]),
                )
            )
    print(
        len(manifest),
        "PDFs",
        sum(i["pages"] for i in manifest.values()),
        "pages",
        len(rows),
        "schedules",
        len(events),
        "unique keys",
    )
    print(Counter(f for e in events for f in e["flags"]))
    return rows, events


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=ROOT / "private-cache")
    p.add_argument("--out", type=Path, default=ROOT / "rebuild")
    p.add_argument(
        "--fetch",
        action="store_true",
        help="Download the fixed public source list only. Never overwrite a cached file.",
    )
    p.add_argument(
        "--tiles",
        action="store_true",
        help="Save map-only insets from the highway set in the private cache for training.",
    )
    args = p.parse_args()
    if args.fetch:
        acquire(args.cache, SOURCES)
    extract(args.cache, args.out, SOURCES, args.tiles)
