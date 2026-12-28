"""Inspect a single paired plot on the same computer using the pinned official files."""

import argparse, base64, hashlib, html, json, secrets, time, urllib.request, webbrowser
from urllib.parse import urlsplit
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from decimal import Decimal
import fitz
from labels import ROOT, label, parse, constrained
from notices import SOURCES, parse_block, key, share_distance

META = json.loads((ROOT / "data/manifest.json").read_text())
VALUES = {(s, p): v for s, p, v in json.loads((ROOT / "data/labels.json").read_text())}
esc = html.escape


def select(mouza, plot):
    records = json.loads((ROOT / "data/events.json").read_text())
    rows = [
        e
        for e in records
        if e["delta"] is not None
        and e["mouza"] == mouza.strip().upper()
        and e["plot"] == plot.strip()
    ]
    if len(rows) != 1:
        raise ValueError(
            "Select one comparable mouza and full plot number from Record audit."
        )
    return rows[0]


def load(i, cache, fetch):
    f = cache / (i + ".pdf")
    if f.is_file():
        buf = f.read_bytes()
    elif fetch:
        url = SOURCES[i]["url"]
        if (
            urlsplit(url).scheme != "https"
            or urlsplit(url).hostname != "cdn.s3waas.gov.in"
        ):
            raise ValueError("Unexpected source.")
        with urllib.request.urlopen(url, timeout=75) as response:
            buf = response.read(60_000_001)
    else:
        raise ValueError(
            f"Local file {f.name} is missing. Provide it in the cache or use --fetch for the linked public versions."
        )
    if hashlib.sha256(buf).hexdigest() != META[i]["sha256"]:
        raise ValueError(
            f"File {i} does not match the source version. No comparison made."
        )
    return buf


def inspect_version(e, v, blob):
    src = str(v["src"])
    with fitz.open(stream=blob, filetype="pdf") as pdf:
        page = pdf[v["page"] - 1]
        text = page.get_text()
        for n in range(v["page"], len(pdf)):
            t = pdf[n].get_text()
            if "LAND SCHEDULE" in t:
                break
            text += "\n" + t
        row = parse_block(src, v["page"], text, True)
        if key(e) != key(row):
            raise ValueError("Plot or document identifier mismatch.")
        rows = parse(text, v["wave"], display=True)
        if not rows or len(rows) != v["entries"] or sum(x for _, x in rows) != 10000:
            raise ValueError("Row validation failed. Inspect the original page.")
        candidates = [
            im for im in page.get_images() if im[2] == im[3] and im[2] in (188, 375)
        ]
        image = None
        if v["wave"] == "Jun" and len(candidates) == 1:
            pix = fitz.Pixmap(pdf, candidates[0][0])
            if pix.colorspace and pix.colorspace.n > 3:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            image = base64.b64encode(pix.tobytes("png")).decode("ascii")
        return rows, image


def render(e, cache, fetch=False):
    first, second = e["versions"]
    x, _ = inspect_version(e, first, load(str(first["src"]), cache, fetch))
    y, image = inspect_version(e, second, load(str(second["src"]), cache, fetch))
    check = constrained([(label(k), s) for k, s in x], [(label(k), s) for k, s in y])
    if (
        check != VALUES[first["src"], first["page"]]
        or share_distance([s for _, s in x], [s for _, s in y]) != e["delta"]
    ):
        raise ValueError("Source rows do not reproduce the comparison.")

    def panel(v, rows):
        entries = "".join(
            f"<tr><td>{i}</td><td>{esc(k)}</td><td>{float(s / Decimal(100)):g}%</td></tr>"
            for i, (k, s) in enumerate(rows, 1)
        )
        return f"<article><h2>{v['wave']} release · p. {v['page']}</h2><p>Memo dated {esc(v['issued'])}. {len(rows)} entries.</p><details><summary>Show printed name fields and shares</summary><table><tr><th>Row</th><th>Extracted field</th><th>Share</th></tr>{entries}</table></details></article>"

    thumb = (
        f'<img alt="June notice map inset" src="data:image/png;base64,{image}">'
        if image
        else "<p>No standard June map inset was found for this record.</p>"
    )
    style = """body{font:16px/1.45 system-ui;margin:32px auto;color:#14312b;background:#f5f4ed;max-width:990px;padding:0 18px}small,summary{color:#16634c}summary{cursor:pointer;font-weight:600}h1,h2{font:normal 32px Georgia}h2{font-size:24px}article{padding:18px;background:#fffef8;border:1px solid #d5ded5;border-radius:12px;min-width:0}section{display:grid;grid-template-columns:1fr 1fr;gap:16px}table{width:100%;border-collapse:collapse;margin-top:16px}th,td{font-size:14px;padding:8px 3px;text-align:left;border-top:1px solid #d5ded5;overflow-wrap:anywhere}td:last-child{text-align:right}img{display:block;max-width:100%;width:355px;margin:20px auto}aside{background:#ede6ce;padding:14px;border-radius:8px;margin:15px 0}@media(max-width:720px){section{grid-template-columns:1fr}}"""
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Indica · Private comparison</title><style>{style}</style>
<body><small>INDICA ATLAS &nbsp; / &nbsp; PRIVATE SOURCE REVIEW</small>
<h1>{esc(e["mouza"].title())} · Plot {esc(e["plot"])}</h1>
<p>Hooghly · JL {esc(e["jl"])} · {esc(e["case"])} · {float(first["area"]):g} acres</p>
<aside>These are entries from two acquisition notices. They cannot establish current title, identity or willingness to sell. Some entries may have a zero share. Verify exact spelling in the source. Keep this tab private.</aside>
<section>{panel(first, x)}{panel(second, y)}</section>
<p>Share distribution difference &nbsp; {e["delta"] / 100:g} percentage points. With identical normalised names required &nbsp; {check / 100:g} points. Spelling differences affect the second measure.</p>
{thumb}<p>Source · Hooghly District, Government of West Bengal. The inset comes from the June notice where present. This view has no GPS scale. Names appear in source order and rows are not paired by identity.</p>
<p>Close this tab when finished. The viewer ends after serving this page. Reloading requires a new run.</p></body></html>""".encode(
        "utf8"
    )


def serve(payload, opener=webbrowser.open, seconds=120):
    route = "/" + secrets.token_urlsafe(24)
    delivered = False

    class OnePage(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(4)

        def do_GET(self):
            nonlocal delivered
            if self.path != route or self.headers.get("Host") != host or delivered:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; img-src data:; style-src 'unsafe-inline'; form-action 'none'",
            )
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            delivered = True

    with HTTPServer(("127.0.0.1", 0), OnePage) as server:
        host = "127.0.0.1:" + str(server.server_address[1])
        url = "http://" + host + route
        server.timeout = 1
        if not opener(url):
            print("Open on this computer only", url, flush=True)
        until = time.monotonic() + seconds
        while not delivered and time.monotonic() < until:
            server.handle_request()
    return delivered


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--mouza", required=True)
    cli.add_argument("--plot", required=True)
    cli.add_argument("--cache", type=Path, default=ROOT / "private-cache")
    cli.add_argument(
        "--fetch",
        action="store_true",
        help="Retrieve missing matching public PDFs into memory only",
    )
    cli.add_argument(
        "--check",
        action="store_true",
        help="Validate the pair without displaying any personal data",
    )
    cli.add_argument(
        "--manual",
        action="store_true",
        help="Print a temporary local link instead of opening a browser",
    )
    args = cli.parse_args()
    e = select(args.mouza, args.plot)
    page = render(e, args.cache, args.fetch)
    if args.check:
        print("Validated both records. Private view was not opened.")
    elif not serve(
        page, opener=(lambda url: False) if args.manual else webbrowser.open
    ):
        print("Viewer timed out without a request.")
