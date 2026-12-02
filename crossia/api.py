"""HTTP entry point for the Crossia workbench."""

from contextlib import asynccontextmanager, closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import secrets
import sqlite3
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .scheduler import SchedulingError, schedule, scheduler_config
from .science import catalog, run_experiment


ROOT = Path(__file__).resolve().parent.parent


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["directed", "random"] = "directed"
    theory_id: str | None = Field(default=None, min_length=1, max_length=100)
    problem_id: str | None = Field(default=None, min_length=1, max_length=100)
    parent_id: None = None
    seed: int | None = Field(default=None, strict=True, ge=0, le=2**32 - 1)


def create_app(db_path: str | Path | None = None, dist_dir: str | Path | None = None) -> FastAPI:
    database = Path(db_path or os.getenv("CROSSIA_DB_PATH") or ROOT / "data" / "crossia.sqlite3")
    dist = Path(dist_dir or ROOT / "frontend" / "dist").resolve()

    @asynccontextmanager
    async def lifespan(app):
        database.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(database, timeout=10)) as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS runs "
                "(id TEXT PRIMARY KEY, created_at TEXT NOT NULL, record TEXT NOT NULL)"
            )
            connection.commit()
        yield

    app = FastAPI(title="Crossia", lifespan=lifespan)

    @app.exception_handler(sqlite3.OperationalError)
    async def storage_unavailable(request, error):
        return JSONResponse(status_code=503, content={"detail": "实验档案暂时无法访问，请稍后重试。"})

    @app.get("/api/catalog")
    def get_catalog():
        key, model = scheduler_config()
        return {
            **catalog(), "scheduler": "gpt" if key else "local",
            "scheduler_model": model if key else None, "modes": ["directed", "random"],
        }

    @app.get("/api/runs")
    def list_runs():
        with closing(sqlite3.connect(database, timeout=10)) as connection:
            cursor = connection.execute("SELECT record FROM runs ORDER BY created_at DESC, rowid DESC")
            return {"runs": [json.loads(record) for (record,) in cursor]}

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str):
        with closing(sqlite3.connect(database, timeout=10)) as connection:
            row = connection.execute("SELECT record FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "找不到这份实验记录。")
        return json.loads(row[0])

    @app.post("/api/runs", status_code=201)
    def create_run(request: RunRequest):
        seed = request.seed if request.seed is not None else secrets.randbits(32)
        theory_id, problem_id = request.theory_id, request.problem_id
        if request.mode == "directed" and theory_id is None and problem_id is None:
            theory_id, problem_id = "diffusion", "load-balancing"
        try:
            pair, scheduler, model, note = schedule(catalog(), request.mode, theory_id, problem_id, seed)
            result = run_experiment(pair["theory_id"], pair["problem_id"], seed)
        except SchedulingError as exc:
            raise HTTPException(502, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        record = {
            "id": str(uuid4()), "created_at": datetime.now(timezone.utc).isoformat(),
            "mode": request.mode, "theory_id": pair["theory_id"], "problem_id": pair["problem_id"],
            "parent_id": None, "seed": seed, "scheduler": scheduler,
            "scheduler_model": model, "scheduler_note": note, "result": result,
            "environment": {
                "python": platform.python_version(),
                "implementation": platform.python_implementation(),
            },
        }
        with closing(sqlite3.connect(database, timeout=10)) as connection:
            with connection:
                connection.execute(
                    "INSERT INTO runs (id, created_at, record) VALUES (?, ?, ?)",
                    (record["id"], record["created_at"], json.dumps(record, ensure_ascii=False, allow_nan=False)),
                )
        return record

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path.split("/", 1)[0] == "api":
            raise HTTPException(404)
        asset = (dist / path).resolve()
        if not asset.is_relative_to(dist):
            raise HTTPException(404)
        if asset.is_file():
            return FileResponse(asset)
        if asset.suffix or path.startswith("assets/"):
            raise HTTPException(404)
        index = dist / "index.html"
        if not index.is_file():
            raise HTTPException(503, "请先构建 frontend 前端，或通过前端开发服务器打开工作台。")
        return FileResponse(index)

    return app


app = create_app()
