from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Create options object
options = UiAutomator2Options()
options.platform_name = "Android"
options.device_name = "1e598a5063ff"
options.platform_version = "11"
options.app_package = "com.google.android.calculator"
options.app_activity = "com.android.calculator2.Calculator"
options.automation_name = "UiAutomator2"

# Connect to Appium server
driver = webdriver.Remote("http://localhost:4723", options=options)

try:
    # Wait for calculator to load
    wait = WebDriverWait(driver, 10)

    # Example: Calculate 5 + 3 = 8
    driver.find_element(AppiumBy.ID, "com.google.android.calculator:id/digit_5").click()
    driver.find_element(AppiumBy.ID, "com.google.android.calculator:id/op_add").click()
    driver.find_element(AppiumBy.ID, "com.google.android.calculator:id/digit_3").click()
    driver.find_element(AppiumBy.ID, "com.google.android.calculator:id/eq").click()

    # Get result
    result = driver.find_element(AppiumBy.ID, "com.google.android.calculator:id/result").text
    print(f"Result: {result}")

except Exception as e:
    print(f"Error: {e}")

finally:
    driver.quit()