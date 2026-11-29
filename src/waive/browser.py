from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping
from urllib.parse import urlparse

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright


class UnsafeDestination(RuntimeError):
    pass


def check_allowlisted(url: str, allowed_origin: str) -> None:
    parsed = urlparse(url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    if origin != allowed_origin:
        raise UnsafeDestination(f"blocked non-allowlisted destination: {origin}")


class BrowserAdapter:
    def __init__(
        self,
        base_url: str,
        is_killed: Callable[[], bool],
        screenshot_dir: str | Path,
        step_delay_ms: int = 0,
        headless: bool = True,
        video_dir: str | Path | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.is_killed = is_killed
        self.screenshot_dir = Path(screenshot_dir)
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)
        self.step_delay_ms = step_delay_ms
        parsed = urlparse(self.base_url)
        self.allowed_origin = f"{parsed.scheme}://{parsed.netloc}"
        self.video_path: Path | None = None
        self._playwright = sync_playwright().start()
        context_options: dict[str, Any] = {"viewport": {"width": 1440, "height": 960}}
        if video_dir is not None:
            folder = Path(video_dir)
            folder.mkdir(parents=True, exist_ok=True)
            context_options["record_video_dir"] = str(folder)
            context_options["record_video_size"] = {"width": 1440, "height": 960}
        try:
            self._browser = self._playwright.chromium.launch(headless=headless, channel="chrome")
        except Exception:
            self._browser = self._playwright.chromium.launch(headless=headless)
        self._context = self._browser.new_context(**context_options)
        self.page = self._context.new_page()

    def check_allowlisted(self, url: str) -> None:
        check_allowlisted(url, self.allowed_origin)

    def check_kill(self) -> None:
        if self.is_killed():
            raise RuntimeError("KILL_SWITCH_ACTIVE")

    def navigate(self, path: str) -> None:
        self.check_kill()
        url = f"{self.base_url}{path}"
        self.check_allowlisted(url)
        self.page.goto(url, wait_until="domcontentloaded", timeout=15000)
        if self.step_delay_ms:
            self.page.wait_for_timeout(self.step_delay_ms)

    def submit_appeal(
        self,
        packet: Mapping[str, Any],
        simulate_timeout_ms: int = 0,
        screenshot_prefix: str = "submit",
    ) -> dict[str, Any]:
        self.check_kill()
        case_id = str(packet["case_id"])
        self.navigate(f"/portal/case/{case_id}")
        self.page.screenshot(path=str(self.screenshot_dir / f"{screenshot_prefix}-01-notice.png"))

        fields: dict[str, str] = {
            "case_id": case_id,
            "company_number": str(packet["company_number"]),
            "penalty_reference": str(packet["penalty_reference"]),
            "company_name": str(packet["company_name"]),
            "deadline": str(packet["deadline"]),
            "ground": str(packet["ground"]),
            "amount_pence": str(packet["amount_pence"]),
            "evidence_hash": str(packet["evidence_hash"]),
            "idempotency_key": str(packet["idempotency_key"]),
            "narrative": str(packet["narrative"]),
            "simulate_timeout_ms": str(simulate_timeout_ms),
        }
        for name, value in fields.items():
            locator = self.page.locator(f'[name="{name}"]')
            if (
                locator.get_attribute("type") == "hidden"
                or locator.get_attribute("readonly") is not None
            ):
                locator.evaluate("(element, next) => { element.value = next; }", value)
            else:
                locator.fill(value)
        self.page.screenshot(path=str(self.screenshot_dir / f"{screenshot_prefix}-02-form.png"))
        self.check_kill()

        self.page.locator("button[type='submit']").click(no_wait_after=True)
        timed_out = False
        try:
            self.page.wait_for_selector("#confirmation", timeout=700 if simulate_timeout_ms else 15000)
        except PlaywrightTimeoutError:
            timed_out = True
        self.page.screenshot(path=str(self.screenshot_dir / f"{screenshot_prefix}-03-result.png"))

        confirmation = None
        duplicate = False
        if not timed_out:
            confirmation_node = self.page.locator("#confirmation")
            if confirmation_node.count():
                confirmation = (confirmation_node.get_attribute("data-reference") or "").strip() or None
                duplicate = confirmation_node.get_attribute("data-duplicate") == "true"
        return {
            "timed_out": timed_out,
            "confirmation_ref": confirmation,
            "duplicate": duplicate,
            "page_url": self.page.url,
        }

    def capture_case_workspace(self, url: str, name: str) -> None:
        self.navigate("/" if url == "/" else url)
        self.page.screenshot(path=str(self.screenshot_dir / f"{name}.png"), full_page=True)

    def close(self) -> None:
        try:
            if self.page.video is not None:
                self.video_path = Path(self.page.video.path())
            self._context.close()
            self._browser.close()
        finally:
            self._playwright.stop()
