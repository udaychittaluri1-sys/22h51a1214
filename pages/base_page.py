import time
import allure
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    StaleElementReferenceException,
    ElementClickInterceptedException,
)

from utils.logger import get_logger
from utils.helpers import capture_screenshot, ai_analyze_failure
from utils.config_reader import get_browser_config

logger = get_logger(__name__)


class BasePage:

    def __init__(self, driver):
        self.driver = driver
        self.browser_config = get_browser_config()
        self.timeout = self.browser_config.get("explicit_wait", 15)
        self.wait = WebDriverWait(
            driver,
            self.timeout,
            ignored_exceptions=[
                StaleElementReferenceException,
                NoSuchElementException,
            ],
        )

    @allure.step("Finding element: {locator}")
    def find_element(self, locator, timeout=None):
        wait_time = timeout or self.timeout
        try:
            element = WebDriverWait(self.driver, wait_time).until(
                EC.presence_of_element_located(locator)
            )
            logger.debug(f"Element found: {locator}")
            return element
        except TimeoutException:
            logger.error(f"Element NOT found within {wait_time}s: {locator}")
            healed = self._self_heal_locator(locator)
            if healed:
                return healed
            capture_screenshot(self.driver, f"element_not_found_{locator[1][:20]}")
            raise

    @allure.step("Finding elements: {locator}")
    def find_elements(self, locator, timeout=None):
        wait_time = timeout or self.timeout
        try:
            WebDriverWait(self.driver, wait_time).until(
                EC.presence_of_element_located(locator)
            )
            elements = self.driver.find_elements(*locator)
            logger.debug(f"Found {len(elements)} elements: {locator}")
            return elements
        except TimeoutException:
            logger.warning(f"No elements found for: {locator}")
            return []

    @allure.step("Clicking element: {locator}")
    def click(self, locator, timeout=None):
        wait_time = timeout or self.timeout
        max_retries = 3

        for attempt in range(max_retries):
            try:
                element = WebDriverWait(self.driver, wait_time).until(
                    EC.element_to_be_clickable(locator)
                )
                element.click()
                logger.info(f"Clicked element: {locator}")
                return
            except ElementClickInterceptedException:
                logger.warning(
                    f"Click intercepted on attempt {attempt + 1}, "
                    f"trying JavaScript click..."
                )
                try:
                    element = self.driver.find_element(*locator)
                    self.driver.execute_script("arguments[0].click();", element)
                    logger.info(f"JS-clicked element: {locator}")
                    return
                except Exception:
                    time.sleep(0.5)
            except TimeoutException:
                logger.error(f"Element not clickable: {locator}")
                capture_screenshot(self.driver, "click_failed")
                raise

    @allure.step("Typing '{text}' into element: {locator}")
    def type_text(self, locator, text, clear_first=True):
        element = self.find_element(locator)
        if clear_first:
            element.clear()
            element.send_keys(Keys.CONTROL, "a")
            element.send_keys(Keys.DELETE)
        element.send_keys(text)
        logger.info(f"Typed text into: {locator}")

    @allure.step("Getting text from element: {locator}")
    def get_text(self, locator):
        element = self.find_element(locator)
        text = element.text
        logger.debug(f"Got text '{text}' from: {locator}")
        return text

    @allure.step("Getting attribute '{attribute}' from element: {locator}")
    def get_attribute(self, locator, attribute):
        element = self.find_element(locator)
        return element.get_attribute(attribute)

    @allure.step("Waiting for element to be visible: {locator}")
    def wait_for_element_visible(self, locator, timeout=None):
        wait_time = timeout or self.timeout
        try:
            element = WebDriverWait(self.driver, wait_time).until(
                EC.visibility_of_element_located(locator)
            )
            logger.debug(f"Element is visible: {locator}")
            return element
        except TimeoutException:
            logger.error(f"Element not visible within {wait_time}s: {locator}")
            capture_screenshot(self.driver, "element_not_visible")
            raise

    @allure.step("Waiting for element to disappear: {locator}")
    def wait_for_element_invisible(self, locator, timeout=None):
        wait_time = timeout or self.timeout
        try:
            WebDriverWait(self.driver, wait_time).until(
                EC.invisibility_of_element_located(locator)
            )
            logger.info(f"Element disappeared: {locator}")
            return True
        except TimeoutException:
            logger.warning(f"Element still visible after {wait_time}s: {locator}")
            return False

    def wait_for_url_contains(self, url_part, timeout=None):
        wait_time = timeout or self.timeout
        WebDriverWait(self.driver, wait_time).until(
            EC.url_contains(url_part)
        )
        logger.info(f"URL contains: {url_part}")

    @allure.step("Navigating to: {url}")
    def navigate_to(self, url):
        self.driver.get(url)
        logger.info(f"Navigated to: {url}")

    def get_current_url(self):
        return self.driver.current_url

    def get_page_title(self):
        return self.driver.title

    def refresh_page(self):
        self.driver.refresh()
        logger.info("Page refreshed")

    def execute_script(self, script, *args):
        return self.driver.execute_script(script, *args)

    def scroll_to_element(self, locator):
        element = self.find_element(locator)
        self.driver.execute_script(
            "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});",
            element,
        )
        logger.debug(f"Scrolled to element: {locator}")

    def is_element_present(self, locator, timeout=5):
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located(locator)
            )
            return True
        except TimeoutException:
            return False

    def is_element_visible(self, locator, timeout=5):
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.visibility_of_element_located(locator)
            )
            return True
        except TimeoutException:
            return False

    def _self_heal_locator(self, original_locator):
        by, value = original_locator
        logger.warning(f"Self-healing: Attempting alternative locators for: {value}")

        healing_strategies = []

        if by == By.ID:
            healing_strategies.append(
                (By.XPATH, f"//*[contains(@id, '{value}')]")
            )
            healing_strategies.append(
                (By.CSS_SELECTOR, f"[id*='{value}']")
            )
        elif by == By.CSS_SELECTOR:
            if "data-testid" in value:
                testid = value.split("data-testid=")[1].strip("\"']")
                healing_strategies.append(
                    (By.XPATH, f"//*[contains(@data-testid, '{testid}')]")
                )
        elif by == By.NAME:
            healing_strategies.append(
                (By.XPATH, f"//*[contains(@name, '{value}')]")
            )

        for strategy in healing_strategies:
            try:
                element = WebDriverWait(self.driver, 3).until(
                    EC.presence_of_element_located(strategy)
                )
                logger.info(f"Self-healed! Found element with: {strategy}")
                allure.attach(
                    f"Original: {original_locator}\nHealed: {strategy}",
                    name="Self-Healing Locator",
                    attachment_type=allure.attachment_type.TEXT,
                )
                return element
            except TimeoutException:
                continue

        logger.error(f"Self-healing FAILED for: {original_locator}")
        return None

    def get_page_load_time(self):
        load_time = self.driver.execute_script(
            "return (window.performance.timing.loadEventEnd - "
            "window.performance.timing.navigationStart) / 1000;"
        )
        logger.info(f"Page load time: {load_time:.2f} seconds")
        return load_time
