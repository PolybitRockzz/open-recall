import threading
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, Response
import uvicorn

app = FastAPI()

@app.get("/", response_class=HTMLResponse)
def root():
    return HTMLResponse(content="", status_code=200)


def _run(host: str = "127.0.0.1", port: int = 8000):
    uvicorn.run(app, host=host, port=port, log_level="info")


def start_server_in_thread(host: str = "127.0.0.1", port: int = 8000, daemon: bool = True) -> threading.Thread:
    """Start the FastAPI server using uvicorn in a background thread."""
    t = threading.Thread(target=_run, args=(host, port), daemon=daemon)
    t.start()
    return t
