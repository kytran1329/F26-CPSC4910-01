import os

import pytest
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.select import Select
from selenium.webdriver.support.ui import WebDriverWait


load_dotenv()


@pytest.fixture(scope="module")
def app_url():
    return os.getenv("APP_URL", "http://127.0.0.1:5000").rstrip("/")


@pytest.fixture(scope="module")
def logged_in_sponsor(app_url):
    username = os.getenv("SPONSOR_USER")
    password = os.getenv("SPONSOR_PASSWORD")
    if not username or not password:
        pytest.skip(
            "Set SPONSOR_USER and SPONSOR_PASSWORD to run sponsor dashboard tests."
        )

    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    browser = webdriver.Chrome(options=options)
    wait = WebDriverWait(browser, 15)

    try:
        browser.get(app_url)
        wait.until(
            EC.presence_of_element_located((By.NAME, "username"))
        ).send_keys(username)
        browser.find_element(By.NAME, "password").send_keys(password)
        wait.until(
            EC.element_to_be_clickable(
                (By.XPATH, "//button[normalize-space()='Login']")
            )
        ).click()
        wait.until(
            EC.text_to_be_present_in_element(
                (By.CLASS_NAME, "dashboard-name"), "Sponsor Dashboard"
            )
        )
        yield browser
    finally:
        browser.quit()


@pytest.fixture
def sponsor_dashboard(logged_in_sponsor, app_url):
    logged_in_sponsor.get(f"{app_url}/sponDash")
    WebDriverWait(logged_in_sponsor, 15).until(
        EC.text_to_be_present_in_element(
            (By.CLASS_NAME, "dashboard-name"), "Sponsor Dashboard"
        )
    )
    return logged_in_sponsor


def test_sponsor_dashboard_display(sponsor_dashboard):
    dashboard = sponsor_dashboard

    assert dashboard.find_element(By.CLASS_NAME, "dashboard-name").text.strip() == (
        "Sponsor Dashboard"
    )
    assert "Total Drivers" in dashboard.page_source
    assert "Pending Applications" in dashboard.page_source
    assert "Points Given This Month" in dashboard.page_source
    assert "Driver Information" in dashboard.page_source
    assert "Bulk Upload" in dashboard.page_source
    assert "Driver Point History" in dashboard.page_source


def test_create_sponsor_user_form(sponsor_dashboard):
    form = sponsor_dashboard.find_element(
        By.CSS_SELECTOR, "form[action='/sponDash/create-sponsor']"
    )

    for field_id in (
        "sponsor-first-name",
        "sponsor-last-name",
        "sponsor-email",
        "sponsor-password",
    ):
        assert form.find_element(By.ID, field_id).get_attribute("required")

    assert form.find_element(By.ID, "sponsor-email").get_attribute("type") == "email"
    assert form.find_element(By.ID, "sponsor-password").get_attribute(
        "minlength"
    ) == "8"
    assert form.find_element(
        By.XPATH, ".//button[normalize-space()='Create Sponsor User']"
    ).is_displayed()


@pytest.mark.parametrize(
    ("link_text", "url_fragment", "page_heading"),
    (
        ("Applications", "/sponDash/applications", "Sponsor Dashboard"),
        ("Drivers", "/sponDash/drivers", "Sponsor Dashboard"),
        ("Assign Points", "/assignPoints", "Assign Points"),
        ("Audit Logs", "/sponDash/audit", "Manage Audit Logs"),
    ),
)
def test_sponsor_navigation(
    sponsor_dashboard, link_text, url_fragment, page_heading
):
    sponsor_dashboard.find_element(By.LINK_TEXT, link_text).click()
    WebDriverWait(sponsor_dashboard, 15).until(
        EC.url_contains(url_fragment)
    )
    assert url_fragment in sponsor_dashboard.current_url
    assert page_heading in sponsor_dashboard.page_source


def test_driver_summary_expands(sponsor_dashboard):
    dashboard = sponsor_dashboard
    rows = dashboard.find_elements(By.CSS_SELECTOR, "tr.driver-row")
    if not rows:
        pytest.skip("No sponsor-company drivers are available for summary testing.")

    dashboard.execute_script("arguments[0].click();", rows[0])
    summary_id = rows[0].get_attribute("onclick").split("'")[1]
    summary = dashboard.find_element(By.ID, f"summary-{summary_id}")

    WebDriverWait(dashboard, 10).until(EC.visibility_of(summary))
    assert "Point Summary" in summary.text
    assert "Points Gained" in summary.text
    assert "Points Lost" in summary.text
    assert "Net Change" in summary.text


def test_point_history_filter(sponsor_dashboard):
    dashboard = sponsor_dashboard
    history_select = Select(
        dashboard.find_element(By.ID, "history_filter")
    )
    history_select.select_by_value("current_month")
    dashboard.find_element(
        By.XPATH, "//button[normalize-space()='Apply Filter']"
    ).click()

    WebDriverWait(dashboard, 15).until(
        EC.url_contains("history_filter=current_month")
    )
    selected = Select(dashboard.find_element(By.ID, "history_filter"))
    assert selected.first_selected_option.get_attribute("value") == "current_month"


def test_bulk_upload_displays_selected_file_name(sponsor_dashboard, tmp_path):
    dashboard = sponsor_dashboard
    upload_file = tmp_path / "sponsor-dashboard-test.txt"
    upload_file.write_text("test|upload", encoding="utf-8")

    dashboard.find_element(By.ID, "bulk-upload-file").send_keys(
        str(upload_file)
    )

    assert (
        dashboard.find_element(By.ID, "selected-file-name").text
        == upload_file.name
    )
