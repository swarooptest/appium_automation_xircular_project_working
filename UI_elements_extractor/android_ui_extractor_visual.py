import os
import subprocess
import xml.etree.ElementTree as ET
import pandas as pd
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

# ----------------------- #
#  ADB Utilities
# ----------------------- #
def run_adb_command(cmd):
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True, text=True)
    if result.returncode != 0:
        print("⚠️ ADB Error:", result.stderr.strip())
    return result.stdout.strip()

def check_device_connected():
    devices = run_adb_command("adb devices")
    connected = [line for line in devices.splitlines() if "device" in line and not line.startswith("List")]
    if not connected:
        raise Exception("❌ No Android device connected. Enable USB debugging and try again.")
    print("✅ Device connected:", connected[0].split()[0])

# ----------------------- #
#  Extraction Functions
# ----------------------- #
def dump_ui_hierarchy():
    """Dump current UI XML from device."""
    print("[*] Dumping UI hierarchy...")
    run_adb_command("adb shell uiautomator dump /sdcard/view.xml")
    run_adb_command("adb pull /sdcard/view.xml .")
    print("✅ UI hierarchy saved as view.xml")
    return "view.xml"

def capture_screenshot():
    """Capture current device screen."""
    print("[*] Capturing screenshot...")
    run_adb_command("adb exec-out screencap -p > screen.png")
    if not os.path.exists("screen.png"):
        raise Exception("❌ Screenshot capture failed.")
    print("✅ Screenshot saved as screen.png")
    return "screen.png"

def parse_ui_xml(xml_file):
    """Parse UI XML file and extract locator information."""
    print("[*] Parsing XML...")
    tree = ET.parse(xml_file)
    root = tree.getroot()

    elements = []
    for node in root.iter():
        if node.tag == "hierarchy":
            continue

        data = {
            "resource_id": node.get("resource-id"),
            "content_desc": node.get("content-desc"),
            "text": node.get("text"),
            "class": node.get("class"),
            "bounds": node.get("bounds"),
            "clickable": node.get("clickable"),
            "focusable": node.get("focusable"),
            "enabled": node.get("enabled")
        }

        if not (data["resource_id"] or data["content_desc"] or data["text"]):
            continue

        if data["resource_id"]:
            data["locator_type"] = "id"
            data["locator_value"] = data["resource_id"]
        elif data["content_desc"]:
            data["locator_type"] = "accessibility_id"
            data["locator_value"] = data["content_desc"]
        elif data["text"]:
            data["locator_type"] = "xpath"
            data["locator_value"] = f"//*[@text='{data['text']}']"
        else:
            data["locator_type"] = None
            data["locator_value"] = None

        elements.append(data)

    print(f"✅ Parsed {len(elements)} UI elements.")
    return elements

def save_to_csv(elements, output_file=None):
    """Save extracted data to CSV."""
    if not output_file:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"ui_elements_{timestamp}.csv"
    df = pd.DataFrame(elements)
    df.to_csv(output_file, index=False, encoding="utf-8-sig")
    print(f"✅ Saved UI data to {output_file}")
    return output_file

# ----------------------- #
#  Visual Overlay
# ----------------------- #
def draw_bounding_boxes(image_path, elements, output_path="screen_annotated.png"):
    """Draw bounding boxes around UI elements on the screenshot."""
    print("[*] Drawing bounding boxes...")
    img = Image.open(image_path)
    draw = ImageDraw.Draw(img)
    font = None

    for e in elements:
        if not e["bounds"]:
            continue
        try:
            # Parse bounds like [x1,y1][x2,y2]
            b = e["bounds"].replace("[", "").replace("]", ",").split(",")
            x1, y1, x2, y2 = map(int, b[:4])

            # Color based on element type
            color = "red"
            if "Button" in e["class"]:
                color = "green"
            elif "EditText" in e["class"]:
                color = "blue"
            elif "Image" in e["class"]:
                color = "orange"
            elif "View" in e["class"]:
                color = "purple"

            draw.rectangle([(x1, y1), (x2, y2)], outline=color, width=3)
            label = e["text"] or e["content_desc"] or e["resource_id"]
            if label:
                draw.text((x1 + 5, y1 + 5), label[:20], fill=color, font=font)
        except Exception:
            continue

    img.save(output_path)
    print(f"✅ Annotated screenshot saved as {output_path}")
    return output_path

# ----------------------- #
#  Dashboard Generator
# ----------------------- #
def generate_dashboard(image_file, csv_file):
    """Generate a simple HTML dashboard."""
    html = f"""
    <html>
    <head><title>Android UI Locator Dashboard</title></head>
    <body style="font-family:Arial;">
    <h2>📱 Android UI Locator Dashboard</h2>
    <p><b>Screenshot:</b></p>
    <img src="{image_file}" width="360"/><br><br>
    <p><b>Extracted Elements (CSV):</b></p>
    <a href="{csv_file}" download>Download CSV</a>
    </body>
    </html>
    """
    with open("dashboard.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("✅ Dashboard generated: dashboard.html")
    return "dashboard.html"

# ----------------------- #
#  Main Flow
# ----------------------- #
if __name__ == "__main__":
    try:
        check_device_connected()
        xml_path = dump_ui_hierarchy()
        screenshot = capture_screenshot()
        extracted = parse_ui_xml(xml_path)
        csv_file = save_to_csv(extracted)
        annotated = draw_bounding_boxes(screenshot, extracted)
        dashboard = generate_dashboard(annotated, csv_file)

        print("\n🎯 Extraction & visualization completed successfully!")
        print(f"📁 Files created:\n - {xml_path}\n - {csv_file}\n - {annotated}\n - {dashboard}")

    except Exception as e:
        print("❌ Error:", e)
