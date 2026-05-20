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
def dump_ui_hierarchy(screen_num):
    """Dump current UI XML from device."""
    xml_file = f"view_{screen_num}.xml"
    print(f"[*] Dumping UI hierarchy for screen {screen_num}...")
    run_adb_command("adb shell uiautomator dump /sdcard/view.xml")
    run_adb_command(f"adb pull /sdcard/view.xml {xml_file}")
    print(f"✅ UI hierarchy saved as {xml_file}")
    return xml_file

def capture_screenshot(screen_num):
    """Capture current device screen."""
    image_file = f"screen_{screen_num}.png"
    print(f"[*] Capturing screenshot for screen {screen_num}...")
    run_adb_command(f"adb exec-out screencap -p > {image_file}")
    if not os.path.exists(image_file):
        raise Exception(f"❌ Screenshot capture failed for screen {screen_num}.")
    print(f"✅ Screenshot saved as {image_file}")
    return image_file

def parse_ui_xml(xml_file, screen_num):
    """Parse UI XML file and extract locator information."""
    print(f"[*] Parsing XML for screen {screen_num}...")
    tree = ET.parse(xml_file)
    root = tree.getroot()

    elements = []
    for node in root.iter():
        if node.tag == "hierarchy":
            continue

        data = {
            "screen": screen_num,
            "resource_id": node.get("resource-id"),
            "content_desc": node.get("content-desc"),
            "text": node.get("text"),
            "class": node.get("class"),
            "bounds": node.get("bounds"),
            "clickable": node.get("clickable"),
            "focusable": node.get("focusable"),
            "enabled": node.get("enabled"),
        }

        # ✅ Determine the best locator strategy
        if data["resource_id"]:
            data["locator_type"] = "id"
            data["locator_value"] = data["resource_id"]
        elif data["content_desc"]:
            data["locator_type"] = "accessibility_id"
            data["locator_value"] = data["content_desc"]
        elif data["text"]:
            safe_text = data["text"].replace("'", "\\'")
            data["locator_type"] = "xpath"
            data["locator_value"] = f"//*[@text='{safe_text}']"
        else:
            data["locator_type"] = None
            data["locator_value"] = None

        # Skip empty entries
        if not (data["resource_id"] or data["content_desc"] or data["text"]):
            continue

        elements.append(data)

    print(f"✅ Parsed {len(elements)} elements from screen {screen_num}.")
    return elements

def save_to_csv(elements, screen_num):
    """Save extracted data to CSV."""
    output_file = f"ui_elements_screen_{screen_num}.csv"
    df = pd.DataFrame(elements)
    df.to_csv(output_file, index=False, encoding="utf-8-sig")
    print(f"✅ Saved UI data to {output_file}")
    return output_file

# ----------------------- #
#  Visual Overlay
# ----------------------- #
def draw_bounding_boxes(image_path, elements, screen_num):
    """Draw bounding boxes around UI elements on the screenshot."""
    output_path = f"screen_{screen_num}_annotated.png"
    print(f"[*] Drawing bounding boxes for screen {screen_num}...")
    img = Image.open(image_path)
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()

    for e in elements:
        if not e["bounds"]:
            continue
        try:
            b = e["bounds"].replace("[", "").replace("]", ",").split(",")
            x1, y1, x2, y2 = map(int, b[:4])

            # Color coding by type
            color = "red"
            if "Button" in str(e["class"]):
                color = "green"
            elif "EditText" in str(e["class"]):
                color = "blue"
            elif "Image" in str(e["class"]):
                color = "orange"
            elif "View" in str(e["class"]):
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
def generate_dashboard(screen_data):
    """Generate an HTML dashboard for all screens."""
    html_content = """
    <html>
    <head><title>Android Multi-Screen UI Dashboard</title></head>
    <body style="font-family:Arial;">
    <h2>📱 Android UI Extractor - Multi Screen Report</h2>
    """

    for s in screen_data:
        html_content += f"""
        <h3>Screen {s['screen']}</h3>
        <img src="{s['annotated']}" width="360"/><br>
        <a href="{s['csv']}" download>Download CSV</a><br><br>
        """

    html_content += "</body></html>"

    with open("dashboard.html", "w", encoding="utf-8") as f:
        f.write(html_content)

    print("✅ Dashboard generated: dashboard.html")
    return "dashboard.html"

# ----------------------- #
#  Main Flow
# ----------------------- #
if __name__ == "__main__":
    try:
        check_device_connected()

        all_elements = []
        screen_data = []
        screen_num = 1

        print("\n📸 Starting multi-screen extraction mode...")
        print("👉 Navigate through your app manually.")
        print("⏭️  Press ENTER after opening each new screen. Type 'q' and ENTER to quit.\n")

        while True:
            user_input = input(f"Press ENTER to capture Screen {screen_num}, or 'q' to stop: ")
            if user_input.lower() == 'q':
                break

            xml_file = dump_ui_hierarchy(screen_num)
            screenshot = capture_screenshot(screen_num)
            elements = parse_ui_xml(xml_file, screen_num)
            csv_file = save_to_csv(elements, screen_num)
            annotated = draw_bounding_boxes(screenshot, elements, screen_num)

            all_elements.extend(elements)
            screen_data.append({
                "screen": screen_num,
                "csv": csv_file,
                "annotated": annotated
            })

            screen_num += 1

        # Combine all screen data into one master CSV
        if all_elements:
            df_all = pd.DataFrame(all_elements)
            master_file = f"ui_elements_all_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            df_all.to_csv(master_file, index=False, encoding="utf-8-sig")
            print(f"\n✅ Combined CSV saved as {master_file}")

        # Generate dashboard
        generate_dashboard(screen_data)

        print("\n🎯 Multi-screen extraction completed successfully!")
        print(f"📁 Total Screens Captured: {screen_num - 1}")

    except Exception as e:
        print("❌ Error:", e)
