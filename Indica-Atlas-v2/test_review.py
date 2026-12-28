"""Offline regression tests for the replay, printed fields and private viewer."""

import json, itertools, unittest, random
from decimal import Decimal
from pathlib import Path
from threading import Thread
from urllib.request import build_opener, ProxyHandler
from queue import Queue
import numpy as np
from labels import constrained, parse, label
from private_plot import select, serve
from replay import examples, orders, earlier, RUNS

ROOT = Path(__file__).parent


class Review(unittest.TestCase):
    def test_fields(self):
        u = "1 ) EXAMPLE Alpha, village\nShare : 6000 Share Area : 0.6 Acres\n2 ) EXAMPLE Beta, village\nShare : 4000 Share Area : 0.4 Acres"
        v = "1\nEXAMPLE Beta wife of Other , sample\nShare : 4000\nShare Area : 0.4 Acres\n2\nEXAMPLE Alpha son of Other, sample\nShare : 6000\nShare Area : 0.6 Acres"
        a, b = parse(u, "Feb"), parse(v, "Jun")
        self.assertEqual(constrained(a, b), 0)
        self.assertEqual(
            constrained(a, parse(v.replace("Alpha", "Alphaa"), "Jun")), 6000
        )
        self.assertEqual(parse(v, "Jun", True)[1][0], "EXAMPLE Alpha")
        self.assertIsNone(parse(v.replace("2\n", "4\n"), "Jun"))
        self.assertEqual(label("A. B., sample"), label("A b son of Other, sample"))

    def test_distance(self):
        rng = random.Random(30)
        for i in range(80):

            def gen():
                return [
                    (rng.choice("abc"), Decimal(rng.randrange(0, 1000)) / 2)
                    for _ in range(3)
                ]

            a, b = gen(), gen()
            raw = sum(s for k, s in a + b)
            score = max(
                sum(min(x, y) for (j, x), (k, y) in zip(a, p) if j == k)
                for p in itertools.permutations(b)
            )
            self.assertEqual(constrained(a, b), raw / 2 - score)

    def test_earlier(self):
        events = json.loads((ROOT / "data/events.json").read_text())
        x, y = examples()
        self.assertEqual(
            x.tolist(),
            [
                list(s)
                for s in earlier([dict(versions=[r["versions"][0]]) for r in events])
            ],
        )
        self.assertEqual((len(y), y.sum()), (162, 23))
        self.assertEqual(select("Adan", "591")["delta"], 5000)
        with self.assertRaises(ValueError):
            select("Adan", "591/1")

    def test_no_peek(self):
        x, y = examples()
        # Change only unseen outcomes after a specific policy's 15th reveal.
        for name, out in orders(x, y, 1):
            z = 1 - y
            z[out[0, :15]] = y[out[0, :15]]
            other = dict(orders(x, z, 1))[name]
            np.testing.assert_array_equal(other[0, :16], out[0, :16])

    def test_data(self):
        p = json.loads((ROOT / "data/replay.json").read_text())
        x, y = examples()
        self.assertEqual(p["examples"], x.tolist())
        self.assertEqual(p["labels"], y.tolist())
        self.assertEqual(p["runs"], RUNS)
        for key, traces in orders(x, y, 1):
            self.assertEqual(traces[0].tolist(), p["scores"][key]["trace"])
            curve = p["scores"][key]["mean"]
            self.assertEqual(curve[-1], 23)
            self.assertTrue(all(0 <= b - a <= 1.0001 for a, b in zip(curve, curve[1:])))
        vs = {
            (s, p): v for s, p, v in json.loads((ROOT / "data/labels.json").read_text())
        }
        self.assertEqual(len(vs), 162)
        extra = 0
        for (s, page, _), value in zip(x, y):
            self.assertIsNotNone(vs[s, page])
            if not value and vs[s, page] > 0:
                extra += 1
        self.assertEqual(extra, 3)

    def test_once(self):
        inbox = Queue()
        t = Thread(
            target=serve,
            args=(b"example", lambda u: inbox.put(u) or True, 5),
            daemon=True,
        )
        t.start()
        url = inbox.get(timeout=2)
        self.assertTrue(url.startswith("http://127.0.0.1:"))
        with build_opener(ProxyHandler({})).open(url, timeout=3) as r:
            self.assertEqual(r.headers["Cache-Control"], "no-store")
            self.assertEqual(r.read(), b"example")
        t.join(2)
        self.assertFalse(t.is_alive())


if __name__ == "__main__":
    unittest.main()
