import os, time, sqlite3, requests
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup

DB_FILE = "ecourts_cases.db"
DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# ------------- DB setup -------------
def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS cases (
            id INTEGER PRIMARY KEY,
            case_type TEXT,
            case_number TEXT,
            year TEXT,
            parties TEXT,
            filing_date TEXT,
            next_hearing TEXT,
            status TEXT,
            pdf_url TEXT,
            pdf_path TEXT,
            raw_response TEXT,
            scraped_at TEXT
        )""")
init_db()

# ------------- helper to save record -------------
def save_case(record):
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            INSERT INTO cases (case_type, case_number, year, parties, filing_date, next_hearing, status, pdf_url, pdf_path, raw_response, scraped_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record.get("case_type"),
            record.get("case_number"),
            record.get("year"),
            record.get("parties"),
            record.get("filing_date"),
            record.get("next_hearing"),
            record.get("status"),
            record.get("pdf_url"),
            record.get("pdf_path"),
            record.get("raw_response"),
            record.get("scraped_at")
        ))
    print("Saved:", record.get("case_type"), record.get("case_number"))

# ------------- Selenium setup (like Cookie Clicker example) -------------
def make_driver(headless=True):
    chrome_options = webdriver.ChromeOptions()
    if headless:
        chrome_options.add_argument("--headless=new")
    chrome_options.add_experimental_option("detach", True)  # browser stays open if not headless
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")

    driver = webdriver.Chrome(options=chrome_options)
    driver.set_page_load_timeout(30)
    return driver

# ------------- Example scraping workflow -------------
def scrape_case_hc(case_type, case_number, year):
    """
    Example function: open HC services search, enter values, parse result.
    You MUST inspect the actual form fields/IDs and network to adapt selectors.
    """
    driver = make_driver(headless=False)  # show browser for debugging
    try:
        start_url = "https://hcservices.ecourts.gov.in/hcservices/main.php"
        driver.get(start_url)

        wait = WebDriverWait(driver, 15)

        # Example (pseudo – you must adapt these selectors by inspecting page source!)
        # case_type_input = wait.until(EC.presence_of_element_located((By.NAME, "caseType")))
        # case_number_input = driver.find_element(By.NAME, "caseNo")
        # year_input = driver.find_element(By.NAME, "caseYear")
        #
        # case_type_input.send_keys(case_type)
        # case_number_input.send_keys(case_number)
        # year_input.send_keys(year)
        #
        # submit_button = driver.find_element(By.ID, "searchBtn")
        # submit_button.click()

        # WAIT for result area to load (adjust CSS/XPath after inspecting the site)
        time.sleep(3)

        html = driver.page_source
        soup = BeautifulSoup(html, "html.parser")

        # Example dummy parsing (replace with correct selectors)
        parties = soup.select_one(".caseParties").get_text(strip=True) if soup.select_one(".caseParties") else None
        filing_date = soup.select_one(".filingDate").get_text(strip=True) if soup.select_one(".filingDate") else None
        next_hearing = soup.select_one(".nextHearing").get_text(strip=True) if soup.select_one(".nextHearing") else None
        status = soup.select_one(".caseStatus").get_text(strip=True) if soup.select_one(".caseStatus") else None

        # find PDF link if present
        pdf_url, pdf_path = None, None
        pdf_link_tag = soup.find("a", string=lambda s: s and ("JUDGMENT" in s.upper() or "ORDER" in s.upper()))
        if pdf_link_tag and pdf_link_tag.get("href"):
            pdf_url = pdf_link_tag["href"]
            from urllib.parse import urljoin
            if pdf_url.startswith("/"):
                pdf_url = urljoin(start_url, pdf_url)

            # download PDF
            try:
                r = requests.get(pdf_url, timeout=30, stream=True, headers={"User-Agent": "MyScraper/0.1"})
                r.raise_for_status()
                fname = f"{case_type}_{case_number}_{year}.pdf".replace(" ", "_")
                pdf_path = os.path.join(DOWNLOAD_DIR, fname)
                with open(pdf_path, "wb") as f:
                    for chunk in r.iter_content(1024*8):
                        f.write(chunk)
            except Exception as e:
                print("Failed to download PDF:", e)

        record = {
            "case_type": case_type,
            "case_number": case_number,
            "year": year,
            "parties": parties,
            "filing_date": filing_date,
            "next_hearing": next_hearing,
            "status": status,
            "pdf_url": pdf_url,
            "pdf_path": pdf_path,
            "raw_response": html[:200000],
            "scraped_at": datetime.utcnow().isoformat()
        }
        save_case(record)
        return record

    finally:
        driver.quit()

# ---------------- Example usage ----------------
if __name__ == "__main__":
    rec = scrape_case_hc("CIVIL", "123", "2023")
    print("Done:", rec)
