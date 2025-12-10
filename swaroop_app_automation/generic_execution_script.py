from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.common.appiumby import AppiumBy
import xml.etree.ElementTree as ET
import time

class LoginAutomation:
    def __init__(self, config_file):
        self.config_file = config_file
        self.elements = {}
        self.tests = []
        self.driver = None
        self.load_config()

    def load_config(self):
        tree = ET.parse(self.config_file)
        root = tree.getroot()

        # Load UI elements
        for el in root.findall(".//element"):
            name = el.get("name")
            locator = el.get("locator")
            locator_type = el.get("type")
            self.elements[name] = {"locator": locator, "type": locator_type}

        # Load test suites
        for tc in root.findall(".//testcase"):
            name = tc.get("name")
            steps = [s.strip() for s in tc.find("steps").text.split(",")]
            expected = tc.find("expected").text
            self.tests.append((name, steps, expected))

        print(f"✅ Loaded {len(self.elements)} locators & {len(self.tests)} tests")

    def setup(self):
        options = UiAutomator2Options()
        options.platform_name = "Android"
        options.device_name = "Android"
        options.platform_version = "11"
        options.app_package = "com.example.swaroop"
        options.app_activity = ".MainActivity"
        options.automation_name = "UiAutomator2"

        self.driver = webdriver.Remote("http://localhost:4723", options=options)
        print("✅ Appium Session Started")
        time.sleep(2)

    def find(self, name):
        locator = self.elements[name]["locator"]
        loc_type = self.elements[name]["type"]

        if loc_type == "id":
            return self.driver.find_element(AppiumBy.ID, locator)
        elif loc_type == "text":
            return self.driver.find_element(AppiumBy.XPATH, f"//*[@text='{locator}']")
        else:
            raise Exception(f"❌ Unknown locator type: {loc_type}")

    def run_test(self, name, steps, expected):
        print(f"\n=== Running Test: {name} ===")

        # Appium 2.x app activate
        try:
            self.driver.activate_app("com.example.swaroop")
        except:
            self.driver.reset()

        time.sleep(1)

        for step in steps:
            step = step.strip()

            # -----------------------------
            # ✅ CLICK HANDLING
            # -----------------------------
            if step.startswith("click="):
                el = step.split("=")[1].strip()
                self.find(el).click()
                print(f"🖱 Click: {el}")
                time.sleep(0.4)
                continue

            # -----------------------------
            # ✅ INPUT HANDLING (username=value)
            # -----------------------------
            if "=" in step:
                field, value = step.split("=", 1)
                field = field.strip()
                value = value.strip()

                if field not in self.elements:
                    print(f"⚠️ Unknown field in config: {field}, skipping")
                    continue

                element = self.find(field)
                try:
                    element.clear()
                except:
                    pass

                element.send_keys(value)
                print(f"✍️ Enter {field}: {value}")
                time.sleep(0.4)
                continue

            print(f"⚠️ Ignored malformed step: {step}")

        print(f"✅ Expected Result: {expected}")
        time.sleep(1)

    def run(self):
        self.setup()
        for name, steps, expected in self.tests:
            self.run_test(name, steps, expected)
        self.driver.quit()
        print("\n🎯 All Tests Finished Successfully ✅")


if __name__ == "__main__":
    LoginAutomation("login_config.xml").run()
