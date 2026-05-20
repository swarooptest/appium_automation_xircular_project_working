import os
import time
import xml.etree.ElementTree as ET
import pandas as pd
from datetime import datetime
from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy
from appium.options.android import UiAutomator2Options
from PIL import Image, ImageDraw
import subprocess
import socket

# =========================================================
#  CONFIGURATION
# =========================================================
APP_PACKAGE = "com.flipkart.android"
APP_ACTIVITY = "com.flipkart.android.SplashActivity"
CAPTURE_DIR = "ui_capture"
AUTO_MODE = True  # True = auto crawl, False = manual navigation
ADB_PATH = "adb"

# =========================================================
#  UTILITY FUNCTIONS
# =========================================================
def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

def run_cmd(cmd):
    """Run a shell command and return output."""
    result = subprocess.run(cmd, shell=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != 0:
        raise Exception(result.stderr.strip())
    return result.stdout.strip()

def check_appium_connection():
    """Verify device & Appium server connectivity."""
    print("[*] Checking device connection...")
    out = run_cmd(f"{ADB_PATH} devices")
    if "device" not in out.split():
        raise Exception("❌ No Android device connected. Enable USB debugging.")
    print("✅ Device connected")

    print("[*] Checking Appium server...")
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(3)
        s.connect(("localhost", 4723))
        s.close()
        print("✅ Appium server reachable at localhost:4723")
    except Exception:
        raise Exception("❌ Appium server not reachable. Run `appium` in a terminal.")

# =========================================================
#  APP LAUNCH FUNCTION
# =========================================================
def launch_app():
    """Launch the target Android app using Appium."""
    print("[*] Launching app...")

    caps = {
        "platformName": "Android",
        "automationName": "UiAutomator2",
        "deviceName": "Android",
        "appPackage": APP_PACKAGE,
        "appActivity": APP_ACTIVITY,
        "appWaitActivity": "*",
        "noReset": False,
        "autoLaunch": True,
        "newCommandTimeout": 300
    }

    options = UiAutomator2Options().load_capabilities(caps)
    driver = webdriver.Remote("http://localhost:4723", options=options)

    # Ensure app launch success
    try:
        print("✅ Appium session started successfully.")
        driver.activate_app(APP_PACKAGE)
        time.sleep(5)
        pkg = driver.current_package
        print(f"📦 Current package: {pkg}")
        if pkg != APP_PACKAGE:
            print("⚠️ Warning: App might not have launched correctly.")
    except Exception as e:
        print(f"⚠️ App launch verification failed: {e}")

    return driver

# =========================================================
#  SCREEN CAPTURE & PARSE
# =========================================================
def capture_screen(driver, name):
    """Capture XML, screenshot, annotated image, and CSV for one screen."""
    screen_dir = os.path.join(CAPTURE_DIR, name)
    ensure_dir(screen_dir)

    xml_path = os.path.join(screen_dir, f"view_{name}.xml")
    png_path = os.path.join(screen_dir, f"screen_{name}.png")
    annotated_path = os.path.join(screen_dir, f"screen_{name}_annotated.png")
    csv_path = os.path.join(screen_dir, f"ui_elements_{name}.csv")

    print(f"\n[*] Dumping UI hierarchy for screen: {name}")

    # Ensure native context
    try:
        if "NATIVE_APP" in driver.contexts:
            driver.switch_to.context("NATIVE_APP")
    except Exception:
        pass

    # Get XML
    xml_data = ""
    try:
        xml_data = driver.page_source
    except Exception as e:
        print(f"⚠️ Failed to get page source: {e}")
        return

    with open(xml_path, "w", encoding="utf-8") as f:
        f.write(xml_data)

    # Screenshot
    driver.get_screenshot_as_file(png_path)

    # Parse XML safely
    try:
        root = ET.fromstring(xml_data)
    except ET.ParseError:
        print(f"⚠️ XML parse error on {name}, skipping parse.")
        return

    elements = []
    for node in root.iter("node"):
        rid = node.get("resource-id") or ""
        text = node.get("text") or ""
        desc = node.get("content-desc") or ""
        clazz = node.get("class") or ""
        bounds = node.get("bounds") or ""
        clickable = node.get("clickable") or "false"

        if not clazz:
            continue

        # Determine locator
        if rid:
            locator_type = "id"
            locator_value = rid
        elif desc:
            locator_type = "accessibility_id"
            locator_value = desc
        elif text:
            locator_type = "xpath"
            locator_value = f"//*[@text='{text}']"
        else:
            locator_type = "xpath"
            locator_value = f"//*[@class='{clazz}']"

        elements.append({
            "resource_id": rid,
            "text": text,
            "content_desc": desc,
            "class": clazz,
            "clickable": clickable,
            "locator_type": locator_type,
            "locator_value": locator_value,
            "bounds": bounds
        })

    pd.DataFrame(elements).to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"✅ Captured {len(elements)} UI elements for screen: {name}")

    # Annotate Screenshot
    try:
        img = Image.open(png_path)
        draw = ImageDraw.Draw(img)
        for e in elements:
            if not e["bounds"]:
                continue
            try:
                b = e["bounds"].replace("[", "").replace("]", ",").split(",")
                x1, y1, x2, y2 = map(int, b[:4])
                color = "green" if "Button" in e["class"] else "blue"
                draw.rectangle([(x1, y1), (x2, y2)], outline=color, width=3)
            except:
                continue
        img.save(annotated_path)
    except Exception as e:
        print(f"⚠️ Failed to annotate image: {e}")

    return {"xml": xml_path, "csv": csv_path, "png": png_path, "annotated": annotated_path}

# =========================================================
#  AUTO CRAWLER (Native + WebView)
# =========================================================
def auto_crawl(driver, depth=0, visited=None):
    """Recursively explore clickable elements in the app."""
    if visited is None:
        visited = set()

    xml = driver.page_source
    if xml in visited:
        return
    visited.add(xml)

    screen_name = f"screen_{len(visited)}"
    capture_screen(driver, screen_name)

    clickable_elements = driver.find_elements(AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().clickable(true)')
    for el in clickable_elements:
        try:
            el.click()
            time.sleep(2)
            auto_crawl(driver, depth + 1, visited)
            driver.back()
            time.sleep(1)
        except Exception:
            continue

    # Detect and handle WebViews
    try:
        contexts = driver.contexts
        for ctx in contexts:
            if "WEBVIEW" in ctx:
                print(f"🌐 Found WebView context: {ctx}")
                driver.switch_to.context(ctx)
                time.sleep(2)
                capture_screen(driver, f"{screen_name}_webview")
                driver.switch_to.context("NATIVE_APP")
    except Exception as e:
        print(f"⚠️ WebView handling failed: {e}")

# =========================================================
#  DASHBOARD GENERATION
# =========================================================
def generate_dashboard():
    """Generate HTML dashboard summarizing all screens."""
    html = """
    <html>
    <head><title>App UI Extractor Dashboard</title></head>
    <body style='font-family:Arial;'>
    <h2>📱 App UI Extractor Dashboard</h2>
    <hr>
    """
    for folder in sorted(os.listdir(CAPTURE_DIR)):
        subdir = os.path.join(CAPTURE_DIR, folder)
        if not os.path.isdir(subdir):
            continue
        html += f"<h3>📄 Screen: {folder}</h3>"
        for file in os.listdir(subdir):
            if file.endswith("_annotated.png"):
                html += f"<img src='{folder}/{file}' width='360'><br>"
            elif file.endswith(".csv"):
                html += f"<a href='{folder}/{file}' download>Download CSV</a><br><br>"
        html += "<hr>"
    html += "</body></html>"

    dash_path = os.path.join(CAPTURE_DIR, "dashboard.html")
    with open(dash_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"✅ Dashboard generated: {dash_path}")

# =========================================================
#  MAIN FUNCTION
# =========================================================
def main():
    print("🚀 Starting App UI Extractor...")
    check_appium_connection()
    ensure_dir(CAPTURE_DIR)

    # Launch app
    driver = launch_app()

    if AUTO_MODE:
        print("🤖 Running in Auto-Crawl Mode...")
        auto_crawl(driver)
    else:
        screens = [
            {"name": "home", "action": None},
            {"name": "offers", "action": "adb shell input tap 400 1800"},
            {"name": "cart", "action": "adb shell input tap 650 1800"}
        ]
        for s in screens:
            print(f"\n📱 Capturing screen: {s['name']}")
            if s["action"]:
                os.system(s["action"])
                time.sleep(3)
            capture_screen(driver, s["name"])

    driver.quit()
    print("\n🎯 App UI extraction completed successfully.")
    generate_dashboard()

# =========================================================
if __name__ == "__main__":
    main()
