"""Optional offline UI tests. Install playwright and its Chromium browser separately."""

from pathlib import Path
from playwright.sync_api import sync_playwright
from tempfile import TemporaryDirectory
import json, os, time

ROOT = Path(__file__).parent


def check(browser, width):
    view = browser.new_page(viewport={"width": width, "height": 960})
    view.set_default_timeout(5000)
    failures = []
    view.on("pageerror", lambda e: failures.append(str(e)))
    view.on(
        "request",
        lambda request: (
            failures.append(request.url)
            if request.url.startswith(("http:", "https:"))
            else None
        ),
    )
    view.goto((ROOT / "Indica-Atlas-v2.html").as_uri())

    def tab(name):
        view.click(f"button[data-page={name}]")
        assert view.evaluate("document.body.scrollWidth") <= width

    view.set_default_timeout(18000)
    tab("review")
    assert view.locator("#labelExamples button").count() == 3
    assert "10.09" in view.inner_text("#budgetBar")
    view.fill("#budget", "80")
    assert "15.47" in view.inner_text("#budgetBar")
    view.click("#reveal")
    view.click("#seePair")
    assert "private_plot.py" in view.text_content("#evidence")
    tab("review")
    view.click("#replayReset")
    view.click("#labelExamples button:first-child")
    assert "Name field" in view.inner_text("#evidence")
    tab("review")
    view.click("#simulate")
    view.locator("#caseSelect:enabled").wait_for()
    assert "Check F6" in view.inner_text("#decision")
    assert "3.66" in view.inner_text("#decisionBench")
    assert view.evaluate("document.body.scrollWidth") <= width
    view.click("#failed")
    assert "H14" in view.inner_text("#decision")
    view.click("#undoStep")
    view.click("#passed")
    assert "F5" in view.inner_text("#decision")
    view.click("#passed")
    assert "One site passes" in view.inner_text("#decision")
    view.select_option("#caseSelect", "mixed")
    view.locator("#caseSelect:enabled").wait_for()
    assert "F7" in view.inner_text("#decision")
    view.select_option("#caseSelect", "shared")
    view.locator("#caseSelect:enabled").wait_for()
    view.click("#failed")
    assert "All eight" in view.inner_text("#decision")
    view.select_option("#spread", ".15")
    view.locator("#caseSelect:enabled").wait_for()
    assert "upper expected cost" in view.inner_text("#savings")
    view.click("#openPlan")
    assert view.locator("#plan").is_visible()
    tab("audit")
    view.click("#reset")
    view.select_option("#filter", "Shared inset")
    assert view.locator("#rows button").count() == 4
    view.click("#reset")
    view.fill("#query", "80/545")
    assert "80/545" in view.inner_text("#evidence")
    tab("maps")
    for i in range(17, 25):
        view.select_option("#mapPlace", str(i))
        assert view.locator("#surface polygon").count() >= 3
    view.click("#mapInspect")
    assert view.locator("#audit").is_visible()
    tab("plan")
    view.click("[data-unit=F6]")
    assert "5.01" in view.inner_text("#survival")
    view.click("#witness")
    assert "No option" in view.inner_text("#survival")
    view.click("#restore")
    view.select_option("#mode", "source")
    assert "cannot be guaranteed" in view.inner_text("#summary")
    tab("research")
    assert "98.3%" in view.inner_text("#metrics")
    view.click("#adan")
    assert "50 percentage points" in view.inner_text("#evidence")
    tab("requests")
    assert "Possible match" in view.inner_text("#localResult")
    view.click("#reply")
    assert "Draft only" in view.inner_text("#response")
    view.click("#pass")
    assert view.is_disabled("#reply")
    view.fill("#ownAmount", "41")
    assert "price" in view.inner_text("#because")
    with TemporaryDirectory() as d:
        f = Path(d) / "demo.json"
        with view.expect_download() as download:
            view.click("#exportNeed")
        download.value.save_as(f)
        row = json.loads(f.read_text())
        assert set(row) == {"district", "use", "lakh", "quarters", "until", "format"}
        assert row["lakh"] == 25 and row["quarters"] == 8
        view.fill("#wantAmount", "44")
        assert not view.is_disabled("#reply")
        view.set_input_files("#needFile", f)
        view.get_by_text("Request opened locally.", exact=False).wait_for()
        assert view.is_disabled("#reply")
        assert view.input_value("#ownAmount") == "41"
        for bad in [
            dict(row, extra="text"),
            dict(row, until=int(time.time() / 86400) - 1),
        ]:
            f.write_text(json.dumps(bad))
            view.evaluate("document.getElementById('fileStatus').textContent=''")
            view.set_input_files("#needFile", f)
            view.get_by_text("Unsupported or expired", exact=False).wait_for()
    assert not failures, failures
    view.close()
    print("All offline interactions passed at width", width)


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROME_BIN"))
        for w in [320, 390, 780, 1200]:
            check(browser, w)
        browser.close()
