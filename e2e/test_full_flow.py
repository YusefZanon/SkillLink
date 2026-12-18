"""The main path through SkillLink, as three people see it in a real browser."""
import os
import re
import uuid

import pytest
from playwright.sync_api import Browser, Page, expect, sync_playwright

SITE = os.environ.get("SITE_URL", "http://localhost:8080")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@skilllink.app")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
PASSWORD = "Passw0rd-e2e"


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        yield browser
        browser.close()


def new_page(browser: Browser) -> Page:
    """A separate browser profile, so every person has their own login."""
    page = browser.new_context(base_url=SITE, viewport={"width": 1400, "height": 900}).new_page()
    page.set_default_timeout(15_000)
    page.on("dialog", lambda dialog: dialog.accept())
    return page


def sign_up(browser: Browser, role: str, name: str) -> tuple[Page, str]:
    page, email = new_page(browser), f"{uuid.uuid4().hex[:10]}@example.com"
    page.goto("/signup")
    page.locator(".account-type-card", has_text=role).click()
    page.fill("#signup-name", name)
    page.fill("#signup-email", email)
    page.fill("#signup-password", PASSWORD)
    page.fill("#signup-confirm-password", PASSWORD)
    page.check("[name=agreeToTerms]")
    page.click(".signup-submit")
    expect(page).to_have_url(re.compile("dashboard"))
    return page, email


def log_in(page: Page, email: str, password: str) -> None:
    page.goto("/login")
    page.fill("#login-email", email)
    page.fill("#login-password", password)
    page.click(".login-submit")


def test_from_sign_up_to_message(browser):
    title, skill = f"Website for a bakery {uuid.uuid4().hex[:6]}", f"Skill {uuid.uuid4().hex[:6]}"

    # A client posts a project. Freelancers cannot see it yet.
    client, _ = sign_up(browser, "Client", "Salma Adel")
    client.get_by_role("button", name="Post a New Project").click()
    form = client.locator(".client-job-form")
    form.get_by_label("Project Title").fill(title)
    form.get_by_label("Minimum Budget (USD)").fill("300")
    form.get_by_label("Maximum Budget (USD)").fill("900")
    form.get_by_placeholder("Type a skill and press Enter").fill(skill)
    form.get_by_role("button", name="Add", exact=True).click()
    form.get_by_label("Project Description").fill("A small website with a menu, opening hours and a contact page.")
    form.get_by_role("button", name="Send for Approval").click()
    card = client.locator(".client-project-item", has_text=title)
    expect(card.locator(".client-status")).to_have_text("Waiting for Approval")

    first, _ = sign_up(browser, "Freelancer", "Omar Nabil")
    second, _ = sign_up(browser, "Freelancer", "Hana Samir")
    expect(first.locator(".token-balance")).to_have_text("40 Tokens")
    first.goto(f"/jobs?q={title}")
    expect(first.get_by_text("No jobs found")).to_be_visible()

    # An administrator approves it and verifies the client.
    admin = new_page(browser)
    log_in(admin, ADMIN_EMAIL, ADMIN_PASSWORD)
    expect(admin).to_have_url(re.compile("/admin"))
    admin.goto("/admin/jobs")
    admin.locator(".admin-job", has_text=title).get_by_role("button", name="Approve", exact=True).click()
    expect(admin.locator(".admin-job", has_text=title)).to_have_count(0)

    # Both freelancers find it by its skill and apply for 5 tokens each.
    for person in (first, second):
        person.goto(f"/jobs?q={skill}")
        person.locator(".job-card", has_text=title).get_by_role("button", name="Apply Now").click()
        person.locator(".apply-dialog textarea").fill("I have built several websites like this.")
        person.get_by_role("button", name="Submit application").click()
        expect(person.locator(".token-balance")).to_have_text("35 Tokens")

    # The client accepts one of them; the other is cancelled without a refund.
    client.goto("/client-dashboard")
    client.locator(".client-project-item", has_text=title).get_by_role("button", name="View Applicants").click()
    client.locator(".applicant-card", has_text="Omar Nabil").get_by_role("button", name="Accept").click()
    expect(client.locator(".applicant-card", has_text="Omar Nabil").locator(".applicant-status")).to_have_text("Accepted")
    expect(client.locator(".applicant-card", has_text="Hana Samir").locator(".applicant-status")).to_have_text("Cancelled")
    second.goto("/applications")
    expect(second.locator(".application-card", has_text=title).locator(".application-status")).to_have_text("Cancelled")
    expect(second.locator(".token-balance")).to_have_text("35 Tokens")

    # They talk about the work.
    client.locator(".applicant-card", has_text="Omar Nabil").get_by_role("button", name="Message").click()
    client.get_by_label("Write your message").fill("Welcome! Can you start on Sunday?")
    client.get_by_role("button", name="Send", exact=True).click()
    first.goto("/messages")
    first.locator(".conversation-item", has_text=title).click()
    expect(first.locator(".message-bubble", has_text="Can you start on Sunday?")).to_be_visible()


def test_changing_the_password_logs_out_other_devices(browser):
    here, email = sign_up(browser, "Client", "Two Devices")
    there = new_page(browser)
    log_in(there, email, PASSWORD)
    expect(there).to_have_url(re.compile("client-dashboard"))

    here.goto("/settings")
    here.get_by_role("button", name="Security").click()
    fields = here.locator(".settings-password-input input")
    for index, value in enumerate((PASSWORD, "Another-passw0rd", "Another-passw0rd")):
        fields.nth(index).fill(value)
    here.get_by_role("button", name="Update Password").click()
    expect(here.get_by_text("Your other devices were logged out")).to_be_visible()

    here.reload()
    expect(here).to_have_url(re.compile("/settings"))
    there.reload()
    expect(there).to_have_url(re.compile("/login"))


def test_pages_are_private_and_legal_pages_are_not(browser):
    page = new_page(browser)
    page.goto("/dashboard")
    expect(page).to_have_url(re.compile("/login"))
    for path, heading in (("/terms", "Terms of Service"), ("/privacy", "Privacy Policy")):
        page.goto(path)
        expect(page.get_by_role("heading", name=heading)).to_be_visible()
