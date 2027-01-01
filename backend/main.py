from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from routers import authentication, tickets, admin, lookups
from contextlib import asynccontextmanager
import logging
from classifier import classify_ticket
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        classify_ticket(
            "Startup check",
            "Classifier warm-up request."
        )
        logger.info("Classification model loaded successfully")
    except Exception:
        logger.exception("Classification model warm-up failed")

    yield

app = FastAPI(title="Helpdesk API", lifespan=lifespan)


@app.get("/app")
def frontend():
    html_path = Path(__file__).resolve().parent / "static" / "index.html"
    return FileResponse(html_path)

@app.get("/")
def home():
    return {"message": "Helpdesk API is running"}

@app.get("/health")
def health():
    return {"status": "ok"}

# register API routes
app.include_router(authentication.router)
app.include_router(tickets.router)
app.include_router(admin.router)
app.include_router(lookups.router)
