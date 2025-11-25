import os
import json
import random
import asyncio
import logging
import traceback
import aiofiles

from typing import Optional, Any
from datetime import datetime, timedelta
from patchright.async_api import async_playwright, Browser, Page, Playwright, BrowserContext

from plugins.config_loader import ConfigManager

config = ConfigManager("config.toml")

if config.server_mode:
    from pyvirtualdisplay import Display


class OptimizedBasePlaywrightParser:
    def __init__(
            self,
            cookie_file: str = "cookies.json",
            wait_time: int = 30,
            proxy: Optional[str] = None,
            random_behavior: bool = True,
            debug: bool = False,
            display_size: tuple = (1366, 768),
            minimal_resources: bool = True
    ):
        self.cookie_file = cookie_file
        self.wait_time = wait_time
        self.logger = logging.getLogger("BaseParser")
        self.proxy = proxy
        self.random_behavior = random_behavior
        self.debug = debug
        self.display_size = display_size
        self.minimal_resources = minimal_resources
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None
        self.context: Optional[BrowserContext] = None
        self.playwright: Optional[Playwright] = None
        self.display: Optional[Display] = None
        self._cookies_loaded = False
        self._cleanup_running = False

    async def __aenter__(self):
        await self.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.cleanup()

    async def initialize(self) -> None:
        self.logger.info("Initializing optimized Playwright")
        try:
            if config.server_mode:
                self.display = Display(
                    visible=0,
                    size=self.display_size,
                    color_depth=24,
                    backend="xvfb",
                    use_xauth=True
                )
                self.display.start()
                self.logger.info("Virtual display started successfully")

            self.playwright = await async_playwright().start()

            browser_args = [
                f'--window-size={self.display_size[0]},{self.display_size[1]}',
                '--disable-dev-shm-usage',
                '--disable-extensions',
                '--no-sandbox',
                '--disable-web-security',
                '--enable-features=NetworkServiceInProcess2',
                f'--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.{random.randint(0, 9999)}.0 Safari/537.36'
            ]

            if self.minimal_resources:
                browser_args.extend([
                    '--disable-gpu',
                    '--disable-accelerated-2d-canvas',
                    '--disable-webgl',
                    '--disable-smooth-scrolling',
                    '--disable-sync',
                    '--disable-notifications',
                ])

            launch_options = {
                'args': browser_args,
                'chromium_sandbox': False,
                'headless': False,
                'slow_mo': 50,
            }

            self.browser = await self.playwright.chromium.launch(**launch_options)

            context_options = {
                'viewport': {'width': self.display_size[0], 'height': self.display_size[1]},
                'device_scale_factor': 1,
                'java_script_enabled': True,
                'bypass_csp': True,
                'ignore_https_errors': True,
                'has_touch': True,
                'locale': 'en-US',
                'timezone_id': 'America/New_York',
                'geolocation': {'latitude': 40.7128, 'longitude': -74.0060},
                'permissions': ['geolocation'],
            }

            if self.proxy:
                context_options['proxy'] = {'server': self.proxy}

            if self.minimal_resources:
                context_options.update({
                    'service_workers': 'block',
                })

            self.context = await self.browser.new_context(**context_options)

            await self.context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => false
                });
                delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
                delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
                delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;
            """)

            self.page = await self.context.new_page()

            await self.page.evaluate("""
                window.addEventListener('error', function(event) {
                    console.error('Page error caught:', event.message);
                    event.preventDefault();
                });
            """)

            if self.minimal_resources:
                await self._setup_resource_blocking()

            await self._load_cookies()

            self.logger.info("Optimized Playwright initialized successfully")

        except Exception as e:
            self.logger.error(f"Error initializing Playwright: {traceback.format_exc()}")
            await self.cleanup()
            raise

    async def _setup_resource_blocking(self):

        async def block_resources(route):
            resource_type = route.request.resource_type
            url = route.request.url

            try:
                if resource_type in ['image', 'media', 'font'] and not any(
                        x in url for x in ['captcha', 'cloudflare', 'challenge']):
                    await route.abort()
                else:
                    await route.continue_()
            except Exception as e:
                try:
                    await route.continue_()
                except:
                    pass

        try:
            await self.page.route('**/*', block_resources)

            blocked_domains = [
                '*analytics*', '*tracking*', '*metric*', '*telemetry*',
                '*googletagmanager*', '*google-analytics*', '*facebook*',
                '*doubleclick*', '*ads*', '*adservice*'
            ]

            for domain in blocked_domains:
                await self.page.route(domain, lambda route: route.abort())
        except Exception as e:
            self.logger.error(f"Error setting up resource blocking: {str(e)}")

    async def get_element(self, selector: str, timeout: Optional[int] = None) -> Any:
        """Оптимизированное получение элемента"""
        try:
            wait_time = timeout or self.wait_time

            element = await self.page.query_selector(selector)
            if element:
                return element

            element = await self.page.wait_for_selector(
                selector,
                timeout=wait_time * 1000,
                state='attached'
            )

            return element

        except Exception:
            return None

    async def save_cookies(self) -> None:
        try:
            if not self.context:
                return

            cookies = await self.context.cookies()
            cookie_data = {
                'timestamp': datetime.now().isoformat(),
                'cookies': cookies
            }

            async with aiofiles.open(self.cookie_file, 'w') as f:
                await f.write(json.dumps(cookie_data))

            self.logger.info("Cookies saved successfully")
        except Exception as e:
            self.logger.error(f"Error saving cookies: {e}")

    async def _load_cookies(self) -> bool:
        try:
            if not os.path.exists(self.cookie_file):
                return False

            async with aiofiles.open(self.cookie_file, 'r') as f:
                content = await f.read()
                cookie_data = json.loads(content)

            saved_time = datetime.fromisoformat(cookie_data['timestamp'])
            if (datetime.now() - saved_time) > timedelta(days=7):
                return False

            await self.context.add_cookies(cookie_data['cookies'])
            self._cookies_loaded = True
            return True

        except Exception:
            return False

    async def move(self, url: str) -> bool:
        try:
            await self.page.goto(url, wait_until='domcontentloaded', timeout=30000)

            cloudflare_selectors = ['#cf-challenge-running', '.cf-browser-verification', '#challenge-form']
            for selector in cloudflare_selectors:
                cf_element = await self.get_element(selector, timeout=2)
                if cf_element:
                    self.logger.info("Cloudflare challenge detected, waiting for bypass...")
                    await asyncio.sleep(10)

                    for _ in range(3):
                        if not await self.get_element(selector, timeout=1):
                            self.logger.info("Cloudflare challenge bypassed")
                            break
                        await asyncio.sleep(3)

            await asyncio.sleep(random.uniform(2, 3))
            return True

        except Exception as e:
            self.logger.error(f"Error navigating to {url}: {str(e)}")

            try:
                if self.page and self.context:
                    await self.page.evaluate("() => document.title")
                else:
                    # Need to recreate page
                    self.logger.info("Page reference invalid, creating new page")
                    if self.context:
                        self.page = await self.context.new_page()
            except Exception:
                self.logger.info("Page crashed during navigation, recreating page")
                try:
                    if self.context:
                        self.page = await self.context.new_page()
                except Exception as e:
                    self.logger.error(f"Failed to recreate page: {str(e)}")

            return False

    async def human_type(self, element: Any, text: str) -> None:
        try:
            if not element:
                return

            try:
                await element.fill("")
            except Exception as e:
                self.logger.error(f"Error clearing field: {str(e)}")
                try:
                    await element.evaluate("el => el.value = ''")
                except:
                    pass

            if not self.random_behavior:
                await element.fill(text)
            else:
                try:
                    for i, char in enumerate(text):
                        await element.type(char)
                        if i % 5 == 0:
                            await asyncio.sleep(random.uniform(0.01, 0.03))
                except Exception:
                    await element.fill(text)

        except Exception as e:
            self.logger.error(f"Error in typing: {e}")

    async def auth( # TODO: Legacy
            self,
            main_page: str,
            login_button: str,
            login_input: str,
            login_submit: str,
            password_input: str,
            password_submit: str,
            remember_checkbox: str,
            login: str,
            password: str,
            wait_2fa: bool = True, # TODO: Legacy
            timeout_2fa: int = 300 # TODO: Legacy
    ) -> bool:
        try:
            if self._cookies_loaded:
                await self.move(main_page)
                if await self._is_authenticated():
                    return True

            await self.move(main_page)

            await asyncio.sleep(3)

            login_btn = await self.get_element(login_button, timeout=10)
            if login_btn:
                await login_btn.click()
                await asyncio.sleep(2)

            login_field = None
            for _ in range(10):
                login_field = await self.get_element(login_input, timeout=1)
                if login_field:
                    is_disabled = await login_field.get_attribute('disabled')
                    if not is_disabled:
                        break
                await asyncio.sleep(0.5)

            if not login_field:
                self.logger.error("Login field not found or still disabled")
                return False

            await asyncio.sleep(1)
            await self.human_type(login_field, login)
            await asyncio.sleep(1)

            submit_btn = None
            for _ in range(10):
                submit_btn = await self.get_element(login_submit, timeout=1)
                if submit_btn:
                    is_disabled = await submit_btn.get_attribute('disabled')
                    if not is_disabled:
                        break
                await asyncio.sleep(0.5)

            if submit_btn:
                await submit_btn.click()
                await asyncio.sleep(3)

            password_field = None
            for _ in range(10):
                password_field = await self.get_element(password_input, timeout=1)
                if password_field:
                    is_disabled = await password_field.get_attribute('disabled')
                    if not is_disabled:
                        break
                await asyncio.sleep(0.5)

            if not password_field:
                self.logger.error("Password field not found or still disabled")
                return False

            await asyncio.sleep(1)
            await self._human_type(password_field, password)
            await asyncio.sleep(1)

            checkbox = await self.get_element(remember_checkbox, timeout=2)
            if checkbox:
                await checkbox.click()
                await asyncio.sleep(0.5)

            pass_submit = None
            for _ in range(10):
                pass_submit = await self.get_element(password_submit, timeout=1)
                if pass_submit:
                    is_disabled = await pass_submit.get_attribute('disabled')
                    if not is_disabled:
                        break
                await asyncio.sleep(0.5)

            if pass_submit:
                await pass_submit.click()
                await asyncio.sleep(3)

            await self.save_cookies()

            return True

        except Exception as e:
            self.logger.error(f"Authentication error: {traceback.format_exc()}")
            return False

    async def _is_authenticated(self) -> bool: # TODO: Legacy
        try:
            auth_indicators = [
                '[data-test="profile-menu"]',
                '.up-header-profile',
                '.nav-user-avatar'
            ]

            for selector in auth_indicators:
                if await self.get_element(selector, timeout=3):
                    return True
            return False
        except:
            return False

    async def cleanup(self):
        if self._cleanup_running:
            self.logger.info("Cleanup already in progress")
            return

        self._cleanup_running = True

        try:
            tasks = []

            if self.page:
                try:
                    tasks.append(self.page.close())
                except Exception as e:
                    self.logger.error(f"Error preparing page close: {str(e)}")

            if self.context:
                try:
                    tasks.append(self.context.close())
                except Exception as e:
                    self.logger.error(f"Error preparing context close: {str(e)}")

            if self.browser:
                try:
                    tasks.append(self.browser.close())
                except Exception as e:
                    self.logger.error(f"Error preparing browser close: {str(e)}")

            if self.playwright:
                try:
                    tasks.append(self.playwright.stop())
                except Exception as e:
                    self.logger.error(f"Error preparing playwright stop: {str(e)}")

            if tasks:
                try:
                    await asyncio.gather(*tasks, return_exceptions=True)
                except Exception as e:
                    self.logger.error(f"Error during cleanup tasks: {str(e)}")

            self.page = None
            self.context = None
            self.browser = None
            self.playwright = None

            if config.server_mode and self.display:
                try:
                    self.display.stop()
                    self.logger.info("Virtual display stopped")
                except Exception as e:
                    self.logger.error(f"Error stopping virtual display: {e}")
                self.display = None

        except Exception as e:
            self.logger.error(f"Error during cleanup: {str(e)}")
        finally:
            self._cleanup_running = False