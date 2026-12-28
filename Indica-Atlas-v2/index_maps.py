"""Index only offsets in exact, publicly linked PDF versions for the offline viewer."""

from pathlib import Path
import argparse, fitz, hashlib, json

ROOT = Path(__file__).parent


def build(cache, out):
    meta = json.loads((out / "manifest.json").read_text())
    result = {}
    for i in range(17, 25):
        raw = (cache / f"{i}.pdf").read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if meta[str(i)]["sha256"] != digest:
            raise ValueError("Changed source")
        loc = {}
        with fitz.open(stream=raw, filetype="pdf") as doc:
            for p in doc:
                imgs = [
                    v for v in p.get_images() if v[2] == v[3] and v[2] in (180, 375)
                ]
                if len(imgs) != 1:
                    continue
                v = imgs[0]
                buf = doc.xref_stream_raw(v[0])
                at = raw.find(buf)
                if at < 0:
                    raise ValueError("Raw stream not found")
                if (
                    v[8] == "FlateDecode"
                    and len(doc.xref_stream(v[0])) != 3 * v[2] * v[3]
                ):
                    raise ValueError("Unexpected encoding")
                loc[p.number + 1] = [at, len(buf), v[8], v[2]]
        if len(loc) != meta[str(i)]["records"]:
            raise ValueError("Incomplete index")
        result[i] = dict(size=len(raw), digest=digest, loc=loc)
    (out / "offsets.json").write_text(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=ROOT / "private-cache")
    p.add_argument("--out", type=Path, default=ROOT / "rebuild")
    a = p.parse_args()
    build(a.cache, a.out)
