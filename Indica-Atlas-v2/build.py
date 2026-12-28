"""Build an offline research report from the verified pilot snapshot."""

from pathlib import Path
import argparse, base64, json, hashlib

ROOT = Path(__file__).parent
p = argparse.ArgumentParser(description=__doc__)
p.add_argument(
    "--private-insets",
    type=Path,
    help="Optional private tiles folder. Local inspection only. Do not redistribute the resulting page.",
)
args = p.parse_args()
data = {
    s: json.loads((ROOT / "data" / f"{s}.json").read_text(encoding="utf8"))
    for s in [
        "falta",
        "reader",
        "external",
        "events",
        "frames",
        "offsets",
        "replay",
        "labels",
    ]
}
data["sources"] = json.loads((ROOT / "sources.json").read_text(encoding="utf8"))
label_values = {(sid, p): v for sid, p, v in data.pop("labels")}
for row in data["events"]:
    first = row["versions"][0]
    value = label_values.get((first["src"], first["page"]))
    if value is not None:
        row["strict"] = value
        if value > 0 and row["delta"] == 0:
            row["flags"].append("Name field")
dest = ROOT / "Indica-Atlas-v2.html"
if args.private_insets:
    for sid, meta in data["offsets"].items():
        pdf = args.private_insets.parent / (sid + ".pdf")
        if (
            not pdf.exists()
            or hashlib.sha256(pdf.read_bytes()).hexdigest() != meta["digest"]
        ):
            raise ValueError(
                "Use the original, matching highway PDFs and regenerate their tiles before building. Check file "
                + sid
                + ".pdf"
            )
    data["images"] = {}
    dest = args.private_insets.parent / "Private-map-review.html"
    for sid, frame in data["frames"].items():
        for group in frame["groups"]:
            for page in group["poses"]:
                key = sid + "-" + page
                raw = (args.private_insets / (key + ".bin")).read_bytes()
                kind = "png" if raw.startswith(b"\x89PNG") else "jpeg"
                data["images"][key] = (
                    "data:image/"
                    + kind
                    + ";base64,"
                    + base64.b64encode(raw).decode("ascii")
                )
html = (ROOT / "report.html").read_text(encoding="utf8")
assert html.count("__PLANNER__") == 1 and html.count("__DATA__") == 1
html = html.replace("__PLANNER__", (ROOT / "planner.js").read_text(encoding="utf8"))
html = html.replace(
    "__DATA__",
    json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c"),
)
for marker, name in [
    ("__DECISIONS__", "decisions.js"),
    ("__INTERACTIVE__", "interactive.js"),
    ("__REVIEW_CSS__", "review.css"),
    ("__REVIEW__", "review.html"),
]:
    assert html.count(marker) == 1
    html = html.replace(marker, (ROOT / name).read_text(encoding="utf8"))
dest.write_text(html, encoding="utf8")
print("Report built", dest)
