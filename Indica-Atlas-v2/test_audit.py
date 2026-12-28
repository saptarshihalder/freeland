import itertools, unittest, json, random
from pathlib import Path
from decimal import Decimal
from notices import share_distance, clean_date, key

ROOT = Path(__file__).parent


def data(file):
    return json.loads((ROOT / "data" / (file + ".json")).read_text(encoding="utf8"))


class Checks(unittest.TestCase):
    def test_minimum(self):
        rng = random.Random(19)

        def shares():
            p = sorted([0, 10000] + rng.sample(range(1, 10000), rng.randint(1, 4)))
            return [b - a for a, b in zip(p, p[1:])]

        for _ in range(150):
            a, b = shares(), shares()
            n = max(len(a), len(b))
            x, y = [s + [0] * (n - len(s)) for s in [a, b]]
            best = min(
                sum(abs(j - k) for j, k in zip(x, z)) / 2
                for z in itertools.permutations(y)
            )
            self.assertEqual(share_distance(a, b), best)
        self.assertEqual(share_distance([10000], [5000, 0, 5000]), 5000)
        self.assertIsNone(share_distance([9100], [10000]))
        self.assertEqual(
            share_distance([Decimal("514.5"), Decimal("9485.5")], [515, 9485]), 0.5
        )

    def test_dates(self):
        self.assertIsNone(clean_date("29.02.2026"))
        self.assertEqual(clean_date("29.02.2024"), "2024-02-29")
        self.assertEqual(clean_date("29.1.26"), "2026-01-29")

    def test_integrity(self):
        ev = data("events")
        self.assertEqual(len({key(r) for r in ev}), len(ev))
        self.assertEqual(len(ev), 1606)
        self.assertEqual(sum(len(r["versions"]) for r in ev), 1794)
        self.assertEqual(sum(r["delta"] is not None for r in ev), 162)
        self.assertEqual(sum(bool(r["delta"]) for r in ev), 23)
        self.assertEqual(sum(bool(r["flags"]) for r in ev), 137)
        self.assertEqual(sum("Area bounds" in r["flags"] for r in ev), 2)
        self.assertEqual(sum("Shared inset" in r["flags"] for r in ev), 4)
        self.assertEqual(sum(v["pages"] for v in data("manifest").values()), 2784)
        self.assertEqual(
            5000,
            next(e["delta"] for e in ev if e["mouza"] == "ADAN" and e["plot"] == "591"),
        )
        self.assertEqual(
            {"80", "80/545"},
            set(
                e["plot"]
                for e in ev
                if e["mouza"] == "BARA MALLICKPUR" and e["plot"].startswith("80")
            ),
        )

    def test_reader(self):
        for name, size, matches in [("reader", 1370, 1347), ("external", 235, 175)]:
            r = data(name)
            self.assertEqual(len(r), size)
            self.assertEqual(sum(x["read"] == x["truth"] for x in r), matches)
            self.assertEqual(len({(i["src"], i["page"]) for i in r}), size)
        self.assertEqual(sum(x["adapt"] == x["truth"] for x in data("external")), 205)

    def test_frames(self):
        f = data("frames")
        raw = data("overlap")
        self.assertEqual((raw["controls"], raw["passing"]), (10000, 0))
        aggregate = lambda x: sum(d[x] for d in f.values())
        self.assertEqual(
            [aggregate(x) for x in ["pairs", "windows", "raw", "retained", "covered"]],
            [133645, 1370, 7323, 7277, 1297],
        )
        groups = [g for v in f.values() for g in v["groups"]]
        self.assertEqual(len(groups), 87)
        self.assertEqual(max(len(g["poses"]) for g in groups), 119)
        self.assertLess(max(g["rms"] for g in groups), 0.18)
        self.assertEqual(sum(g["edges"] for g in groups), aggregate("retained"))
        for d in f.values():
            self.assertEqual(sum(len(g["poses"]) for g in d["groups"]), d["covered"])
            self.assertEqual(
                len(set(page for g in d["groups"] for page in g["poses"])), d["covered"]
            )

    def test_fit(self):
        import numpy as np
        from register import fit_group, pose

        a = pose([1.012, 0.005, 11, 24])
        b = pose([0.91, 0.008, -20, 8])
        e = {
            (1, 2): np.linalg.inv(a),
            (1, 3): np.linalg.inv(b),
            (2, 3): np.linalg.inv(b) @ a,
        }
        g = fit_group({1, 2, 3}, e)
        self.assertAlmostEqual(g["rms"], 0.0, places=6)
        for p, v in [(2, a), (3, b)]:
            self.assertTrue(np.allclose(g["poses"][p], v[:2].ravel()))


if __name__ == "__main__":
    unittest.main()
