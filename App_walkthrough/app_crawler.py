"""
Android App Crawler with AI-Powered Element Detection
Automatically walks through an app, extracts UI elements, and generates locators
"""

from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import xml.etree.ElementTree as ET
import json
import hashlib
import time
import os
from typing import List, Dict, Set
from collections import deque

class AppCrawler:
    def __init__(self, appium_server='http://localhost:4723', ai_analyzer=None, stay_in_app=True):
        self.appium_server = appium_server
        self.driver = None
        self.visited_screens = set()  # Track visited screens by hash
        self.screen_data = []  # Store all screen information
        self.navigation_queue = deque()  # BFS queue for navigation
        self.ai_analyzer = ai_analyzer
        self.stay_in_app = stay_in_app  # Prevent leaving the target app
        self.target_package = None  # Will be set during setup

    def setup_driver(self, app_package, app_activity, device_name='1e598a5063ff', platform_version='11'):
        """Initialize Appium driver"""
        from appium.options.android import UiAutomator2Options

        options = UiAutomator2Options()
        options.platform_name = "Android"
        options.device_name = device_name
        options.platform_version = platform_version
        options.app_package = app_package
        options.app_activity = app_activity
        options.automation_name = "UiAutomator2"
        options.new_command_timeout = 300
        options.no_reset = True

        self.driver = webdriver.Remote(self.appium_server, options=options)
        time.sleep(3)  # Wait for app to load
        self.target_package = app_package  # Store target package
        print(f"✓ Connected to app: {app_package}")
        print(f"✓ Device: {device_name}")

    def get_screen_hash(self, page_source: str) -> str:
        """Generate unique hash for screen to detect if already visited"""
        # Remove dynamic attributes for better matching
        cleaned = page_source
        for attr in ['bounds=', 'index=']:
            # Simplify by removing position-based attributes
            pass
        return hashlib.md5(page_source.encode()).hexdigest()

    def extract_elements_from_xml(self, page_source: str) -> List[Dict]:
        """Parse XML page source and extract all UI elements with locators"""
        root = ET.fromstring(page_source)
        elements = []

        def traverse(node, xpath_prefix="", parent=None, node_index=0):
            """Recursively traverse XML tree"""
            tag = node.tag

            # Build XPath with index
            current_xpath = f"{xpath_prefix}/{tag}[{node_index + 1}]"

            # Extract attributes
            element_info = {
                'class': node.get('class', ''),
                'resource_id': node.get('resource-id', ''),
                'content_desc': node.get('content-desc', ''),
                'text': node.get('text', ''),
                'clickable': node.get('clickable', 'false'),
                'enabled': node.get('enabled', 'true'),
                'checkable': node.get('checkable', 'false'),
                'bounds': node.get('bounds', ''),
                'xpath_indexed': current_xpath,
                'package': node.get('package', '')
            }

            # Generate alternative XPaths
            element_info['xpath_alternatives'] = self._generate_xpath_alternatives(element_info)

            # Only add interactive or meaningful elements
            if self._is_meaningful_element(element_info):
                elements.append(element_info)

            # Traverse children with proper indexing
            for idx, child in enumerate(node):
                traverse(child, current_xpath, node, idx)

        traverse(root, "", None, 0)
        return elements

    def _generate_xpath_alternatives(self, element: Dict) -> List[str]:
        """Generate multiple XPath strategies for robustness"""
        xpaths = []
        class_name = element['class'].split('.')[-1] if element['class'] else ''

        # By resource-id
        if element['resource_id']:
            xpaths.append(f"//*[@resource-id='{element['resource_id']}']")

        # By text
        if element['text']:
            xpaths.append(f"//{class_name}[@text='{element['text']}']")
            xpaths.append(f"//*[@text='{element['text']}']")

        # By content-desc
        if element['content_desc']:
            xpaths.append(f"//*[@content-desc='{element['content_desc']}']")

        # By class and text combination
        if class_name and element['text']:
            xpaths.append(f"//{class_name}[@text='{element['text']}' and @clickable='true']")

        return xpaths

    def _is_meaningful_element(self, element: Dict) -> bool:
        """Filter out non-interactive or redundant elements"""
        # Include if clickable
        if element['clickable'] == 'true':
            return True

        # Include if has text or content description
        if element['text'] or element['content_desc']:
            return True

        # Include input fields
        if 'EditText' in element['class']:
            return True

        # Include if has resource-id (likely important)
        if element['resource_id']:
            return True

        return False

    def get_current_screen_info(self) -> Dict:
        """Extract complete information about current screen"""
        # Check if we're still in the target app
        current_package = self.driver.current_package

        if self.stay_in_app and self.target_package and current_package != self.target_package:
            print(f"   ⚠️  Left target app! Current: {current_package}, Expected: {self.target_package}")
            return None

        page_source = self.driver.page_source
        screen_hash = self.get_screen_hash(page_source)

        # Get current activity
        current_activity = self.driver.current_activity

        # Take screenshot
        screenshot_path = f"screenshots/screen_{screen_hash[:8]}.png"
        try:
            self.driver.save_screenshot(screenshot_path)
        except:
            screenshot_path = None

        # Extract elements
        elements = self.extract_elements_from_xml(page_source)

        # Get clickable elements for navigation
        clickable_elements = [e for e in elements if e['clickable'] == 'true']

        screen_info = {
            'screen_hash': screen_hash,
            'activity': current_activity,
            'timestamp': time.time(),
            'screenshot': screenshot_path,
            'page_source': page_source,
            'total_elements': len(elements),
            'clickable_elements_count': len(clickable_elements),
            'elements': elements,
            'clickable_elements': clickable_elements
        }

        return screen_info

    def analyze_with_ai(self, screen_info: Dict) -> Dict:
        """Send screen data to AI for intelligent analysis"""
        if not self.ai_analyzer:
            return screen_info

        # Prepare data for AI (limit to important elements)
        ai_input = {
            'activity': screen_info['activity'],
            'elements': screen_info['elements'][:50],  # Limit for token efficiency
        }

        prompt = f"""
Analyze this Android app screen and provide:
1. Screen purpose/functionality (e.g., "Login Screen", "Product List", "Settings")
2. Key UI elements with best locator strategy
3. Suggested test scenarios for this screen
4. Priority of elements (which are most important to test)

Screen Data:
{json.dumps(ai_input, indent=2)}

Return JSON format:
{{
    "screen_name": "descriptive name",
    "screen_purpose": "what this screen does",
    "key_elements": [
        {{
            "element_description": "Login button",
            "best_locator_type": "id|accessibility_id|xpath",
            "best_locator_value": "the actual locator",
            "fallback_locators": ["list of alternatives"],
            "test_priority": "high|medium|low"
        }}
    ],
    "suggested_tests": ["test scenario 1", "test scenario 2"],
    "user_flows": ["flow 1", "flow 2"]
}}
"""

        try:
            ai_response = self.ai_analyzer.analyze(prompt)
            screen_info['ai_analysis'] = ai_response
        except Exception as e:
            print(f"AI analysis failed: {e}")
            screen_info['ai_analysis'] = None

        return screen_info

    def crawl_app(self, max_screens=20, depth_limit=5):
        """
        Perform BFS crawl through the app
        Visits screens and clicks on elements to discover new screens
        """
        print(f"\n{'='*60}")
        print(f"🚀 Starting App Crawl")
        print(f"{'='*60}\n")

        screens_discovered = 0
        current_depth = 0

        # Start with initial screen
        initial_screen = self.get_current_screen_info()
        initial_screen = self.analyze_with_ai(initial_screen)

        self.visited_screens.add(initial_screen['screen_hash'])
        self.screen_data.append(initial_screen)
        screens_discovered += 1

        print(f"📱 Screen 1: {initial_screen['activity']}")
        print(f"   Elements: {initial_screen['total_elements']} ({initial_screen['clickable_elements_count']} clickable)")

        # Add clickable elements to navigation queue
        for elem in initial_screen['clickable_elements'][:10]:  # Limit initial clicks
            self.navigation_queue.append({
                'element': elem,
                'depth': 0,
                'parent_screen': initial_screen['screen_hash']
            })

        # BFS traversal
        while self.navigation_queue and screens_discovered < max_screens:
            if not self.navigation_queue:
                break

            nav_item = self.navigation_queue.popleft()

            if nav_item['depth'] >= depth_limit:
                continue

            element = nav_item['element']

            try:
                # Try to find and click the element
                clicked = self._click_element(element)

                if not clicked:
                    continue

                time.sleep(2)  # Wait for navigation/animation

                # Check if we're on a new screen
                new_screen = self.get_current_screen_info()

                # If left the app, go back and skip
                if new_screen is None:
                    print(f"   ↩️  Returning to app...")
                    self.driver.back()
                    time.sleep(1)
                    continue

                if new_screen['screen_hash'] not in self.visited_screens:
                    screens_discovered += 1
                    new_screen = self.analyze_with_ai(new_screen)

                    self.visited_screens.add(new_screen['screen_hash'])
                    self.screen_data.append(new_screen)

                    print(f"\n📱 Screen {screens_discovered}: {new_screen['activity']}")
                    print(f"   Elements: {new_screen['total_elements']} ({new_screen['clickable_elements_count']} clickable)")

                    # Add new clickable elements to queue
                    for elem in new_screen['clickable_elements'][:5]:
                        self.navigation_queue.append({
                            'element': elem,
                            'depth': nav_item['depth'] + 1,
                            'parent_screen': new_screen['screen_hash']
                        })

                # Navigate back
                self.driver.back()
                time.sleep(1)

            except Exception as e:
                print(f"   ⚠️  Error navigating: {str(e)[:50]}")
                continue

        print(f"\n{'='*60}")
        print(f"✓ Crawl Complete!")
        print(f"  Total screens discovered: {screens_discovered}")
        print(f"  Total elements extracted: {sum(s['total_elements'] for s in self.screen_data)}")
        print(f"{'='*60}\n")

    def _click_element(self, element: Dict) -> bool:
        """Try multiple strategies to click an element"""
        # Try resource-id first
        if element['resource_id']:
            try:
                elem = self.driver.find_element(AppiumBy.ID, element['resource_id'])
                elem.click()
                return True
            except:
                pass

        # Try accessibility id
        if element['content_desc']:
            try:
                elem = self.driver.find_element(AppiumBy.ACCESSIBILITY_ID, element['content_desc'])
                elem.click()
                return True
            except:
                pass

        # Try XPath alternatives
        for xpath in element.get('xpath_alternatives', [])[:3]:
            try:
                elem = self.driver.find_element(AppiumBy.XPATH, xpath)
                elem.click()
                return True
            except:
                pass

        return False

    def export_results(self, output_file='app_crawl_results.json'):
        """Export all collected data to JSON"""
        # Prepare export data (remove page_source to reduce size)
        export_data = {
            'crawl_summary': {
                'total_screens': len(self.screen_data),
                'total_unique_screens': len(self.visited_screens),
                'crawl_timestamp': time.time()
            },
            'screens': []
        }

        for screen in self.screen_data:
            screen_export = screen.copy()
            # Remove large page_source field
            screen_export.pop('page_source', None)
            export_data['screens'].append(screen_export)

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)

        print(f"✓ Results exported to {output_file}")
        return export_data

    def generate_locator_library(self, output_file='locator_library.py'):
        """Generate a Python file with all locators for reuse"""
        content = ['"""', 'Auto-generated Locator Library', '"""', '', 'class Locators:']

        for idx, screen in enumerate(self.screen_data):
            screen_name = screen.get('activity', 'Unknown').split('.')[-1]
            content.append(f'\n    class {screen_name}:')
            content.append(f'        """Screen: {screen["activity"]}"""')

            for elem_idx, elem in enumerate(screen['elements'][:20]):  # Limit elements
                if elem['resource_id']:
                    var_name = elem['resource_id'].split('/')[-1].replace('.', '_').upper()
                    content.append(f'        {var_name} = "{elem["resource_id"]}"')

        with open(output_file, 'w') as f:
            f.write('\n'.join(content))

        print(f"✓ Locator library generated: {output_file}")

    def cleanup(self):
        """Close driver"""
        if self.driver:
            self.driver.quit()


# Usage Example - Google Calculator on Physical Device
if __name__ == "__main__":
    import os

    # Create screenshots directory
    os.makedirs('screenshots', exist_ok=True)

    # Initialize crawler with stay_in_app=True to prevent leaving Calculator
    crawler = AppCrawler(appium_server='http://localhost:4723', stay_in_app=True)

    try:
        # Connect to Google Calculator on your physical device
        crawler.setup_driver(
            app_package='com.google.android.calculator',
            app_activity='com.android.calculator2.Calculator',
            device_name='1e598a5063ff',  # Your physical device ID
            platform_version='11'
        )

        print("\n📱 Starting to crawl Google Calculator...")
        print("The crawler will:")
        print("  1. Extract all UI elements from each screen")
        print("  2. Click on buttons to discover different states")
        print("  3. Capture screenshots")
        print("  4. Generate locators (ID, XPath, Accessibility)")

        # Crawl the app
        crawler.crawl_app(max_screens=10, depth_limit=3)

        # Export results
        results = crawler.export_results('calculator_elements.json')

        # Generate locator library
        crawler.generate_locator_library('calculator_locators.py')

        print("\n✅ Done! Check the output files:")
        print("   📄 calculator_elements.json - Complete element data")
        print("   📄 calculator_locators.py - Ready-to-use locators")
        print("   📁 screenshots/ - Screen captures")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        crawler.cleanup()