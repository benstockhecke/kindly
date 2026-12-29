"""
Accessibility check with axe-core (ADR-0071): the main pages of a synthetic
account, desktop and phone, simple and detailed view. Fails on violations
of impact "serious" or "critical" (WCAG 2.2 A/AA rules).

    python audit.py https://caddy  (axe.min.js next to this file)
"""

import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/")
EMAIL, PASSWORD = "ci-a11y@example.com", "Synthetic-CI-2026!"
PAGES = [
    "/",
    "/values/",
    "/values/entries/",
    "/analysis/",
    "/analysis/trends/",
    "/analysis/explore/",
    "/analysis/advice/",
    "/enter/",
    "/topics/",
    "/sharing/",
    "/settings/modules/",
    "/mind/diary/",
    "/plan/",
    "/sources/",
    "/selfcare/blood-pressure/",
    "/selfcare/sleep-diary/",
    "/selfcare/checkups/",
    "/goals/",
    "/settings/",
]
RULES = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
AXE = Path(__file__).with_name("axe.min.js").read_text()


def sign_in(context):
    page = context.new_page()
    page.goto(f"{BASE}/accounts/login/")
    page.fill("input[name=login]", EMAIL)
    page.fill("input[name=password]", PASSWORD)
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")
    return page


def view(page, mode):
    page.goto(f"{BASE}/settings/")
    page.evaluate(f"() => document.querySelector('form.view-switch button[value={mode}]').click()")
    page.wait_for_load_state("networkidle")


# Never followed by the crawler: they change or end something.
SKIP = re.compile(
    r"/(logout|delete|remove|export|download|file|disconnect|end|revoke|withdraw)\b|/accounts/(email|2fa|password)/"
)
CRAWL_LIMIT = 160


def crawl(page) -> list[str]:
    """Every page the account reaches by links, at most two per pattern with numbers (B21)."""
    seen, queue, patterns = [], list(PAGES), {}
    while queue and len(seen) < CRAWL_LIMIT:
        path = queue.pop(0)
        if path in seen or SKIP.search(path):
            continue
        pattern = re.sub(r"/\d+/", "/<n>/", re.sub(r"[0-9a-f-]{36}", "<id>", path))
        if pattern != path:
            patterns[pattern] = patterns.get(pattern, 0) + 1
            if patterns[pattern] > 2:
                continue
        seen.append(path)
        try:
            page.goto(BASE + path)
        except Exception:  # noqa: BLE001 - reported by the audit itself
            continue
        links = page.evaluate("() => [...document.querySelectorAll('a[href^=\"/\"]')].map(a => a.getAttribute('href'))")
        for link in links:
            link = link.split("#")[0]
            if link and link not in seen and link not in queue and not link.startswith(("/static/", "/mailpit")):
                queue.append(link)
    return seen


def main():
    problems, checked = [], 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(ignore_https_errors=True, viewport={"width": 1024, "height": 768}, locale="de-DE")
        pages = crawl(sign_in(context))
        context.close()
        print(f"{len(pages)} pages found by crawling")
        # all pages at 1024; the main pages at 1440 (wide: the profile name, B07), on a phone light and dark,
        # and in the simple view
        matrix = (
            (1024, 768, "full", "light", pages),
            (1440, 900, "full", "light", PAGES),
            (390, 844, "full", "light", PAGES),
            (390, 844, "full", "dark", PAGES),
            (1024, 768, "simple", "light", PAGES),
        )
        for width, height, mode, scheme, paths in matrix:
            # bypass_csp: axe is injected by the test, the page's own policy stays as it is in production
            context = browser.new_context(
                ignore_https_errors=True,
                viewport={"width": width, "height": height},
                locale="de-DE",
                bypass_csp=True,
                color_scheme=scheme,
            )
            page = sign_in(context)
            view(page, mode)
            for path in paths:
                response = page.goto(BASE + path)
                page.wait_for_load_state("networkidle")
                page.wait_for_timeout(400)
                if response.status >= 400:
                    problems.append(f"{mode} {width} {path}: HTTP {response.status}")
                    continue
                if "/accounts/reauthenticate/" in page.url or path.startswith("/accounts/login/"):
                    continue  # asks for the password again (on purpose) or is for signed-out people
                if not page.url.split("?")[0].endswith(path.split("?")[0]):  # a missing building block sends elsewhere
                    problems.append(f"{mode} {width} {path}: redirected to {page.url}")
                    continue
                page.add_script_tag(content=AXE)
                found = page.evaluate(
                    "async (rules) => (await axe.run(document, {runOnly: rules})).violations"
                    ".map(v => ({id: v.id, impact: v.impact, help: v.help,"
                    " nodes: v.nodes.slice(0, 3).map(n => n.target.join(' '))}))",
                    RULES,
                )
                checked += 1
                for v in found:
                    line = f"{mode} {width} {path}: [{v['impact']}] {v['id']} – {v['help']} ({'; '.join(v['nodes'])})"
                    print(line)
                    if v["impact"] in ("serious", "critical"):
                        problems.append(line)
            view(page, "full")
            context.close()
        # Reflow at 320 px (B05; WCAG 1.4.10): no page may need sideways scrolling
        context = browser.new_context(ignore_https_errors=True, viewport={"width": 320, "height": 640}, locale="de-DE")
        page = sign_in(context)
        for path in PAGES:
            page.goto(BASE + path)
            page.wait_for_load_state("networkidle")
            wide = page.evaluate("() => document.documentElement.scrollWidth")
            if wide > 322:
                problems.append(f"320 {path}: {wide} px wide, sideways scrolling (reflow)")
        context.close()
        browser.close()
    print(f"{checked} pages checked, {len(problems)} serious or critical problems")
    for line in problems:
        print("  -", line)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
