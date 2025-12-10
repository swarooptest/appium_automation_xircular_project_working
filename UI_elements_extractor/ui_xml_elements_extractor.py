import os
import subprocess
import xml.etree.ElementTree as ET
import pandas as pd
from datetime import datetime

# ----------------------- #
#  Utility Functions
# ----------------------- #
def run_adb_command(cmd):
    """Run an ADB command and return its output."""
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True, text=True)
    if result.returncode != 0:
        print("⚠️ ADB Error:", result.stderr.strip())
    return result.stdout.strip()

def check_device_connected():
    """Check if an Android device is connected."""
    devices = run_adb_command("adb devices")
    connected = [line for line in devices.splitlines() if "device" in line and not line.startswith("List")]
    if not connected:
        raise Exception("❌ No Android device connected. Enable USB debugging and try again.")
    print("✅ Device connected:", connected[0].split()[0])

# ----------------------- #
#  Extraction Functions
# ----------------------- #
def dump_ui_hierarchy():
    """Dump the current UI hierarchy XML from the device."""
    print("[*] Dumping UI hierarchy...")
    run_adb_command("adb shell uiautomator dump /sdcard/view.xml")
    run_adb_command("adb pull /sdcard/view.xml .")
    print("✅ UI hierarchy saved as view.xml")
    return "view.xml"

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

        # Skip completely empty nodes
        if not (data["resource_id"] or data["content_desc"] or data["text"]):
            continue

        # Choose best locator type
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

    print(f"✅ Parsed {len(elements)} meaningful UI elements.")
    return elements

def save_to_csv(elements, output_file=None):
    """Save extracted UI elements to CSV."""
    if not output_file:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"ui_elements_{timestamp}.csv"
    df = pd.DataFrame(elements)
    df.to_csv(output_file, index=False, encoding="utf-8-sig")
    print(f"✅ Saved extracted UI data to {output_file}")
    return output_file

# ----------------------- #
#  Comparison (optional)
# ----------------------- #
def compare_with_previous(csv_file, new_elements):
    """Compare new extraction with previous CSV for differences."""
    print("[*] Comparing with previous CSV...")
    old_df = pd.read_csv(csv_file)
    new_df = pd.DataFrame(new_elements)

    old_count = len(old_df)
    new_count = len(new_df)

    added = new_df[~new_df['bounds'].isin(old_df['bounds'])]
    removed = old_df[~old_df['bounds'].isin(new_df['bounds'])]

    print(f"Previous elements: {old_count}")
    print(f"New elements: {new_count}")
    print(f"Added elements: {len(added)} | Removed elements: {len(removed)}")

    if not added.empty:
        print("\n🟢 New elements detected:")
        print(added[['text', 'content_desc', 'class', 'bounds']].head())

    if not removed.empty:
        print("\n🔴 Removed elements:")
        print(removed[['text', 'content_desc', 'class', 'bounds']].head())

# ----------------------- #
#  Main Flow
# ----------------------- #
if __name__ == "__main__":
    try:
        check_device_connected()
        xml_path = dump_ui_hierarchy()
        extracted = parse_ui_xml(xml_path)
        output_csv = save_to_csv(extracted)

        # Optional: auto-compare with last CSV if available
        previous_csv = "ui_elements_previous.csv"
        if os.path.exists(previous_csv):
            compare_with_previous(previous_csv, extracted)
        else:
            print("ℹ️ No previous CSV found for comparison.")

        # Keep a copy as baseline
        os.replace(output_csv, previous_csv)
        print("📦 New extraction saved as baseline for next run.")

    except Exception as e:
        print("❌ Error:", e)
