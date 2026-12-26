"""Clicks through the whole app like a user and saves the README screenshots.

Needs a running app and Playwright:
    pip install playwright && playwright install chromium
    python tests/e2e/smoke.py http://localhost:8000
"""
import io
import os
import re
import sys
import uuid
from pathlib import Path

from PIL import Image
from playwright.sync_api import Page, expect, sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
SHOTS = Path(__file__).resolve().parents[2] / "docs" / "screenshots"
problems: list[str] = []


def watch(page: Page) -> None:
    page.on("pageerror", lambda e: problems.append(f"{page.url}: {e}"))
    page.on("console", lambda m: problems.append(f"{page.url}: {m.text}") if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.on("response", lambda r: problems.append(f"{r.status} {r.url}") if r.url.startswith(BASE) and r.status >= 500 else None)


def shot(page: Page, name: str) -> None:
    page.screenshot(path=str(SHOTS / f"{name}.png"))
    print("  saved", name)


def demo_login(page: Page, role: str) -> None:
    page.goto(f"{BASE}/login")
    page.get_by_role("button", name=f"Continue as {role}").click()
    page.wait_for_url(lambda url: "/login" not in url)


def tap_map(page: Page) -> None:
    box = page.locator(".leaflet-container").last
    box.scroll_into_view_if_needed()
    page.wait_for_timeout(500)
    box.click(position={"x": 180, "y": 130})


def new_traveller(page: Page) -> None:
    page.goto(f"{BASE}/register")
    page.get_by_role("button", name="Create account").click()
    expect(page.get_by_text("Enter your name.")).to_be_visible()  # validation works
    page.get_by_label("Name").fill("Kavya")
    page.get_by_label("Email").fill(f"kavya-{uuid.uuid4().hex[:8]}@example.com")
    page.get_by_label("Password").fill("Testing123")
    page.get_by_role("button", name="Create account").click()
    page.wait_for_url(f"{BASE}/")


def traveller_journey(page: Page) -> None:
    print("Traveller")
    new_traveller(page)
    page.locator("form select").nth(1).select_option("mangaluru")
    page.locator("form select").nth(0).select_option("bengaluru")
    page.get_by_role("button", name="Compare routes").click()
    expect(page.get_by_text("Shiradi Ghat").first).to_be_visible()
    page.wait_for_timeout(1500)
    page.locator("figure button").nth(24).hover()
    shot(page, "routes")

    page.goto(f"{BASE}/planner")
    page.get_by_label("Leave at").fill(page.get_by_label("Leave at").input_value()[:11] + "20:00")
    page.get_by_role("button", name="Make a plan").click()
    expect(page.get_by_text("Do not start at this time.")).to_be_visible()
    page.wait_for_timeout(1200)
    shot(page, "planner_closed_gate")
    page.get_by_role("button", name="Use this time").click()
    expect(page.get_by_text("Do not start at this time.")).to_have_count(0)
    page.get_by_role("button", name="Save trip").click()
    expect(page.get_by_text("Trip saved")).to_be_visible()
    page.get_by_role("tab", name="My trips").click()
    page.get_by_role("button", name="Share trip").click()
    link = page.locator("code").inner_text()
    visitor = page.context.browser.new_page()
    watch(visitor)
    visitor.goto(link)
    expect(visitor.get_by_role("heading", name=re.compile("Mysuru – Ooty"))).to_be_visible()
    visitor.close()
    page.get_by_role("button", name="Start trip").click()
    expect(page.get_by_text("On the way", exact=True)).to_be_visible()

    page.goto(f"{BASE}/wildlife")
    page.get_by_role("tab", name="Report an animal").click()
    page.get_by_role("button", name="Send report").click()
    expect(page.get_by_role("alert").filter(has_text="Choose the place")).to_be_visible()
    tap_map(page)
    page.get_by_role("button", name="Send report").click()
    expect(page.get_by_text("Report sent. Status:")).to_be_visible()

    page.goto(f"{BASE}/reports")
    page.get_by_role("tab", name="Report a problem").click()
    page.get_by_label("Description").fill("Lorry stopped in the left lane")
    tap_map(page)
    picture = io.BytesIO()
    Image.new("RGB", (900, 600), "#3a5688").save(picture, "JPEG")
    page.get_by_label("Photo (optional)").set_input_files({"name": "lorry.jpg", "mimeType": "image/jpeg", "buffer": picture.getvalue()})
    page.get_by_role("button", name="Send report").click()
    expect(page.get_by_text("It appears on the map after")).to_be_visible()

    page.goto(f"{BASE}/emergency")
    page.get_by_label("Name").fill("Amma")
    page.get_by_label("Email").fill("amma@example.com")
    page.get_by_role("button", name="Add contact").click()
    expect(page.get_by_text("amma@example.com")).to_be_visible()
    button = page.get_by_role("button", name=re.compile("SOS"))
    button.scroll_into_view_if_needed()
    button.click()  # a short tap must not send anything
    page.wait_for_timeout(400)
    expect(page.get_by_text("I am safe now")).to_have_count(0)
    box = button.bounding_box()
    page.mouse.move(box["x"] + 80, box["y"] + 80)
    page.mouse.down()
    page.wait_for_timeout(1800)
    page.mouse.up()
    expect(page.get_by_text("I am safe now")).to_be_visible(timeout=15_000)
    expect(page.get_by_text("email is not set up on this server").first).to_be_visible()
    shot(page, "emergency")
    page.get_by_role("button", name="I am safe now").click()
    expect(page.get_by_role("heading", name="History")).to_be_visible()

    page.goto(f"{BASE}/profile")
    page.get_by_label("Nickname").fill("My bike")
    page.get_by_role("button", name="Add vehicle").click()
    expect(page.get_by_text("Others see: MOT-")).to_be_visible()
    page.get_by_label("Traffic: Email").check()
    page.get_by_label("Allow GPS sharing").check()
    page.goto(f"{BASE}/traffic")
    page.get_by_role("button", name="Estimate").click()
    expect(page.get_by_text("A simple queue formula gives")).to_be_visible()
    for path in ("map", "weather", "about", "ghats", "nowhere"):
        page.goto(f"{BASE}/{path}")
        page.wait_for_timeout(700)


def admin_journey(page: Page) -> None:
    """Uses the reports sent by the traveller above."""
    print("Administrator")
    demo_login(page, "Administrator")
    page.goto(f"{BASE}/admin?tab=wildlife")
    page.get_by_role("button", name="Verify").first.click()
    expect(page.get_by_text("Travellers told")).to_be_visible()
    page.goto(f"{BASE}/admin?tab=reports")
    page.get_by_role("button", name="Approve").first.click()
    expect(page.get_by_text("Travellers told")).to_be_visible()
    for tab in ("bends", "rules", "risk", "users", "audit", "emergencies", "overview"):
        page.goto(f"{BASE}/admin?tab={tab}")
        page.wait_for_timeout(900)
    shot(page, "admin_overview")

    page.goto(f"{BASE}/admin?tab=simulation")
    page.get_by_role("button", name=re.compile("Bus meets motorcycle")).click()
    page.get_by_role("link", name="Open the driver’s view").click()
    expect(page.get_by_text("Large vehicle coming towards you")).to_be_visible(timeout=60_000)
    page.wait_for_timeout(1500)
    shot(page, "ghat_warning")

    phone = page.context.browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    small = phone.new_page()
    watch(small)
    small.goto(BASE)
    small.get_by_role("button", name="ಕನ್ನಡ").click()
    small.wait_for_timeout(1500)
    shot(small, "mobile_home_kannada")
    small.goto(f"{BASE}/ghats/charmadi")
    small.wait_for_timeout(2500)
    small.get_by_role("heading", name="ಚಾಲಕರ ನೋಟ").scroll_into_view_if_needed()
    small.wait_for_timeout(500)
    shot(small, "mobile_ghat_kannada")

    page.goto(f"{BASE}/admin?tab=simulation")
    page.get_by_role("button", name=re.compile("Elephant near")).click()
    page.wait_for_timeout(18_000)
    shot(page, "simulation")
    page.goto(f"{BASE}/wildlife")
    page.wait_for_timeout(2000)
    shot(page, "wildlife")
    page.goto(BASE)
    page.wait_for_timeout(2500)
    shot(page, "home")
    page.goto(f"{BASE}/admin?tab=simulation")
    page.get_by_role("button", name=re.compile("Accident on the")).click()
    page.get_by_role("link", name="Open the traffic page").click()
    page.wait_for_timeout(54_000)
    shot(page, "traffic")
    page.goto(f"{BASE}/admin?tab=simulation")
    page.get_by_role("button", name="Pause").click()
    page.get_by_role("button", name="Resume").click()
    page.get_by_role("button", name="Stop and clear").click()
    expect(page.get_by_text("Simulation is running")).to_have_count(0)
    phone.close()


def fleet_journey(page: Page) -> None:
    print("Fleet operator")
    demo_login(page, "Fleet operator")
    expect(page.get_by_role("heading", name="Sahyadri Demo Travels")).to_be_visible()


if __name__ == "__main__":
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        for journey in (traveller_journey, admin_journey, fleet_journey):
            context = browser.new_context(viewport={"width": 1366, "height": 860}, locale="en-IN")
            page = context.new_page()
            page.set_default_timeout(15_000)
            watch(page)
            try:
                journey(page)
            except Exception:
                page.screenshot(path="e2e_failure.png")
                raise
            context.close()
        browser.close()
    if problems:
        print("\n".join(["Problems:", *dict.fromkeys(problems)]))
        sys.exit(1)
    print("All journeys passed.")
