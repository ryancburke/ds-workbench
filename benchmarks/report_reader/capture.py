"""Record settled visible text from the installed reader and the team's Python command."""
from .cases import CASES, FEES
from .team import read

ACTIONS = ("open", "check", "details", "fees")


def capture(browser, page, root, output):
    from selenium.webdriver.support.ui import WebDriverWait

    wait = WebDriverWait(browser, 8)
    def find(name):
        return browser.find_element("id", name)

    def save(action):
        text = browser.execute_script("return document.querySelector('#view').innerText")
        (out/"workbench"/f"{action}.txt").write_text(text.strip()+"\n", encoding="utf-8")
        py = read(path, action != "open", action == "details", FEES if action == "fees" else None)
        (out/"python"/f"{action}.txt").write_text(py+"\n", encoding="utf-8")

    for case in CASES:
        path, out = root/case, output/case
        for name in ("workbench","python"):
            (out/name).mkdir(parents=True)
        browser.get(page.resolve().as_uri())
        find("report").send_keys(str(path/"workbench.json"))
        wait.until(lambda _: "Unverified" in find("status").text)
        save("open")
        records = [path/"ledger.csv", *sorted((path/"workbench").iterdir())]
        find("files").send_keys("\n".join(map(str, records)))
        wait.until(lambda _: find("checks").text.count("Matched") == (2 if case in ("swapped","missing") else 3))
        if case == "swapped":
            wait.until(lambda _: "Records disagree" in find("status").text)
        save("check")
        find("precision").click()
        toggle = find("calculation").find_element("tag name","summary")
        toggle.click()
        assert "Implied multiplier" in find("math").text
        save("details")
        toggle.click()
        find("precision").click()
        if case == "complete":
            for key, fee in zip(("oldFee","newFee","floor"), FEES):
                find(key).send_keys(str(fee))
            assert "Revised" in find("net").text
        else:
            assert not find("fields").is_displayed()
        save("fees")
