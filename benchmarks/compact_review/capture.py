"""Capture actual first screens at the same size, with a matching text alternative."""
from html import escape
from tempfile import TemporaryDirectory
from pathlib import Path

from .cases import CASES, FLOOR
from .team import read


def capture(browser, page, root, output):
    from selenium.webdriver.support.ui import WebDriverWait
    wait = WebDriverWait(browser, 8)

    def find(key):
        return browser.find_element("id",key)

    def visible():
        return browser.execute_script("return document.querySelector('#view').innerText").strip()+"\n"

    def fits():
        return browser.execute_script("return document.documentElement.scrollWidth <= innerWidth")

    browser.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                            dict(width=1230,height=880,deviceScaleFactor=1,mobile=False))
    for name,(_,old,new) in CASES.items():
        path = (root/name).resolve()
        target = output/name
        target.mkdir(parents=True)
        browser.get(page.resolve().as_uri())
        find("report").send_keys(str(path/"workbench.json"))
        wait.until(lambda _: "Unverified" in find("status").text)
        records = [path/"ledger.csv",*sorted((path/"workbench").iterdir())]
        find("files").send_keys("\n".join(map(str,records)))
        if name == "conflict":
            wait.until(lambda _: "Records disagree" in find("status").text)
            assert not find("fields").is_displayed()
        else:
            wait.until(lambda _: find("fields").is_displayed())
            for key, amount in zip(("oldFee","newFee","floor"),(old,new,FLOOR)):
                find(key).send_keys(f"{amount:.2f}")
            assert find("netVerdict").is_displayed()
        browser.execute_script("document.activeElement.blur();window.scrollTo(0,0)")
        assert fits() and browser.execute_script(
            "return document.getElementById(arguments[0]).getBoundingClientRect().bottom <= innerHeight",
            "checks" if name == "conflict" else "net")
        assert browser.save_screenshot(str(target/"workbench.png"))
        (target/"workbench.txt").write_text(visible(),encoding="utf-8")
        find("precision").click()
        find("calculation").find_element("tag name","summary").click()
        find("source").find_element("tag name","summary").click()
        find("memo").find_element("tag name","summary").click()
        (target/"workbench-details.txt").write_text(visible(),encoding="utf-8")
        plain = read(path,old,new,FLOOR)
        (target/"python.txt").write_text(plain+"\n",encoding="utf-8")
        (target/"python-details.txt").write_text(read(path,old,new,FLOOR,True)+"\n",encoding="utf-8")
        with TemporaryDirectory() as tmp:
            # Show only the unedited stdout of the team reader in a local monospace window.
            doc = Path(tmp)/"terminal.html"
            doc.write_text('<!doctype html><meta charset="utf-8"><style>'
                           'body{background:#f4f6f9;margin:0;color:#12273d}pre{padding:32px 38px;'
                           'background:white;border:1px solid #cfd8e1;max-width:1020px;margin:50px auto;'
                           'font:17px/1.58 Menlo,monospace;border-radius:12px}'
                           'pre::first-line{font-weight:bold;color:#18549a}</style>'
                           f'<pre>{escape(plain)}</pre>',encoding="utf-8")
            browser.get(doc.as_uri())
            assert browser.find_element("tag name","pre").get_attribute("textContent") == plain
            assert fits() and browser.execute_script("return document.documentElement.scrollHeight <= innerHeight")
            assert browser.save_screenshot(str(target/"python.png"))
