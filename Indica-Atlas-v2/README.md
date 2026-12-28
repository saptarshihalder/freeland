# Indica Atlas 2

An offline land-record research pilot for Project Indica, West Bengal, 28 December 2026.

**Start by opening `Indica-Atlas-v2.html` in a recent desktop browser.** No installation, server, account, payment or outreach is required. The built-in snapshot contains derived fields, source links, fitted window locations and saved evaluation results. It omits names, phone numbers, original notices and map pixels. Source links require internet access and can open documents containing personal information. The app makes no remote request on load.

## What is new

Open **Next check** for two separate experiments. The first replays real notices from Hooghly. The second simulates five-acre site decisions using a diagram of Falta Industrial Park. No evidence about people or sites crosses between the two experiments.

### Check a plot privately

The browser snapshot intentionally contains no names. For one of the 162 comparable plots, open Record audit and expand **Inspect map and listed parties locally** to see the command for that exact plot. After setting up Python below, try the following from the extracted project folder on your own computer.

```sh
python private_plot.py --mouza ADAN --plot 591 --fetch
```

- With `--fetch` the helper obtains the two matching public PDFs from the official site if they are absent locally. These requests reveal the PDFs requested to the source. They are processed in memory. To stay offline, put your own original copies in `private-cache` with numeric filenames from `sources.json` and omit `--fetch`. For Adan the filenames are `31.pdf` and `6.pdf`.
- It checks both source file digests, plot identifiers, counts, share totals and agreement with the stored comparisons. It stops on a mismatch. `--check` runs validation without displaying the private view.
- The helper opens a one-use page on `127.0.0.1` in your default browser. It binds to a random port and ends after serving the page once or waiting two minutes. `--manual` prints a temporary local URL. Close the page when done. Do not share its URL, screenshots, PDFs or a local cache. Browser extensions and people who can access the device may still see the page.
- The June inset is an illustration from that source page. It cannot establish a boundary. Both releases show name fields in source order, including zero rows, under closed disclosures. These are historical notice entries. Relationship and address text are stripped heuristically. Review the original pages if a label looks incomplete. No identity is inferred.
- Consult [Hooghly District’s website policies](https://hooghly.nic.in/website-policies/) before using or reproducing source material. Do not publish or redistribute it without the appropriate permission.

### Reproduce the V2 results

```sh
python replay.py
node test_decisions.js
python -m unittest test_audit test_review -v
```

`replay.py` repeats the evaluation on the supplied earlier fields and writes `rebuild/replay.json`. The original is `data/replay.json`. All 162 schedules eligible from the February fields have a score in June. If coverage changes, the script stops. The original data labels are masked by the evaluation loop, not hidden from someone inspecting the files.

The six policies are file ID and page order, shuffled order, descending February entries, updated mouza score, the same score with entry count breaking ties and nearby-page updates. The ordinary adaptive queue uses the posterior mean (1 + hits) / (2 + checks) in each mouza. The local heuristic gives checked records in the same mouza a fractional weight of 0.5 + 0.5 × 2^(-page gap / 5). Every run uses a shared uniform tie order. The 2,048 runs use seed 1228. The first run powers the interactive replay. It is a development comparison on one historical dataset. Neither pass probabilities for Falta nor changes in title are inferred from it.

The name-field comparison is separate. After collecting the original PDFs using the workflow below, run `python labels.py --cache private-cache`. The result is `rebuild/labels.json`. Each row stores only February source ID, page number and constrained distance in units of 1/10,000. This procedure uses exact normalized labels, zero-padding unmatched rows, with no fuzzy identity matching. It adds three flags to the 137 already in the first snapshot, making 140. Zero shares do not contribute to the distance. Spelling, different reporting conventions and extraction errors can create large distances.

### Decision mathematics

`decisions.js` treats each of the eight minimal connected sites as a conjunction of checks. The site decision is their logical OR. A pass deletes one requirement from every clause. Failure removes each clause requiring it. Duplicate clauses and supersets can be dropped. The resulting minimal family is a sufficient state for independent tests at fixed probabilities or an adversarial choice of each conditional probability within a fixed interval. Each step minimises check cost plus the worst expected future cost under the permitted probabilities. Only a fully satisfied clause or the absence of possible clauses can end a run. It assumes binary, correct and obtainable answers.

The best fixed order is computed by subset dynamic programming. For a prefix S the probability of still being undecided equals the difference of expected truth with all untested bits set to one and all untested bits set to zero. Both arrays use a product-distribution transform in O(n × 2^n). Add that probability times the next check cost to the cost of the best suffix.

The best priority order additionally skips irrelevant checks. For each prefix and possible next variable its weight is the probability that changing it could change the decision under some completion of the other variables. A skipped variable stays irrelevant under later restrictions. The code precomputes these probabilities by enumerating local assignments within independent components and multiplying by the chance that no other component has succeeded. Required common gates are accounted for separately. This model handles the actual eight-option diagram, up to 18 decision variables and 10 per priority component. The general problem remains exponential.

The exact adaptive, fixed and priority rules are checked against all binary assignments in the equal, mixed and shared scenarios. For small cases, independent tests compare every permutation, every partial assignment and three uncertainty radii. `data/decisions.json` records the reference costs. To regenerate this reference in a disposable copy run `node test_decisions.js --save`. Source availability, costs and positive outcomes are hypothetical. The model cannot verify an actual land purchase.


## Original tools retained in version 2

1. **Record audit.** Enter `3101` and check Ghoradaha. Select the two-release filter or open Adan 591 from Model tests. A conflict is a reason to examine a document. An unflagged row can still be wrong. Use Clear filters to see all rows.
2. **Map fit.** The initial view shows the 119-window group in Paschim Thakurani Chak. The rectangles indicate image extents, not property boundaries. To see original drawings, select Original PDF, save the original file and choose Open local PDF. The browser checks the exact file length and SHA-256 against the snapshot before decoding local images. Reprinting as PDF changes the bytes. Only seven of the eight files support the browser layer. Use the optional Python workflow below for the JPEG 2000 file. All eight support the diagram without any download.
3. **Site planner.** Keep the five-acre target and allow one lost plot. Click F6 and inspect the second option. Try removing a whole block or losing the entire source. This separate Falta experiment uses a schematic and does not depend on the Hooghly notices. The shortlists assume that the remaining plots can be used together. No parcel's availability has been established.
4. **Requests.** This is a fictional purchase exercise. Adjust the buyer fields, export the small JSON file and load it in another local copy. The other side can compare private preferences, dismiss the request or preview a reply. Only district, use, minimum area in quarter acres, offer in lakh rupees per acre, UTC expiry day and a format marker are exported. Buyer requests expire after 30 UTC day boundaries. No plot, person or response is exported. There is no central service, buyer authentication or automatic notification. The two roles share a screen in this demo. Use separate devices for a private test.
5. **Model tests.** Compare the highway development test, cross-template transfer and adaptation. The target is agreement with the corresponding schedule's full LR plot string. It measures neither ownership nor title accuracy.

`Indica-Review-Study.pdf` contains results, mathematical reasoning, examples, links and a proposed follow-up study.

## Reproduce from the bundled data

Use Python 3.12. This project was run on CPU with Python 3.12.16. The HTML build only uses the standard library. The other Python commands use the dependencies in `requirements.txt`. Node.js 24 was used for the independent solver tests. Run commands from this directory.

```sh
python build.py
python -m venv .venv
```

Activate the environment with `.venv\Scripts\activate.bat` in Windows Command Prompt or `source .venv/bin/activate` on Linux or macOS.

```sh
python -m pip install -r requirements.txt
python -m unittest test_audit test_review -v
node test_planner.js
node test_decisions.js
```

The twelve Python tests include 150 comparisons of share distance to all permutations, example cases, calendar checks, totals, reader agreement, group coverage and a known synthetic transform. The original JavaScript planner test compares 450 small problems to independent exhaustive searches and checks 3,267 survival scenarios. To repeat the final map fit without the original PDFs, copy `data/overlap.json` and `data/schedules.csv` to a new `rebuild` folder and run `python register.py`.

Optional end-to-end UI tests use Playwright. They check four screen widths, simulated losses, filter behavior, a local request round trip, expiry, unknown fields and unexpected network requests.

```sh
python -m pip install playwright
python -m playwright install chromium
python browser_check.py
```

## Recreate the snapshot from the source documents

The [Hooghly District acquisition page](https://hooghly.nic.in/land-acquisition/) was the source of the schedule documents. `sources.json` lists the 32 selected PDFs and their publication folders. The source IDs are local labels, not government identifiers. Review the [district policies](https://hooghly.nic.in/website-policies/) before use. Keep any source copies, generated tiles and private review file local. Do not publish originals or personal details. No original PDFs are needed to run the supplied viewer or the tests above.

1. Put your lawful local copies in `private-cache` under the numeric source ID followed by `.pdf`. Alternatively, add `--fetch` to the first command to download missing files from the fixed list of district CDN links, one at a time. This optional step makes network requests. There is no login, crawler or CAPTCHA handling. A file that already exists will be reused. If a source is withdrawn or changed, use the bundled snapshot for reproducible analysis.
2. Compare `rebuild/manifest.json` to `data/manifest.json` before using the snapshot's positions or reporting identical results. Do not force a new file into an old template. Results belong to the recorded document versions.
3. Run the following from the project directory. The scripts write new derived data to `rebuild`. They do not replace the shipped results. `python build.py` always uses the pinned `data` directory because the displayed text and experiments refer to that snapshot.

```sh
python notices.py --tiles
python index_maps.py
python reader.py --tiles private-cache/tiles --out rebuild
python overlap.py --workers 4
python register.py
```

- Add `--tesseract` to the reader command to also reproduce the simple OCR baseline. It requires Tesseract 5.5.0 with English data on PATH. Different native libraries and CPU implementations can affect numerical rounding and matches near a threshold.
- Run `python reader.py --read private-cache/tiles/19-1.bin` for a single prediction using the shipped highway weights. This is an inference example on a training source. The published metrics use separate models per fold.
- Run `python compare.py private-cache/31.pdf private-cache/6.pdf` to compare two Adan railway releases. Add `--all` to include unflagged items. The comparator accepts two files in the same EDFC/ROB template and case, earlier file first. It does not support general land records, scans or other states. Confirm that the parsed schedule count agrees with the source before relying on a difference.
- Run `python build.py --private-insets private-cache/tiles` after extracting matching PDFs. This generates `private-cache/Private-map-review.html` with the highway map layers embedded locally, including the eighth file. It checks the original highway PDFs against the snapshot. Always regenerate tiles from those PDFs before this step.
- The supplied snapshot covers upload folders February, May and June 2026. A publication folder is distinct from a printed memo date or a legally effective date.

## Data and assumptions

| File | Purpose |
| --- | --- |
| `data/manifest.json` | SHA-256, page counts and schedule counts for the 32 input files |
| `data/schedules.csv` | One row per extracted schedule with a source page. Import plot numbers as text so spreadsheet tools preserve suffixes |
| `data/events.json` | 1,606 location, case and plot keys, version lists, flags and share discrepancies |
| `data/reader.json` and `data/external.json` | Per-example predictions, margins and training counts for highway and railway evaluation |
| `data/reader.npz` | Final highway character classifier, stored in plain numerical and string arrays without pickle |
| `data/overlap.json` | Initial pair transforms and a sampled cross-file control |
| `data/frames.json` and `data/offsets.json` | Local fitted image poses and stream locations for exact PDF versions |
| `data/falta.json` | Manual transcription of plot rows, excluded labels, schematic blocks and WBIIDC source URLs |

**Reconciliation.** The key is block, JL number, mouza, acquisition case and full LR plot string. Plot 80 and 80/545 stay distinct. The parser handles the observed PDF text templates. Rules test calendar validity, areas, repeated map bytes, share totals, presence across paired releases and changes. Rule counts overlap. Only 162 of 188 paired keys pass the comparison checks. Half the L1 distance between sorted, zero-padded share vectors gives the minimum change under arbitrary relabelling. A change can reflect a reporting convention. A stable vector cannot prove that the holders remained the same. No private owner index is generated.

**Reading numbers.** A radial-basis support vector classifier reads four character slots in a normalized map header. Training uses numeric schedule strings of one to four digits. Every target village and its exact target strings are excluded when generating its development predictions. The adapted railway model also uses other railway villages. Model selection used the development results. The final shipped weights train on all eligible highway samples. Margin 0.5 is a review heuristic. Never silently replace slash IDs with a predicted suffix.

**Alignment.** The core image features come from map linework after the header is removed. The matcher uses normalized SIFT descriptors and a ratio threshold of 0.73, a near-upright RANSAC similarity fit with at least ten inliers, a minimum inlier fraction of 0.68, spatial spread, at least 32% coverage and normalized detail correlation of at least 0.73. Shared-image conflicts are excluded. A retained edge must have an alternative path through a third image that agrees within three normalized pixels on four corners and the centre. A least-squares fit anchors one view per group. Internal fit and the 10,000 negative controls cannot certify geography. Multiple pages can show essentially the same drawing.

**Optimisation.** All areas use thousandths of an acre. A block is a side-adjacency graph inferred from the [WBIIDC plan](https://wbiidc.wb.gov.in/assets/pdf/Maps/Land%20Use%20Map%20of%20Sector-V-newModel.pdf) and the [plot list](https://wbiidc.wb.gov.in/images/pdf/plot_details.pdf). The [park page](https://wbiidc.wb.gov.in/faltas5) reports a different available total. The solver minimizes checks, then total area, across shortlists with no allowed failure set that destroys every connected site. It enumerates subsets within each block and has a 16-plot block limit. Access, zoning, legal status, real prices, different reports and landholder preferences could change the outcome.

## A testable next research result

Freeze a pipeline before collecting another district. Keep repeated drawings in the same fold. Manually annotate a random sample on your own computer, including easy cases and records where the readers disagree. Separate the printed caption, the scheduled number and whether geometry actually matches. Count false merges, unresolved items, polygon errors and time per verified document.

For each site, maintain several plausible histories and a choice to abstain. Give a false recommendation a prespecified cost. For a candidate document, compute the reduction in minimum expected decision loss after observing it, averaged over its possible outcomes, then subtract retrieval cost. Compare that policy with random, newest-first and highest-uncertainty review on held-out releases. Report documents checked per decision **at the same false-recommendation rate and coverage**. Separately stress-test correlated errors such as every plot relying on the same outdated sheet.

Official boundaries, current ownership, unrecorded inheritance and willingness to sell are outside this dataset. Keep conflicting claims and source pages visible until an appropriate authoritative event resolves them. No automated step in this project changes a public record, establishes title or sends a message.
