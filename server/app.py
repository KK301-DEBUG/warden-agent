import asyncio
import json
import queue
import threading
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel

from agent.config import Config
from agent.runner import run_task
from agent.trace import TraceStore

app = FastAPI(title="Autonomous Coding Agent")
CFG = Config()
STORE = TraceStore(CFG.db_path)
QUEUES: dict[str, queue.Queue] = {}
INDEX = Path(__file__).resolve().parent.parent / "web" / "index.html"


class RunRequest(BaseModel):
    task: str
    repo: str
    provider: Optional[str] = None
    model: Optional[str] = None
    max_steps: Optional[int] = None


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.post("/api/runs")
def create_run(req: RunRequest):
    run_id = uuid.uuid4().hex[:8]
    q: queue.Queue = queue.Queue()
    QUEUES[run_id] = q
    overrides = {"provider": req.provider, "model": req.model, "max_steps": req.max_steps}
    cfg = replace(CFG, **{k: v for k, v in overrides.items() if v})

    def work():
        try:
            run_task(req.task, req.repo, cfg, on_event=q.put, store=STORE, run_id=run_id)
        except Exception as e:   # docker down, bad repo, etc.
            q.put({"type": "error", "message": f"{type(e).__name__}: {e}"})
            q.put({"type": "done", "status": "error"})

    threading.Thread(target=work, daemon=True).start()
    return {"run_id": run_id}


@app.get("/api/runs")
def list_runs():
    return STORE.list_runs()


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    run = STORE.get_run(run_id)
    if not run:
        raise HTTPException(404, "run not found")
    return run


def _get(q: queue.Queue):
    try:
        return q.get(timeout=1)
    except queue.Empty:
        return None


@app.websocket("/api/runs/{run_id}/stream")
async def stream(ws: WebSocket, run_id: str):
    await ws.accept()
    q = QUEUES.get(run_id)
    if q is None:
        await ws.send_json({"type": "error", "message": "unknown or finished run"})
        await ws.close()
        return
    try:
        while True:
            ev = await asyncio.to_thread(_get, q)
            if ev is None:
                continue
            await ws.send_json(json.loads(json.dumps(ev, default=str)))
            if ev["type"] == "done":
                break
    except WebSocketDisconnect:
        pass
    finally:
        QUEUES.pop(run_id, None)
