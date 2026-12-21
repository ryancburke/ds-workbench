"""Exercise the actual standalone file in a browser including recovery from a stale record."""
import os

import pytest

from ds_workbench.reader import PAGE
from tests.test_reader import issue

pytestmark = pytest.mark.skipif(os.getenv("RUN_BROWSER_TESTS") != "1", reason="set RUN_BROWSER_TESTS=1")


@pytest.fixture(scope="module")
def browser():
    from selenium import webdriver
    opts = webdriver.ChromeOptions()
    opts.add_argument("--headless=new")
    opts.add_argument("--disable-background-networking")
    opts.set_capability("goog:loggingPrefs", {"browser": "ALL"})
    with webdriver.Chrome(options=opts) as client:
        yield client
        assert not [e for e in client.get_log("browser") if e["level"] == "SEVERE"]


@pytest.mark.parametrize("size", [390, 1230])
def test_local_selection_and_recovery(browser, tmp_path, size):
    from selenium.webdriver.support.ui import WebDriverWait
    packets = issue(tmp_path)
    root = tmp_path/"records"
    wait = WebDriverWait(browser, 5)
    find = lambda name: browser.find_element("id", name)
    browser.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                            dict(width=size, height=920, deviceScaleFactor=1, mobile=size<500))
    browser.get(PAGE.resolve().as_uri())
    find("demo").click()
    wait.until(lambda _: "Synthetic example" in find("status").text)
    assert not browser.find_elements("css selector", "details[open]")
    assert not find("armTable").is_displayed() and not find("note").is_displayed()
    assert find("scope").is_displayed() and "No outcome rows replayed" in find("scope").text
    for key in ("checks", "comparison", "netVerdict") if size > 500 else ("checks", "netVerdict"):
        assert browser.execute_script("return arguments[0].getBoundingClientRect().bottom <= innerHeight",find(key))
    assert "Below" in find("net").text and "Saved gross" in find("net").text
    assert "Low − floor" in find("net").get_attribute("textContent")
    assert "variance" in find("armBrief").text
    assert "falls short" in find("netVerdict").text and "Before fees" in find("comparison").text
    find("newFee").clear()
    find("newFee").send_keys("1.25")
    assert "meets the floor" in find("netVerdict").text
    find("newFee").send_keys("x")
    assert not find("netVerdict").is_displayed() and "Revised fee" not in find("note").get_attribute("textContent")
    find("reset").click()
    find("report").send_keys(str(tmp_path/"review.json"))
    wait.until(lambda _: "Unverified" in find("status").text)
    assert not find("fields").is_displayed()
    assert not browser.find_elements("tag name", "img")
    assert "<img src=x>" in find("experiment").text.lower()
    find("files").send_keys(str(root/"plan.json")+"\n"+str(tmp_path/"assignments.csv"))
    wait.until(lambda _: find("checks").text.count("Matched") == 2)
    assert "Needed" in find("checks").text and "Unverified" in find("status").text
    assert "receipt.sha256" in find("status").text and "Decision on hold" in find("note").get_attribute("textContent")
    assert "For investigation only" in find("conclusion").text
    find("files").send_keys(str(root/"receipt.sha256"))
    wait.until(lambda _: find("fields").is_displayed())
    assert "IDs and assigned arms agree" in find("status").text and "No recorded hold" in find("status").text
    for name,value in zip(["oldFee","newFee","floor"],["0","1.95","0.65"]):
        find(name).send_keys(value)
    assert "Revised" in find("net").text
    assert "Recalculated 95% Welch" in find("recalculated").text
    assert "within tolerance" in find("note").get_attribute("textContent")
    find("precision").click()
    find("calculation").find_element("tag name","summary").click()
    assert "Implied multiplier" in find("math").text
    find("memo").find_element("tag name","summary").click()
    assert "Revised fee" in find("note").text
    browser.execute_script("window.dispatchEvent(new Event('beforeprint'))")
    assert find("facts").is_displayed()
    browser.execute_script("window.dispatchEvent(new Event('afterprint'))")
    assert not find("facts").is_displayed() and find("note").is_displayed() and find("math").is_displayed()
    assert browser.execute_script("return document.documentElement.scrollWidth <= arguments[0]", size)
    assert "0199" not in find("view").text
    bad = tmp_path/"bad.sha256"
    bad.write_text("0"*64)
    find("files").send_keys(str(bad))
    wait.until(lambda _: "Records disagree" in find("status").text)
    assert "Fee comparison withheld" in find("feeHold").text
    assert "receipt.sha256" in find("note").get_attribute("textContent") and "Decision on hold" in find("comparison").text
    assert not find("netVerdict").is_displayed() and "Before fees" not in find("conclusion").text
    assert not find("fields").is_displayed() and "Revised" not in find("note").get_attribute("textContent")
    find("files").send_keys(str(root/"receipt.sha256"))
    wait.until(lambda _: find("fields").is_displayed())
    assert find("newFee").get_attribute("value") == ""
    find("clear").click()
    assert "Unverified" in find("status").text
    find("reset").click()
    assert "D14" not in find("view").get_attribute("textContent")
    bad = tmp_path/"other.json"
    bad.write_text(packets["report"].replace("D14","D16"))
    find("report").send_keys(str(bad))
    wait.until(lambda _: "contents changed" in find("error").text)
    assert not find("view").is_displayed()
    assert not browser.execute_script("return performance.getEntriesByType('resource').map(e=>e.name)")


@pytest.mark.parametrize("binary", [False, True])
def test_matching_records_do_not_clear_an_override(browser, tmp_path, binary):
    from selenium.webdriver.support.ui import WebDriverWait
    issue(tmp_path, binary=binary, override={"action":"<img src=x>", "reason":"manual"})
    wait = WebDriverWait(browser, 5)
    find = lambda name: browser.find_element("id", name)
    browser.get(PAGE.resolve().as_uri())
    find("report").send_keys(str(tmp_path/"review.json"))
    wait.until(lambda _: "Decision on hold" in find("hold").text)
    find("files").send_keys("\n".join(str(tmp_path/name) for name in
                                     ("records/plan.json","records/receipt.sha256","assignments.csv")))
    wait.until(lambda _: "matches the supplied records" in find("status").text)
    assert "<img src=x>" in find("hold").text and not browser.find_elements("tag name","img")
    assert "Decision on hold" in find("note").get_attribute("textContent") and not find("costs").is_displayed()
    assert "study owner" in find("note").get_attribute("textContent") and "original verdict stands" not in find("view").text
    assert "Decision on hold" in find("status").text
    assert ("percentage points" in find("metric").text.lower()) == binary


def test_close_to_floor_never_displays_a_false_tie(browser):
    from selenium.webdriver.support.ui import WebDriverWait
    find = lambda name: browser.find_element("id", name)
    browser.get(PAGE.resolve().as_uri())
    find("demo").click()
    WebDriverWait(browser, 5).until(lambda _:find("netVerdict").is_displayed())
    # The saved lower endpoint for this sample is about 2.0589448999.
    low = browser.execute_script("return JSON.parse(document.getElementById('sample').textContent).estimate.ci_low")
    for delta, result in [(1e-11,"falls short"), (-1e-11,"meets the floor")]:
        floor = f"{low-1.95+delta:.15f}"
        find("floor").clear()
        find("floor").send_keys(floor)
        assert result in find("netVerdict").text
        assert str(low-1.95) in find("netVerdict").text
        assert str(low-1.95) in find("note").get_attribute("textContent")


def test_registered_minimum_cannot_be_cleared_by_a_lower_fee(browser, tmp_path):
    from selenium.webdriver.support.ui import WebDriverWait
    from benchmarks.compact_review.cases import generate
    generate(tmp_path)
    case = tmp_path/"gross"
    browser.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                            dict(width=1230, height=880, deviceScaleFactor=1, mobile=False))
    browser.get(PAGE.resolve().as_uri())
    wait = WebDriverWait(browser, 5)
    find = lambda name: browser.find_element("id", name)
    find("report").send_keys(str(case/"workbench.json"))
    wait.until(lambda _: "Unverified" in find("status").text)
    find("files").send_keys("\n".join(str(case/name) for name in
                                     ("workbench/plan.json","workbench/receipt.sha256","ledger.csv")))
    wait.until(lambda _: find("fields").is_displayed())
    for name,value in zip(["oldFee","newFee","floor"],["0.45","0.60","0.95"]):
        find(name).send_keys(value)
    assert "Gross lower limit falls short" in find("netVerdict").text
    assert "below the planned minimum" in find("comparison").text
    rows = find("net").find_elements("css selector","tbody tr")
    assert [row.find_elements("tag name","td")[-1].text for row in rows] == ["Below","Meets","Meets"]
    assert rows[0].find_elements("tag name","td")[-2].text.startswith("-0.00284")
    assert browser.execute_script("return arguments[0].getBoundingClientRect().bottom <= innerHeight",find("net"))
    assert "net floor" in find("note").get_attribute("textContent")
