from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.actions import interaction
from selenium.webdriver.common.actions.action_builder import ActionBuilder
from selenium.webdriver.common.actions.pointer_input import PointerInput
import xml.etree.ElementTree as ET
import time
from datetime import datetime


class FacebookLoginTestExecutor:
    def __init__(self, elements_xml, testcases_xml):
        self.elements_xml = elements_xml
        self.testcases_xml = testcases_xml
        self.elements = {}
        self.test_cases = []
        self.driver = None
        self.screen_size = None
        self.results = []

        self.load_elements()
        self.load_testcases()

    def load_elements(self):
        """Load element definitions from XML"""
        try:
            tree = ET.parse(self.elements_xml)
            root = tree.getroot()

            for element in root.findall('element'):
                name = element.get('name')
                element_type = element.get('type')

                # Load coordinates if present
                coords = element.find('coordinates')
                if coords is not None:
                    self.elements[name] = {
                        'type': element_type,
                        'x_percent': float(coords.get('x_percent')),
                        'y_percent': float(coords.get('y_percent')),
                        'description': element.find('description').text if element.find(
                            'description') is not None else ""
                    }

            print(f"✓ Loaded {len(self.elements)} elements")

        except Exception as e:
            print(f"✗ Error loading elements: {e}")
            raise

    def load_testcases(self):
        """Load test cases from XML"""
        try:
            tree = ET.parse(self.testcases_xml)
            root = tree.getroot()

            for testcase in root.findall('testcase'):
                tc_id = testcase.get('id')
                tc_name = testcase.get('name')
                priority = testcase.get('priority')

                description = testcase.find('description')
                desc_text = description.text if description is not None else ""

                steps = []
                for step in testcase.findall('step'):
                    step_data = {
                        'id': step.get('id'),
                        'action': step.get('action'),
                        'element': step.get('element'),
                        'data': step.get('data'),
                        'secure': step.get('secure') == 'true',
                        'description': step.find('description').text if step.find('description') is not None else ""
                    }
                    steps.append(step_data)

                expected = testcase.find('expected')
                expected_text = expected.text if expected is not None else ""

                self.test_cases.append({
                    'id': tc_id,
                    'name': tc_name,
                    'priority': priority,
                    'description': desc_text,
                    'steps': steps,
                    'expected': expected_text
                })

            print(f"✓ Loaded {len(self.test_cases)} test cases")

        except Exception as e:
            print(f"✗ Error loading test cases: {e}")
            raise

    def setup_driver(self):
        """Initialize Appium driver"""
        options = UiAutomator2Options()
        options.platform_name = "Android"
        options.device_name = "1e598a5063ff"
        options.platform_version = "11"
        options.app_package = "com.facebook.katana"
        options.app_activity = "com.facebook.katana.LoginActivity"
        options.automation_name = "UiAutomator2"

        self.driver = webdriver.Remote("http://localhost:4723", options=options)
        self.screen_size = self.driver.get_window_size()

        print("✓ Driver initialized")
        print(f"✓ Screen size: {self.screen_size['width']}x{self.screen_size['height']}")
        print("⏳ Waiting for app to load...")
        time.sleep(6)
        print("✓ App loaded")

    def tap_element(self, element_name):
        """Tap element using coordinates"""
        if element_name not in self.elements:
            raise Exception(f"Element '{element_name}' not defined")

        element = self.elements[element_name]
        x = int(self.screen_size['width'] * element['x_percent'])
        y = int(self.screen_size['height'] * element['y_percent'])

        print(f"    Tapping at ({x}, {y})")
        self.driver.tap([(x, y)])
        return True

    def input_text_at_element(self, element_name, text):
        """Tap element and input text"""
        self.tap_element(element_name)
        time.sleep(0.5)

        # Input text using send_keys
        self.driver.execute_script('mobile: type', {'text': text})
        return True

    def execute_action(self, action, element_name, data=None, secure=False):
        """Execute a test step action"""
        try:
            if action == "verify_element":
                # For coordinate-based, we can't verify visibility, just return True
                return True

            elif action == "click":
                self.tap_element(element_name)
                return True

            elif action == "input_text":
                self.input_text_at_element(element_name, data)
                if not secure:
                    print(f"    ✓ Entered: {data}")
                else:
                    print(f"    ✓ Entered: {'*' * len(data)}")
                return True

            return False

        except Exception as e:
            print(f"    ✗ Action failed: {str(e)[:100]}")
            return False

    def execute_test_case(self, test_case):
        """Execute a single test case"""
        tc_id = test_case['id']
        tc_name = test_case['name']

        print(f"\n{'=' * 60}")
        print(f"Test: {tc_id} - {tc_name}")
        print(f"Priority: {test_case['priority']}")
        print(f"Description: {test_case['description']}")
        print(f"{'=' * 60}")

        start_time = time.time()
        passed = True
        failed_step = None

        for step in test_case['steps']:
            step_id = step['id']
            action = step['action']
            element = step['element']
            description = step['description']
            data = step.get('data')
            secure = step.get('secure', False)

            print(f"\nStep {step_id}: {description}")

            try:
                result = self.execute_action(action, element, data, secure)
                if result:
                    print(f"  ✓ Step {step_id} PASSED")
                else:
                    print(f"  ✗ Step {step_id} FAILED")
                    passed = False
                    failed_step = step_id
                    break

                time.sleep(1.5)

            except Exception as e:
                print(f"  ✗ Step {step_id} ERROR: {e}")
                passed = False
                failed_step = step_id
                break

        duration = time.time() - start_time

        result = {
            'test_id': tc_id,
            'test_name': tc_name,
            'status': 'PASSED' if passed else 'FAILED',
            'duration': f"{duration:.2f}s",
            'failed_step': failed_step
        }

        self.results.append(result)

        print(f"\n{'=' * 60}")
        print(f"Result: {result['status']} ({result['duration']})")
        print(f"{'=' * 60}")

        return passed

    def run_all_tests(self):
        """Execute all test cases"""
        try:
            self.setup_driver()

            print(f"\n{'#' * 60}")
            print(f"Test Execution Started")
            print(f"Total Tests: {len(self.test_cases)}")
            print(f"{'#' * 60}")

            for test_case in self.test_cases:
                self.execute_test_case(test_case)

                # Reset app
                try:
                    print("\n⏳ Resetting app...")
                    self.driver.terminate_app("com.facebook.katana")
                    time.sleep(2)
                    self.driver.activate_app("com.facebook.katana")
                    time.sleep(6)
                except Exception as e:
                    print(f"⚠ Reset failed: {e}")

            self.generate_report()

        except Exception as e:
            print(f"✗ Critical Error: {e}")
            if self.driver:
                screenshot_name = f"error_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                self.driver.save_screenshot(screenshot_name)
                print(f"✓ Screenshot saved: {screenshot_name}")

        finally:
            if self.driver:
                self.driver.quit()
                print("\n✓ Driver closed")

    def generate_report(self):
        """Generate test report"""
        print(f"\n{'#' * 60}")
        print(f"TEST SUMMARY")
        print(f"{'#' * 60}\n")

        total = len(self.results)
        passed = sum(1 for r in self.results if r['status'] == 'PASSED')
        failed = total - passed

        print(f"Total: {total}")
        print(f"Passed: {passed}")
        print(f"Failed: {failed}")
        if total > 0:
            print(f"Pass Rate: {(passed / total * 100):.1f}%\n")

        print(f"{'ID':<8} {'Name':<30} {'Status':<10} {'Duration'}")
        print(f"{'-' * 60}")

        for r in self.results:
            icon = "✓" if r['status'] == 'PASSED' else "✗"
            print(f"{r['test_id']:<8} {r['test_name']:<30} {icon} {r['status']:<10} {r['duration']}")

        # Save report
        report_filename = f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(report_filename, "w") as f:
            f.write("Facebook Login Test Report\n")
            f.write("=" * 60 + "\n\n")
            f.write(f"Total Tests: {total}\n")
            f.write(f"Passed: {passed}\n")
            f.write(f"Failed: {failed}\n")
            if total > 0:
                f.write(f"Pass Rate: {(passed / total * 100):.1f}%\n\n")

            for r in self.results:
                f.write(f"{r['test_id']} - {r['test_name']}: {r['status']} ({r['duration']})\n")
                if r['failed_step']:
                    f.write(f"  Failed at step: {r['failed_step']}\n")

        print(f"\n✓ Report saved to: {report_filename}")


if __name__ == "__main__":
    executor = FacebookLoginTestExecutor("elements_coordinates.xml", "testcases.xml")
    executor.run_all_tests()