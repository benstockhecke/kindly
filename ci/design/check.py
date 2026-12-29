"""
Design checks in the browser (design review 2026-12-08, ADR-0110), with the synthetic account of the
accessibility check (ci/a11y/setup.py). Each check is an acceptance criterion of the review:

* first screen on a phone (390 x 844): the first value, chart or slider starts within it (DP1);
* 150 % text on the phone: no page needs sideways scrolling (DR-18);
* the assistant button at rest covers no control, desktop and phone (DR-07);
* the start page does not jump while loading: CLS below 0.1 (DR-02);
* no half-empty cards on the start page (DR-02);
* print: no badge, menu or assistant, and the name on every printed page (DR-25);
* one grid: at most two left edges of the content, at most eight kinds of buttons (DR-05, DR-20);
* every chart axis with at least three labels (DR-15);
* tablet (834 px): the charts of the start page keep their height when the window's height changes (an
  address bar) and after arranging (they grew with every redraw).
* the administration (ADR-0152): on every page exactly one menu entry marked as current, the menu word as the heading
  of the pages of the first level, one left edge, 1024 px for lists and details and 640 px for forms, the main action
  of a list in .page-actions, exactly one visibly marked tab per filter bar, the catalogue at most 4,000 px high; on
  the phone a head of at most 64 px also after scrolling and the heading within 120 px; the ochre of "soon" with
  4.5:1 in both schemes.
* the professional view (ADR-0157): the overview of all people never scrolls sideways at 1440 and 1024 px, on the
  phone it is cards and no table; the phone shows the three menu entries; the first focus card of a person starts
  above 600 px on the phone.
* the app (ADR-0162): a page of the app renders, pages without loading a document, stores nothing in the browser.

    python check.py https://caddy   (pypdf for the print check)
"""

import base64
import hashlib
import hmac
import io
import struct
import sys
import time

from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/")
EMAIL, PASSWORD, NAME = "ci-a11y@example.com", "Synthetic-CI-2026!", "Sam Synthetic"
PHONE, DESKTOP = {"width": 390, "height": 844}, {"width": 1440, "height": 900}
FIRST_SCREEN = {
    "/values/": ".key-values .tile, .tiles .tile, .tile",
    "/analysis/explore/": ".explore-main svg",
    "/mind/diary/": "input[type=range]",
}
PAGES = [
    "/",
    "/values/",
    "/values/entries/",
    "/values/lab/",
    "/analysis/",
    "/analysis/explore/",
    "/enter/",
    "/topics/",
    "/mind/diary/",
    "/plan/",
    "/reminders/",
    "/documents/",
    "/sources/",
    "/goals/",
    "/settings/",
    "/sharing/",
    "/folder/report/",
    "/folder/emergency/",
    "/questionnaires/",
]
PRINTED = ["/folder/report/?days=90", "/folder/emergency/", "/questionnaires/phq9/result/"]

COVERED = r"""() => {
  const fab = document.querySelector('#kindly-assistant .assistant-button');
  if (!fab || !fab.offsetParent) return [];
  const f = fab.getBoundingClientRect(), found = [];
  const maxScroll = Math.max(0, document.documentElement.scrollHeight - innerHeight);
  for (const el of document.querySelectorAll('main a[href], main button, main input, main select, main textarea')) {
    const b = el.getBoundingClientRect();
    if (!b.width || !b.height || getComputedStyle(el).visibility === 'hidden') continue;
    const top = b.top + scrollY, x = b.right > f.left && b.left < f.right;
    const y = v => v + b.height > f.top && v < f.bottom;
    if (x && (y(top) || y(top - maxScroll))) found.push((el.textContent || el.name || el.type || '').trim().slice(0, 30));
  }
  return found;
}"""
LAYOUT = r"""() => {
  const vis = e => { const b = e.getBoundingClientRect(); const s = getComputedStyle(e); return b.width > 0 && b.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const h1 = [...document.querySelectorAll('main h1')].find(vis);
  // buttons, not chips, tabs, icon buttons or the parts of a segmented choice; a text link takes the size of its text
  const kinds = [...document.querySelectorAll('main button, main a.button, main a.button-secondary, main input[type=submit]')].filter(vis)
    .filter(b => !b.matches('.chip, .period-chip, .tab, .icon-button, .catalog-item, .contact-result, .assistant *, [role=tab]'))
    .map(b => { const s = getComputedStyle(b); const text = s.backgroundColor === 'rgba(0, 0, 0, 0)';
      return [s.backgroundColor, s.color, s.borderTopLeftRadius, text ? '' : s.fontSize, s.fontWeight].join('|'); });
  return {left: h1 ? Math.round(h1.getBoundingClientRect().left) : null, kinds};
}"""
AXES = r"""() => [...document.querySelectorAll('svg.chart, svg.chart-svg')].filter(s => s.getBoundingClientRect().width > 0)
  .map(s => ({labels: s.querySelectorAll('.y-label, .axis-y text, [data-axis=y] text').length, id: s.id || s.className.baseVal}))"""


DOCTOR = "ci-doc@example.com"
ADMIN, ADMIN_SMALL, ADMIN_SECRET = "ci-admin@example.com", "ci-reports@example.com", "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
ADMIN_EXTRA = [
    "/administration/invitations/new/",
    "/administration/groups/new/",
    "/administration/system/deadlines/new/",
    "/administration/security-log/",
    "/administration/logs/audit/",
    "/administration/logs/operations/",
    "/administration/schedule/",
]
ADMIN_PAGE = r"""() => {
  const vis = e => { const b = e.getBoundingClientRect(); const s = getComputedStyle(e); return b.width > 0 && b.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const current = [...document.querySelectorAll('#admin-nav a[aria-current="page"]')].filter(vis).map(a => a.childNodes[0].textContent.trim());
  const h1 = document.querySelector('main h1'), main = document.querySelector('main');
  const tabs = [...document.querySelectorAll('nav.admin-tabs')].map(bar => {
    const links = [...bar.querySelectorAll('a')], cur = links.filter(a => a.getAttribute('aria-current') === 'page');
    const look = a => { const s = getComputedStyle(a); return s.backgroundColor + '|' + s.fontWeight; };
    const others = links.filter(a => !cur.includes(a)).map(look);
    return {current: cur.length, distinct: cur.length === 1 && !others.includes(look(cur[0]))};
  });
  return {current, h1: h1 ? h1.textContent.trim() : null, left: h1 ? Math.round(h1.getBoundingClientRect().left) : null,
          width: Math.round(main.getBoundingClientRect().width), form: !!document.querySelector('main.admin-page--form'),
          wide: main.classList.contains('content--wide'), list: main.classList.contains('admin-page--list'),
          actions: !!document.querySelector('main .page-actions'), tabs, height: document.documentElement.scrollHeight,
          overflow: document.documentElement.scrollWidth > innerWidth + 1};
}"""
CONTRAST = r"""() => {
  const lum = c => { const [r, g, b] = c.match(/[\d.]+/g).slice(0, 3).map(Number).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
                     return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const probe = document.createElement('span'); probe.className = 'badge badge--soon'; probe.textContent = 'x';
  document.querySelector('main').appendChild(probe);
  const fg = getComputedStyle(probe).color; let el = probe, bg = 'rgba(0, 0, 0, 0)';
  while (el && (bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent')) { bg = getComputedStyle(el).backgroundColor; el = el.parentElement; }
  probe.remove(); const [a, b] = [lum(fg), lum(bg)].sort((x, y) => y - x); return (a + 0.05) / (b + 0.05);
}"""


USED_PERIODS = set()


def totp(secret):
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", int(time.time()) // 30), hashlib.sha1).digest()
    offset = digest[-1] & 15
    return "%06d" % ((struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % 1000000)


def sign_in_admin(context, email):
    page = context.new_page()
    page.goto(f"{BASE}/accounts/login/")
    page.fill("input[name=login]", email)
    page.fill("input[name=password]", PASSWORD)
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")
    if page.query_selector("input[name=code]"):
        # a code counts once (allauth): the next sign-in waits for the next period
        while int(time.time()) // 30 in USED_PERIODS or int(time.time()) % 30 >= 27:
            time.sleep(1)
        USED_PERIODS.add(int(time.time()) // 30)
        page.fill("input[name=code]", totp(ADMIN_SECRET))
        page.click("form button[type=submit]")
        page.wait_for_load_state("networkidle")
    return page


def go_admin(page, path):
    go(page, path)
    if "reauthenticate" in page.url:
        page.fill("input[name=password]", PASSWORD)
        page.click("form button[type=submit]")
        page.wait_for_load_state("networkidle")


def check_administration(browser, problems):
    """ADR-0152: navigation and page patterns of the administration."""
    desk = browser.new_context(ignore_https_errors=True, viewport=DESKTOP, locale="de-DE")
    page = sign_in_admin(desk, ADMIN)
    go(page, "/administration/")
    first = page.evaluate(
        "() => [...document.querySelectorAll('#admin-nav a')].map(a => a.getAttribute('href'))"
        ".filter(h => h.startsWith('/administration/'))"
    )
    lefts, widths = {}, {}
    for path in first + ADMIN_EXTRA:
        go_admin(page, path)
        found = page.evaluate(ADMIN_PAGE)
        if len(found["current"]) != 1:
            problems.append(f"administration {path}: {len(found['current'])} menu entries marked as current")
        elif path in first and found["h1"] != found["current"][0]:
            problems.append(f"administration {path}: heading {found['h1']!r}, menu {found['current'][0]!r}")
        lefts.setdefault(found["left"], []).append(path)
        want = 640 if found["form"] else 1024 if found["wide"] else None
        if want is None or abs(found["width"] - want) > 1:
            problems.append(
                f"administration {path}: {found['width']} px wide (form={found['form']}, wide={found['wide']})"
            )
        if found["list"] and not found["actions"]:
            problems.append(f"administration {path}: a list without .page-actions")
        for bar in found["tabs"]:
            if not bar["distinct"]:
                problems.append(f"administration {path}: a filter bar with {bar['current']} visibly marked tabs")
        if path == "/administration/catalogue/" and found["height"] > 4000:
            problems.append(f"administration catalogue: {found['height']} px high (at most 4,000)")
        widths[path] = found["width"]
    print(f"administration: {len(first) + len(ADMIN_EXTRA)} pages, left edges {sorted(lefts)}")
    if len(lefts) > 1:
        problems.append(f"administration: {len(lefts)} left edges: {lefts}")
    desk.close()
    ctx = browser.new_context(ignore_https_errors=True, viewport=DESKTOP, locale="de-DE")
    page = sign_in_admin(ctx, ADMIN)
    for scheme in ("light", "dark"):
        page.emulate_media(color_scheme=scheme)
        go(page, "/administration/")
        ratio = page.evaluate(CONTRAST)
        print(f"administration {scheme}: ochre badge {ratio:.2f}:1")
        if ratio < 4.5:
            problems.append(f'administration {scheme}: the ochre of "soon" has {ratio:.2f}:1 (at least 4.5)')
    ctx.close()
    for email in (ADMIN, ADMIN_SMALL):
        phone = browser.new_context(
            ignore_https_errors=True, viewport=PHONE, locale="de-DE", is_mobile=True, has_touch=True
        )
        page = sign_in_admin(phone, email)
        go(page, "/administration/")
        pages = page.evaluate(
            "() => [...document.querySelectorAll('#admin-nav a')].map(a => a.getAttribute('href'))"
            ".filter(h => h.startsWith('/administration/'))"
        )
        if not pages:
            problems.append(f"administration phone {email}: not signed in ({page.url})")
        for path in pages:
            go(page, path)
            found = page.evaluate(
                "() => ({head: document.querySelector('.site-header').getBoundingClientRect().height,"
                " h1: document.querySelector('main h1').getBoundingClientRect().top + scrollY,"
                " wide: document.documentElement.scrollWidth})"
            )
            page.evaluate("() => window.scrollTo(0, 1500)")
            page.wait_for_timeout(150)
            after = page.evaluate("() => document.querySelector('.site-header').getBoundingClientRect().height")
            if max(found["head"], after) > 64:
                problems.append(f"administration phone {email} {path}: head {found['head']:.0f}/{after:.0f} px")
            if found["h1"] >= 120:
                problems.append(f"administration phone {email} {path}: heading at {found['h1']:.0f} px")
            if found["wide"] > PHONE["width"] + 2:
                problems.append(f"administration phone {email} {path}: {found['wide']} px wide")
        print(f"administration phone {email}: {len(pages)} pages")
        phone.close()


def check_professional(browser, problems):
    """ADR-0157 (E6, AP2, AP5): the overview at desktop, tablet and phone; the menu and the first card on the phone."""
    for width in (1440, 1024):
        ctx = browser.new_context(ignore_https_errors=True, viewport={"width": width, "height": 900}, locale="de-DE")
        page = sign_in_admin(ctx, DOCTOR)
        go(page, "/")
        found = page.evaluate(
            "() => [...document.querySelectorAll('.widget--overview .w-overview-wrap')]"
            ".map(w => ({wide: w.scrollWidth, box: w.clientWidth}))"
        )
        print(f"professional {width}: overview {found}")
        if not found:
            problems.append(f"professional {width}: no overview on the start page ({page.url})")
        for box in found:
            if box["wide"] > box["box"] + 1:
                problems.append(
                    f"professional {width}: the overview scrolls sideways ({box['wide']} > {box['box']} px)"
                )
        ctx.close()
    phone = browser.new_context(
        ignore_https_errors=True, viewport=PHONE, locale="de-DE", is_mobile=True, has_touch=True
    )
    page = sign_in_admin(phone, DOCTOR)
    go(page, "/")
    found = page.evaluate(
        "() => ({table: [...document.querySelectorAll('.widget--overview table')].some(t => t.getBoundingClientRect().height > 0),"
        " cards: [...document.querySelectorAll('.widget--overview .w-cards li')].filter(c => c.getBoundingClientRect().height > 0).length,"
        " menu: [...document.querySelectorAll('.tabbar--pro a')].filter(a => a.getBoundingClientRect().height > 0).length,"
        " person: (document.querySelector('.widget--overview .w-cards a') || {}).href || ''})"
    )
    print(f"professional phone: {found}")
    if found["table"] or not found["cards"]:
        problems.append(
            f"professional phone: the overview shows a table ({found['table']}) or no cards ({found['cards']})"
        )
    if found["menu"] != 3:
        problems.append(f"professional phone: {found['menu']} menu entries visible, not 3")
    if found["person"]:
        page.goto(found["person"])
        page.wait_for_load_state("networkidle")
        top = page.evaluate(
            "() => { const c = document.querySelector('.focus-card'); return c ? c.getBoundingClientRect().top + scrollY : null; }"
        )
        print(f"professional phone: first focus card at {top}")
        if top is None or top >= 600:
            problems.append(f"professional phone: the first focus card starts at {top} px, not above 600")
    phone.close()


def check_app(browser, problems):
    """ADR-0162: a page of the app renders in the shell, changes to the next page without loading a document, keeps
    nothing of the person in the browser's storage and sends no error to the console."""
    ctx = browser.new_context(ignore_https_errors=True, viewport=DESKTOP, locale="de-DE")
    page = sign_in(ctx)
    errors, documents = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: documents.append(r.url) if r.resource_type == "document" else None)
    go(page, "/values/nights/2026-12-10/")
    if not page.query_selector("#app h1"):
        problems.append(f"app: the night's page did not render ({page.url})")
    else:
        documents.clear()
        page.click("#app a[rel=prev]")
        page.wait_for_function("document.title.includes('9. Dezember')", timeout=5000)
        if documents:
            problems.append(f"app: paging loaded a document: {documents[:2]}")
        stored = page.evaluate("() => localStorage.length + sessionStorage.length")
        if stored:
            problems.append(f"app: {stored} entries in the browser's storage")
    if errors:
        problems.append(f"app: script errors: {errors[:2]}")
    print(f"app: night page, {len(errors)} script errors")
    ctx.close()


def sign_in(context):
    page = context.new_page()
    page.goto(f"{BASE}/accounts/login/")
    page.fill("input[name=login]", EMAIL)
    page.fill("input[name=password]", PASSWORD)
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")
    return page


def go(page, path):
    page.goto(BASE + path)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)


def main():
    problems = []
    with sync_playwright() as p:
        browser = p.chromium.launch()

        def context(viewport, **kw):
            return browser.new_context(ignore_https_errors=True, viewport=viewport, locale="de-DE", **kw)

        # DP1: the first screen on a phone, 150 % text, the assistant on the phone
        phone = context(PHONE, is_mobile=True, has_touch=True, bypass_csp=True)
        page = sign_in(phone)
        for path, selector in FIRST_SCREEN.items():
            go(page, path)
            top = page.evaluate(
                "(s) => { const e = [...document.querySelectorAll(s)].find(x => x.getBoundingClientRect().height > 0);"
                " return e ? e.getBoundingClientRect().top + scrollY : null; }",
                selector,
            )
            print(f"first screen {path}: {top}")
            if top is None or top >= PHONE["height"]:
                problems.append(f"phone {path}: the first {selector} starts at {top} px, not within {PHONE['height']}")
        for path in PAGES:
            go(page, path)
            covered = page.evaluate(COVERED)
            if covered:
                problems.append(f"phone {path}: the assistant button covers {covered[:3]}")
            page.evaluate("() => { document.documentElement.style.fontSize = '150%'; }")
            page.wait_for_timeout(150)
            wide = page.evaluate("() => document.documentElement.scrollWidth")
            if wide > PHONE["width"] + 2:
                problems.append(f"phone 150 % text {path}: {wide} px wide")
        phone.close()

        # Tablet: the charts keep their height (rows grow with their content below 64rem)
        tablet = context({"width": 834, "height": 1100})
        page = sign_in(tablet)
        go(page, "/")
        heights = "() => [...document.querySelectorAll('.widget [data-chart] svg')].map(s => Math.round(s.getBoundingClientRect().height))"
        first = page.evaluate(heights)
        for h in (1000, 1100, 1000, 1100):
            page.set_viewport_size({"width": 834, "height": h})
            page.wait_for_timeout(250)
        go(page, "/?edit=1")
        page.click("[data-customize]")
        page.wait_for_timeout(400)
        last = page.evaluate(heights)
        print(f"tablet chart heights: {first} -> {last}")
        if first != last:
            problems.append(f"tablet: start page charts changed height {first} -> {last}")
        tablet.close()

        # DR-02: the start page does not jump on the first load (fresh context: nothing cached)
        for run in range(2):
            desk = context(DESKTOP)
            page = sign_in(desk)
            page.evaluate("() => sessionStorage.clear()")
            page.goto(BASE + "/", wait_until="domcontentloaded")
            page.evaluate(
                "() => { window.__cls = 0; new PerformanceObserver(l => { for (const e of l.getEntries())"
                " if (!e.hadRecentInput) window.__cls += e.value; }).observe({type: 'layout-shift', buffered: true}); }"
            )
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(1500)
            cls = page.evaluate("() => window.__cls")
            print(f"CLS / run {run + 1}: {cls:.3f}")
            if cls >= 0.1:
                problems.append(f"start page: CLS {cls:.3f} (at least 0.1)")
            if run == 0:
                empty = page.evaluate("""() => [...document.querySelectorAll('.widget')].map(w => {
                    const body = w.querySelector('.widget-body'); if (!body) return null;
                    const inner = [...body.children].reduce((m, c) => Math.max(m, c.getBoundingClientRect().bottom), body.getBoundingClientRect().top);
                    const used = inner - w.getBoundingClientRect().top, total = w.getBoundingClientRect().height;
                    return {name: w.getAttribute('aria-label'), empty: total ? 1 - used / total : 0}; }).filter(Boolean)""")
                for card in empty:
                    if card["empty"] > 0.4:
                        problems.append(f"start page: card {card['name']} is {card['empty']:.0%} empty")
            desk.close()

        # DR-05, DR-20, DR-07 and DR-15 on the desktop
        desk = context(DESKTOP)
        page = sign_in(desk)
        lefts, kinds = {}, {}
        for path in PAGES:
            go(page, path)
            found = page.evaluate(LAYOUT)
            if found["left"] is not None:
                lefts.setdefault(found["left"], []).append(path)
            for k in found["kinds"]:
                kinds.setdefault(k, path)
            covered = page.evaluate(COVERED)
            if covered:
                problems.append(f"desktop {path}: the assistant button covers {covered[:3]}")
            for chart in page.evaluate(AXES):
                if 0 < chart["labels"] < 3:
                    problems.append(f"desktop {path}: chart {chart['id']} has {chart['labels']} labels on its axis")
        print(f"left edges: {sorted(lefts)}; button kinds: {len(kinds)}")
        for k, path in kinds.items():
            print(f"  {k}  ({path})")
        if len(lefts) > 2:
            problems.append(f"{len(lefts)} left edges of the content: {lefts}")
        if len(kinds) > 8:
            problems.append(f"{len(kinds)} kinds of buttons (at most 8)")

        # DR-25: what is printed
        from pypdf import PdfReader

        for path in PRINTED:
            go(page, path)
            page.emulate_media(media="print")
            shown = page.evaluate(
                "() => ['.beta-badge', '.site-header', '.tabbar', '#kindly-assistant', '.back-link']"
                ".filter(s => [...document.querySelectorAll(s)].some(e => e.getBoundingClientRect().height > 0))"
            )
            if shown:
                problems.append(f"print {path}: {shown} visible")
            pdf = PdfReader(io.BytesIO(page.pdf(format="A4", print_background=True)))
            for number, sheet in enumerate(pdf.pages, start=1):
                if NAME not in (sheet.extract_text() or ""):
                    problems.append(f"print {path}: page {number} of {len(pdf.pages)} without the name")
            print(f"print {path}: {len(pdf.pages)} page(s)")
            page.emulate_media(media="screen")
        desk.close()
        check_administration(browser, problems)
        check_professional(browser, problems)
        check_app(browser, problems)
        browser.close()
    print(f"{len(problems)} problems")
    for line in problems:
        print("  -", line)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
