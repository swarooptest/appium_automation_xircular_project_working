import subprocess

def run_adb_command(command):
    """Run an adb shell command and return output lines."""
    result = subprocess.run(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return result.stdout.strip().splitlines()

def check_device_connected():
    """Check if at least one device is connected."""
    lines = run_adb_command("adb devices")
    connected = [line for line in lines if "\tdevice" in line]
    if not connected:
        print("❌ No device connected. Please connect your Android device and enable USB debugging.")
        return False
    else:
        print("✅ Device connected:")
        for line in connected:
            print("   ", line)
        return True

def get_all_packages():
    """Get all packages (including system apps)."""
    lines = run_adb_command("adb shell pm list packages")
    packages = [line.replace("package:", "").strip() for line in lines if line.strip()]
    return packages

def get_main_activity(package):
    """Get the main (launchable) activity for a given package."""
    command = f"adb shell cmd package resolve-activity --brief {package}"
    result = subprocess.run(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    output = result.stdout.strip()
    if output and "/" in output:
        return output.split("/", 1)[1]
    else:
        return "N/A"

def main():
    print("\n📱 Android App Package & Main Activity Finder (All Apps)\n")

    if not check_device_connected():
        return

    print("\n🔍 Fetching all packages (system + user)...\n")
    packages = get_all_packages()

    if not packages:
        print("⚠️ No packages found.")
        return

    print(f"Total apps found: {len(packages)}\n")
    print(f"{'PACKAGE NAME':<55} | MAIN ACTIVITY")
    print("-" * 95)

    for pkg in packages:
        activity = get_main_activity(pkg)
        print(f"{pkg:<55} | {activity}")

if __name__ == "__main__":
    main()
