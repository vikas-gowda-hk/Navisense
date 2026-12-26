"""Application entry point.  Run:  uvicorn app.main:app --reload"""
import asyncio
import json
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import delete, text
from sqlalchemy.exc import SQLAlchemyError

from app import ROOT
from app.api import auth, awareness, management, travel, users
from app.api.deps import user_from_token
from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.db import session_scope
from app.core.errors import AppError
from app.models import RevokedToken
from app.services import community, gps, wildlife
from app.services.live import live_fleet
from app.services.realtime import Client, hub
from app.services.weather import record_history
from simulation.engine import simulator

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("navisense")
settings = get_settings()


def clean_up() -> None:
    """Expires old reports, deletes GPS points past the retention time and saves the weather once an hour."""
    with session_scope() as db:
        changed = wildlife.expire_old(db) + community.expire_old(db)
        gps.delete_old_positions(db)
        record_history(db)
        db.execute(delete(RevokedToken).where(RevokedToken.expires_at < utcnow()))
    if changed:
        hub.publish({"type": "changed", "what": "all"})


async def clean_up_forever() -> None:
    while True:
        try:
            await asyncio.to_thread(clean_up)
        except SQLAlchemyError:
            log.exception("Clean-up failed; trying again in a minute")
        await asyncio.sleep(60)


def remove_old_simulation() -> None:
    try:
        with session_scope() as db:
            simulator.stop(db)
    except SQLAlchemyError:
        log.error("The database is not ready. Start PostgreSQL, then run: alembic upgrade head")


@asynccontextmanager
async def lifespan(_: FastAPI):
    hub.loop = asyncio.get_running_loop()
    await asyncio.to_thread(remove_old_simulation)
    tasks = [asyncio.create_task(clean_up_forever()), asyncio.create_task(simulator.run_forever())]
    yield
    for task in tasks:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Navisense API", version="1.0.0", lifespan=lifespan, docs_url="/docs",
              description="Intelligent mobility and road safety for Karnataka. "
                          "Log in at `/api/auth/login`, then press **Authorize** and paste the token.")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
                   allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


@app.exception_handler(AppError)
async def app_error(_: Request, exc: AppError):
    return JSONResponse({"code": exc.code, "message": exc.message}, exc.status)


@app.exception_handler(RequestValidationError)
async def invalid_request(_: Request, exc: RequestValidationError):
    fields = [{"field": ".".join(str(p) for p in e["loc"][1:]), "message": e["msg"].removeprefix("Value error, ")}
              for e in exc.errors()]
    return JSONResponse({"code": "invalid_input", "message": "Check the highlighted fields.", "fields": fields}, 422)


@app.exception_handler(SQLAlchemyError)
async def database_error(_: Request, exc: SQLAlchemyError):
    log.error("Database error", exc_info=exc)
    return JSONResponse({"code": "database_error", "message": "The database did not answer. Try again in a moment."}, 503)


for router in (auth.router, users.router, travel.router, awareness.router, management.admin, management.fleet,
               management.simulation):
    app.include_router(router, prefix="/api")


@app.get("/api/health", tags=["Home"])
def health():
    with session_scope() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.websocket("/ws")
async def websocket(socket: WebSocket):
    """The first message is {"token": "..."} or {"token": null}. A token in the URL would end up in server logs."""
    await socket.accept()
    client = None
    try:
        hello = json.loads(await asyncio.wait_for(socket.receive_text(), timeout=10))
        user_id = role = None
        if hello.get("token"):
            def find_user():
                with session_scope() as db:
                    user = user_from_token(db, hello["token"])
                    return user.id, user.role_name
            user_id, role = await asyncio.to_thread(find_user)
        client = Client(socket, user_id, role)
        hub.clients.add(client)
        await socket.send_text(json.dumps({"type": "vehicles", "advice": simulator.advice,
                                           "vehicles": [v.public() for v in live_fleet.visible_to(None, None)]}))
        await socket.send_text(json.dumps({"type": "simulation", "state": simulator.state()}))
        while True:
            await socket.receive_text()  # clients only send keep-alive pings
    except AppError:
        with suppress(RuntimeError, WebSocketDisconnect):
            await socket.close(code=4401)
    except WebSocketDisconnect:
        pass  # the visitor left, so there is nothing to close
    except (TimeoutError, ValueError, AttributeError, RuntimeError):
        with suppress(RuntimeError, WebSocketDisconnect):
            await socket.close()
    finally:
        if client:
            hub.clients.discard(client)


# When the frontend has been built, the backend can serve it too: one server, one address.
DIST = ROOT / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path.startswith("api/"):
            raise AppError("not_found", "This address does not exist.", 404)
        file = (DIST / path).resolve()
        return FileResponse(file if path and file.is_file() and file.is_relative_to(DIST) else DIST / "index.html")
