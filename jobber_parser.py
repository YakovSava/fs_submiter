import asyncio
import logging
import traceback

from plugins.base_parser import OptimizedBasePlaywrightParser


class SubmitClicker:
    def __init__(self) -> None:
        self.parser: OptimizedBasePlaywrightParser | None = None
        self.logger = logging.getLogger("SubmitClicker")

    async def click_submit(self, url: str) -> bool:
        try:
            self.logger.info(f"Navigating to {url}")

            await self.parser.move(url)
            await asyncio.sleep(2)

            submit_button = await self.parser.get_element('input[id="FSsubmit"]')

            if not submit_button:
                self.logger.error("Submit button not found")
                return False

            await submit_button.click()
            self.logger.info("Submit button clicked successfully")
            await asyncio.sleep(2)

            return True

        except Exception as e:
            self.logger.error(f"Error clicking submit: {str(e)}")
            self.logger.error(traceback.format_exc())
            return False

    async def start(self) -> bool:
        try:
            self.logger.info("Starting browser automation")

            self.parser = OptimizedBasePlaywrightParser(
                cookie_file="submit_cookies.json",
                wait_time=5,
                random_behavior=False,
                debug=True,
                minimal_resources=True
            )

            await self.parser.initialize()
            return True

        except Exception as e:
            self.logger.error(f"Error in start method: {str(e)}")
            self.logger.error(traceback.format_exc())
            if self.parser:
                await self.parser.cleanup()
            return False