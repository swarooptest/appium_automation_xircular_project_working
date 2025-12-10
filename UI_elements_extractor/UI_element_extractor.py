import os
import subprocess
import xml.etree.ElementTree as ET
import pandas as pd
from datetime import datetime

def run_adb_command(cmd):
    """Run ADB shell command and return output"""
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=True, text=True)
    if result.returncode != 0:
        print("Error:", result.stderr)
    return result.stdout.strip()

def dump_ui_xml():
    """Dump the current UI hierarchy to /sdcard and pull it"""
    print("[*] Dumping current UI hierarchy...")
    run_adb_command("adb shell uiautomator dump /sdcard/view.xml")
    run_adb_command("adb pull /sdcard/view.xml .")
    return "view.xml"

def parse_ui_xml(xml_file):
    """Parse XML and extract element attributes"""
    elements_data = []
    tree = ET.parse(xml_file)
    root = tree.getroot()

    for node in root.iter("node"):
        data = {
            "resource_id": node.get("resource-id"),
            "content_desc": node.get("content-desc"),
            "text": node.get("text"),
            "class": node.get("class"),
            "bounds": node.get("bounds")
        }
        elements_data.append(data)
    return elements_data

def save_to_csv(elements):
    """Save extracted data to a CSV file"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"ui_elements_{timestamp}.csv"
    df = pd.DataFrame(elements)
    df.to_csv(output_file, index=False, encoding="utf-8-sig")
    print(f"✅ Saved {len(elements)} elements to {output_file}")

def main():
    print("[*] Checking for connected devices...")
    devices = run_adb_command("adb devices")
    if "device" not in devices.splitlines()[-1]:
        print("❌ No device connected. Please connect an Android device with USB debugging enabled.")
        return

    xml_file = dump_ui_xml()
    elements = parse_ui_xml(xml_file)
    save_to_csv(elements)

if __name__ == "__main__":
    main()
