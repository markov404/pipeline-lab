"""Configure the free JCR edition through its supported repository UI."""
import json
from pathlib import Path
import re
import shutil
import secrets

from playwright.sync_api import sync_playwright


def configure_browser(user, initial_password):
    evidence = Path(__file__).resolve().parents[1] / "report" / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)

    def visible(locator, last=False):
        indices = list(range(locator.count()))
        for index in reversed(indices) if last else indices:
            element = locator.nth(index)
            if element.is_visible():
                return element
        return None

    def click(page, pattern, last=False):
        target = visible(page.get_by_role("button", name=re.compile(pattern, re.I)), last=last)
        if target is None:
            target = visible(page.get_by_text(re.compile(pattern, re.I)), last=last)
        if target is None:
            raise RuntimeError(f"UI control not found: {pattern}")
        target.click()
        page.wait_for_timeout(900)

    def wait_visible(page, locator):
        for _ in range(75):
            target = visible(locator, last=True)
            if target is not None:
                return target
            page.wait_for_timeout(200)
        raise RuntimeError("Expected UI element did not become visible")

    def fill(page, label, value, names):
        selectors = [page.get_by_label(re.compile(label, re.I))]
        selectors += [page.locator(f'input[name="{name}"], input[id="{name}"]') for name in names]
        selectors += [page.locator(f'input[placeholder*="{label}" i]')]
        for selector in selectors:
            target = visible(selector)
            if target is not None:
                target.fill(value)
                return
        for element in page.locator("label").filter(has_text=re.compile(label, re.I)).all():
            for parent in ("..", "../.."):
                target = visible(element.locator(parent).locator("input"))
                if target is not None:
                    target.fill(value)
                    return
        raise RuntimeError(f"UI input not found: {label}")

    with sync_playwright() as playwright:
        executable = shutil.which("google-chrome") or shutil.which("chromium")
        browser = playwright.chromium.launch(executable_path=executable, headless=True,
                                               args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1440, "height": 1100})
        try:
            page.goto("http://127.0.0.1:8082/ui/login", wait_until="domcontentloaded")
            page.locator('input[type="password"]').wait_for(timeout=90000)
            fill(page, "User", user, ["user", "username"])
            fill(page, "Password", initial_password, ["password"])
            click(page, r"^Log\s*In$|^Sign\s*In$")
            page.wait_for_timeout(4000)
            page.screenshot(path=str(evidence / "jcr-after-login.png"), full_page=True)
            print("JCR login route:", page.url, flush=True)
            # Complete the supported first-run wizard before configuring repositories.
            for step in range(12):
                if "onboarding" not in page.url and not visible(page.get_by_text(
                        re.compile("WELCOME TO JFROG", re.I))):
                    break
                page.screenshot(path=str(evidence / f"jcr-onboarding-{step}.png"), full_page=True)
                start = visible(page.get_by_role("button", name=re.compile("^Get Started$", re.I)))
                skip = visible(page.get_by_text(re.compile("^Skip$", re.I)))
                finish = visible(page.get_by_role("button", name=re.compile("^Finish$|^Done$", re.I)))
                fields = [e for e in page.locator('input[type="password"]').all() if e.is_visible()]
                if start is not None:
                    start.click()
                elif fields:
                    password = "Mentor1!" + secrets.token_urlsafe(16)
                    for index, field in enumerate(fields):
                        field.fill("password" if len(fields) == 3 and index == 0 else password)
                    local = evidence.parents[1] / ".local" / "registry-credentials.json"
                    local.write_text(json.dumps({"user": "admin", "password": password}), encoding="utf-8")
                    click(page, r"^Next$|^Continue$|^Save$")
                elif skip is not None and skip.is_enabled():
                    skip.click()
                elif finish is not None and finish.is_enabled():
                    finish.click()
                else:
                    click(page, r"^Next$|^Continue$|^Save$")
                page.wait_for_timeout(1500)

            specs = [("remote", "docker-ghcr"), ("local", "docker-staging-local"),
                     ("local", "docker-release-local"), ("virtual", "docker")]
            for kind, name in specs:
                page.goto(f"http://127.0.0.1:8082/ui/admin/repositories/{kind}",
                          wait_until="domcontentloaded")
                page.wait_for_timeout(3000)
                click(page, r"Add Repositor|Create (a )?Repositor")
                click(page, rf"^{kind}\s*(Repository)?$", last=True)
                docker = page.get_by_text("Docker", exact=True)
                wait_visible(page, docker).click()
                page.wait_for_timeout(1500)
                fill(page, "Repository Key", name, ["repoKey", "key"])
                if kind == "remote":
                    fill(page, "URL", "https://ghcr.io", ["url"])
                if kind == "virtual":
                    entry = page.get_by_text("docker-ghcr", exact=True)
                    wait_visible(page, entry).click()
                    selected = wait_visible(page, page.get_by_text(re.compile(r"^0\s+Selected Repositories")))
                    boundary = selected.bounding_box()
                    buttons = []
                    for button in page.get_by_role("button").all():
                        box = button.bounding_box() if button.is_visible() else None
                        if box and boundary["x"] - 110 < box["x"] + box["width"] / 2 < boundary["x"]:
                            if boundary["y"] + 35 < box["y"] < boundary["y"] + 350:
                                buttons.append((box["y"], button))
                    buttons.sort(key=lambda item: item[0])
                    if len(buttons) != 4:
                        raise RuntimeError(f"Expected four repository transfer controls, found {len(buttons)}")
                    buttons[1][1].click()  # Single right arrow: add the selected remote repository.
                    wait_visible(page, page.get_by_text(re.compile(r"^1\s+Selected Repositories")))
                page.screenshot(path=str(evidence / f"jcr-config-{name}.png"), full_page=True)
                click(page, rf"^Create\s+{kind}\s+Repository$|^Create$")
                page.wait_for_timeout(2000)
                print("Created through JCR UI:", name, page.url, flush=True)
            page.goto("http://127.0.0.1:8082/ui/admin/repositories/local",
                      wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
            page.screenshot(path=str(evidence / "jcr-repositories.png"), full_page=True)
        except Exception:
            page.screenshot(path=str(evidence / "jcr-ui-diagnostic.png"), full_page=True)
            (evidence / "jcr-ui-diagnostic.txt").write_text(page.locator("body").inner_text(),
                                                         encoding="utf-8")
            html = page.evaluate("""() => {
                const copy = document.documentElement.cloneNode(true);
                copy.querySelectorAll('input[type=password]').forEach(
                    el => el.setAttribute('value', '[redacted]'));
                return copy.outerHTML;
            }""")
            (evidence / "jcr-ui-diagnostic.html").write_text(html, encoding="utf-8")
            inputs = page.locator("input").evaluate_all(
                "els => els.map(e => ({name:e.name,id:e.id,type:e.type,placeholder:e.placeholder}))"
            )
            print("UI input descriptors:", inputs, flush=True)
            raise
        finally:
            browser.close()
