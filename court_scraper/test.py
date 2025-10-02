from flask import Flask, render_template, request, session, redirect, url_for
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys  # Needed for modal closing
import json
import time
import base64  # Needed to encode the captcha image for the web

# Flask session is required to store data (like the driver session ID)
# between requests, but since we cannot reliably maintain the Chrome driver
# session across requests in this execution environment, we will simplify:
# The script will now capture the CAPTCHA image and prompt the user.

app = Flask(__name__)
# Set a secret key for session management (required for using Flask session)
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
        print("Modal dismissed with ESC.")
    except Exception:
        # print("No initial modal detected or successfully dismissed.")
        pass


@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        # --- Form Data Retrieval ---
        state_name = request.form.get("state")
        district_name = request.form.get("district")
        petitioner = request.form.get('petitioner_respondent')
        year = request.form.get('registration_year')

        state_value = STATE_MAP.get(state_name)
        district_value = DISTRICT_MAP.get(state_name, {}).get(district_name)

        if not state_value or not district_value:
            return "❌ Invalid state or district selection received from form. Check configuration maps."

        # Setup Chrome
        chrome_options = webdriver.ChromeOptions()
        chrome_options.add_experimental_option("detach", True)

        try:
            driver = webdriver.Chrome(options=chrome_options)
        except Exception as e:
            return f"❌ Failed to initialize Chrome driver. Ensure 'chromedriver' is accessible on your system PATH. Error: {e}"

        driver.get("https://services.ecourts.gov.in/ecourtindia_v6/?p=casestatus/index")
        close_modal(driver)

        try:
            # 1. Select State
            state_dropdown = Select(WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.ID, "sess_state_code"))
            ))
            state_dropdown.select_by_value(state_value)

            # 2. Select District
            district_dropdown_el = WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.ID, "sess_dist_code"))
            )
            WebDriverWait(driver, 15).until(
                lambda d: len(district_dropdown_el.find_elements(By.TAG_NAME, "option")) > 1
            )
            Select(district_dropdown_el).select_by_value(district_value)

            # 3. Select Court Complex (Index 1)
            court_complex_dropdown_el = WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.ID, "court_complex_code"))
            )
            WebDriverWait(driver, 15).until(
                lambda d: len(court_complex_dropdown_el.find_elements(By.TAG_NAME, "option")) > 1
            )
            Select(court_complex_dropdown_el).select_by_index(1)

            # 4. Select Court Establishment (Index 1)
            court_establishment_dropdown_el = WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.ID, "court_est_code"))
            )
            WebDriverWait(driver, 15).until(
                lambda d: len(court_establishment_dropdown_el.find_elements(By.TAG_NAME, "option")) > 1
            )
            Select(court_establishment_dropdown_el).select_by_index(1)

            # 5. Fill Petitioner/Respondent
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.ID, "petres_name"))
            ).send_keys(petitioner)

            # 6. Fill Registration Year
            WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.ID, "rgyearP"))
            ).send_keys(year)

            # --- CAPTCHA CAPTURE ---

            # 7. Locate the Captcha Image element
            captcha_img_el = WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((By.ID, "captcha_image"))
            )

            # Get the Captcha image as a Base64 string
            # This is reliable for display and avoids saving files
            captcha_base64 = captcha_img_el.screenshot_as_base64

            # Close the automated browser session
            driver.quit()

            # Prepare data to send to the Captcha solving step/template
            return render_template("captcha.html",
                                   captcha_image_base64=captcha_base64,
                                   search_details={
                                       "State": state_name,
                                       "District": district_name,
                                       "Petitioner": petitioner,
                                       "Year": year
                                   })

        except Exception as e:
            try:
                driver.quit()
            except:
                pass
            import traceback
            traceback.print_exc()
            return f"❌ An error occurred during automation setup: {e}"

    # Render the initial HTML form
    return render_template("index.html", data=json.dumps(data_for_form))


if __name__ == "__main__":
    app.run(debug=True)
