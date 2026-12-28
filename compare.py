"""Compare two local, matching-format Hooghly rail notice PDFs without exporting identities."""

import argparse, json
from pathlib import Path
from notices import SOURCES, rows_for, compare, clean_date


def diff(first, second):
    SOURCES["-1"] = {"wave": "Feb"}
    SOURCES["-2"] = {"wave": "Jun"}
    x = rows_for("-1", first)
    y = rows_for("-2", second)
    if not all(r["case"].startswith("EDFC/ROB/") for r in x + y):
        raise ValueError(
            "This two-version tool only handles the EDFC/ROB schedule format."
        )
    keys = lambda rows: {(r["block"], r["jl"], r["mouza"], r["case"]) for r in rows}
    if len(keys(x)) != 1 or keys(x) != keys(y):
        raise ValueError(
            "These files do not describe the same single project and location."
        )
    result = compare(x + y)
    for event in result:
        event["flags"] = [
            f.replace("Jun", "second file").replace("Feb", "first file")
            for f in event["flags"]
        ]
        versions = event["versions"]
        for v in versions:
            v["file"] = "first" if v.pop("src") == -1 else "second"
            del v["wave"]
        if len(versions) == 2:
            dates = [clean_date(v["issued"]) for v in versions]
            if all(dates) and dates[1] <= dates[0]:
                event["flags"].append("Review document order")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("first", type=Path)
    p.add_argument("second", type=Path)
    p.add_argument("--all", action="store_true", help="Include keys with no flags")
    args = p.parse_args()
    result = diff(args.first, args.second)
    print(json.dumps([e for e in result if args.all or e["flags"]], indent=2))
