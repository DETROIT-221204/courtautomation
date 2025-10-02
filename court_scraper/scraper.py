from flask import Flask, render_template, request, session, redirect, url_for
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
import json
import time
import base64
import traceback  # Used for better error logging

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_captcha_flow'

# --- Configuration Maps (Simulating Real Data) ---
STATE_MAP = {
    "Delhi": "26",
    "Maharashtra": "27",
}

DISTRICT_MAP = {
    "Delhi": {"New Delhi": "7", "Central": "8"},  # Updated values for Delhi
    "Maharashtra": {"Mumbai": "1", "Pune": "2"},
}

# This map is only used to populate the dropdown on the client side (index.html).
Court_complex_Display = {
    "New Delhi": ["Patiala House Court Complex", "Dwarka Court Complex"],
    "Central": ["Tis Hazari Court Complex"],
    "Mumbai": ["Bombay High Court", "Mumbai City Civil Court"],
    "Pune": ["Shivajinagar Court Complex"],
}

# New Map for Court Establishment options (for display in index.html)
# Since the actual values are dynamic, we just provide representative names here.
Court_Establishment_Display = {
    "Patiala House Court Complex": ["District and Sessions Judge,New Delhi, PHC", "Chief Metropolitan Magistrate, New Delhi, PHC"],
    "Dwarka Court Complex": ["Senior Civil Judge", "Principal Judge Family Court"],
    "Tis Hazari Court Complex": ["Additional Sessions Judge", "Metropolitan Magistrate"],
}

# Helper data structure to pass to the HTML template
data_for_form = {
    "states": STATE_MAP,
    "districts": DISTRICT_MAP,
    "complexes": Court_complex_Display,
    "establishments": Court_Establishment_Display,  # Added new map
}


def close_modal(driver):
    """Attempts to close an initial loading or alert modal that might block interaction."""
    try:
        # Tries to send ESC key to dismiss modal which is often effective
        driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.ESCAPE)
        WebDriverWait(driver, 1).until(
            EC.invisibility_of_element_located((By.CSS_SELECTOR, ".modal-backdrop"))
        )
        # print("Modal dismissed with ESC.")
    except Exception:
        pass


def automate_initial_selections(driver, state_name, district_name, petitioner, year):
    """
    Performs all the state/district/party data input steps.
    """
    state_value = STATE_MAP.get(state_name)
    district_value = DISTRICT_MAP.get(state_name, {}).get(district_name)

    if not state_value or not district_value:
        raise ValueError("Invalid state or district selection for automation.")

    driver.get("https://services.ecourts.gov.in/ecourtindia_v6/?p=casestatus/index")
    close_modal(driver)

    # 1. Select State
    state_dropdown = Select(WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.ID, "sess_state_code"))
    ))
    state_dropdown.select_by_value(state_value)
    close_modal(driver)

    # 2. Select District
    district_dropdown_el = WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.ID, "sess_dist_code"))
    )
    WebDriverWait(driver, 15).until(
        lambda d: len(district_dropdown_el.find_elements(By.TAG_NAME, "option")) > 1
    )
    Select(district_dropdown_el).select_by_value(district_value)
    close_modal(driver)

    # 3. Select Court Complex (Index 1)
    court_complex_dropdown_el = WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.ID, "court_complex_code"))
    )
    WebDriverWait(driver, 15).until(
        lambda d: len(court_complex_dropdown_el.find_elements(By.TAG_NAME, "option")) > 1
    )
    Select(court_complex_dropdown_el).select_by_index(1)
    close_modal(driver)

    # 4. Select Court Establishment (Index 1)
    court_establishment_dropdown_el = WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.ID, "court_est_code"))
    )
    WebDriverWait(driver, 15).until(
        lambda d: len(court_establishment_dropdown_el.find_elements(By.TAG_NAME, "option")) > 1
    )
    Select(court_establishment_dropdown_el).select_by_index(1)
    close_modal(driver)

    # 5. Fill Petitioner/Respondent
    WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.ID, "petres_name"))
    ).send_keys(petitioner)

    # 6. Fill Registration Year
    WebDriverWait(driver, 15).until(
        EC.presence_of_element_located((By.ID, "rgyearP"))
    ).send_keys(year)

    print("Initial selections and data input successful.")
    # Return the driver object so the calling function can continue or close it
    return driver


@app.route("/", methods=["GET", "POST"])
def home():
    """Handles Step 1: User fills in form data, Python captures Captcha image."""
    if request.method == "POST":
        state_name = request.form.get("state")
        district_name = request.form.get("district")
        petitioner = request.form.get('petitioner_respondent')
        year = request.form.get('registration_year')

        try:
            # Setup Chrome
            chrome_options = webdriver.ChromeOptions()
            chrome_options.add_experimental_option("detach", True)
            driver = webdriver.Chrome(options=chrome_options)

            # Perform initial automation steps
            driver = automate_initial_selections(driver, state_name, district_name, petitioner, year)

            # --- CAPTCHA CAPTURE ---
            captcha_img_el = WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.ID, "captcha_image"))
            )
            captcha_base64 = captcha_img_el.screenshot_as_base64

            # Close the automated browser session (crucial for Canvas environment)
            driver.quit()

            # Prepare data to send to the Captcha solving step
            search_details = {
                "State": state_name,
                "District": district_name,
                "Petitioner": petitioner,
                "Year": year
            }

            return render_template("captcha_form.html",
                                   captcha_image_base64=captcha_base64,
                                   search_details=search_details)

        except Exception as e:
            try:
                driver.quit()
            except:
                pass
            traceback.print_exc()
            return f"❌ An error occurred during automation setup: {e}"

    # Render the initial HTML form
    return render_template("index.html", data=json.dumps(data_for_form))


@app.route("/submit_captcha", methods=["POST"])
def submit_captcha():
    """Handles Step 2: User submits Captcha, Python re-runs automation, fills Captcha, and clicks Go."""

    # Retrieve all previous and new form data
    state_name = request.form.get("state")
    district_name = request.form.get("district")
    petitioner = request.form.get('petitioner')
    year = request.form.get('year')
    captcha_text = request.form.get('captcha_text')

    if not all([state_name, district_name, petitioner, year, captcha_text]):
        return "❌ Missing required data to complete the search."

    print(f"Final submission attempt with Captcha: '{captcha_text}'")

    try:
        # 1. Re-Setup Chrome
        chrome_options = webdriver.ChromeOptions()
        chrome_options.add_experimental_option("detach", True)
        driver = webdriver.Chrome(options=chrome_options)

        # 2. Re-Perform initial automation steps (necessary since the browser was closed)
        driver = automate_initial_selections(driver, state_name, district_name, petitioner, year)

        # 3. Fill Captcha Field (ID: fcaptcha_code)
        captcha_input = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.ID, "fcaptcha_code"))
        )
        captcha_input.send_keys(captcha_text)
        print(f"Captcha filled: {captcha_text}")

        # 4. Click Go Button
        # The Go button is a generic button with type="button" and onclick="Submit_party_name()"
        go_button = WebDriverWait(driver, 15).until(
            EC.element_to_be_clickable((By.XPATH, "//button[text()='Go']"))
        )
        go_button.click()
        print("Go button clicked. Waiting for search results...")

        # 5. Wait for success or capture result page URL/screenshot (Placeholder)
        # You would add logic here to scrape the result data.
        time.sleep(5)  # Wait for results page to load

        final_url = driver.current_url

        driver.quit()

        return f"""
        <div style="padding: 20px; background-color: #e6fffa; border: 1px solid #81e6d9; border-radius: 8px;">
            <h2 style="color: #38a169;">🎉 Final Automation Complete!</h2>
            <p>The form was submitted with the Captcha: <strong>{captcha_text}</strong></p>
            <p>The automation successfully reached the final search results page (or attempted to):</p>
            <p><strong>Final URL reached:</strong> <a href="{final_url}" target="_blank" style="color:#2b6cb0;">{final_url}</a></p>
            <p style="font-size: 0.9em; color: #718096;">The browser was closed. Check the URL above to see if the search was successful.</p>
        </div>
        """

    except Exception as e:
        try:
            driver.quit()
        except:
            pass
        traceback.print_exc()
        return f"❌ An error occurred during final automation (Step 2): {e}"

if __name__ == "__main__":
    app.run(debug=True)
