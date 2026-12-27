from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from routers import authentication, tickets, admin, lookups
app = FastAPI(title="Helpdesk API")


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
