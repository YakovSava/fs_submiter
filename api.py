import logging

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from jobber_parser import SubmitClicker

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs.log"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger("api")

app = FastAPI()


class SubmitRequest(BaseModel):
    url: str


@app.post("/submit")
async def submit_endpoint(data: SubmitRequest) -> dict[str, str]:
    clicker = SubmitClicker()

    try:
        logger.info(f"Processing submit request for URL: {data.url}")

        await clicker.start()
        success = await clicker.click_submit(data.url)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to click submit button")

        return {"status": "success", "message": "Submit button clicked successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in submit_endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if clicker.parser:
            await clicker.parser.cleanup()
            logger.info("Browser cleaned up")


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}