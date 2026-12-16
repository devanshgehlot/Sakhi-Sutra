import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from sqlalchemy import inspect, text

from app.config import settings
from app.database import Base, engine
from app import models  # noqa: F401 - registers SQLAlchemy models
from app.routers import agent_tools, api, voice, voice_agent


class RedactQueryStringFromAccessLog(logging.Filter):
    """Keep request diagnostics without writing query values such as member IDs."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.name == "uvicorn.access" and isinstance(record.args, tuple) and len(record.args) >= 3:
            args = list(record.args)
            request_target = args[2]
            if isinstance(request_target, str):
                args[2] = request_target.split("?", 1)[0]
                record.args = tuple(args)
        return True


logging.getLogger("uvicorn.access").addFilter(RedactQueryStringFromAccessLog())

Base.metadata.create_all(bind=engine)
with engine.begin() as connection:
    columns = {column["name"] for column in inspect(engine).get_columns("buyer_order_requests")}
    if "intake_token_hash" not in columns:
        connection.execute(text("ALTER TABLE buyer_order_requests ADD COLUMN intake_token_hash VARCHAR(64)"))
    if "buyer_message" not in columns:
        connection.execute(text("ALTER TABLE buyer_order_requests ADD COLUMN buyer_message TEXT"))
    if "buyer_counter_offer" not in columns:
        connection.execute(text("ALTER TABLE buyer_order_requests ADD COLUMN buyer_counter_offer INTEGER"))
    connection.execute(text("CREATE INDEX IF NOT EXISTS ix_buyer_order_requests_intake_token_hash ON buyer_order_requests (intake_token_hash)"))

app = FastAPI(title="Sakhi Sutra API", version="0.1.0",
              description="SHG Order Copilot backend. Prototype routes marked stub return contract-shaped demo data.")
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(api.router)
app.include_router(voice.router)
app.include_router(voice_agent.router)
app.include_router(agent_tools.router)


@app.get("/health", tags=["system"])
def health():
    return {"ok": True, "service": "sakhi-sutra-api", "version": app.version}


@app.get("/openapi/voice.json", include_in_schema=False)
def voice_openapi():
    spec = get_openapi(title="Sakhi Sutra Voice Tools", version=app.version,
                       routes=voice.router.routes)
    spec["servers"] = [{"url": settings.public_base_url.rstrip("/") + "/voice"}]
    spec["paths"] = {path.removeprefix("/voice"): value for path, value in spec["paths"].items()}
    # Keep the static service key as OpenAPI auth. Publish the short-lived
    # member session as an operation header parameter so tool callers can pass
    # it dynamically from verify_member's response.
    session_parameter = {
        "name": "X-Voice-Session",
        "in": "header",
        "required": True,
        "description": "Signed session_token returned by verify_member. Pass it on this call; never log or disclose it.",
        "schema": {"type": "string", "minLength": 1},
    }
    spec.get("components", {}).get("securitySchemes", {}).pop("SakhiVoiceSession", None)
    for path, path_item in spec["paths"].items():
        for method, operation in path_item.items():
            if method not in {"get", "post", "put", "patch", "delete"}:
                continue
            operation["security"] = [{"SakhiApiKey": []}]
            if path not in {"/consent", "/verify"}:
                operation.setdefault("parameters", []).append(session_parameter.copy())
    return spec


@app.get("/openapi/agent-tools.json", include_in_schema=False)
def agent_tools_openapi():
    spec = get_openapi(title="Sakhi Sutra Recovery Agent Tools", version=app.version,
                       routes=agent_tools.router.routes)
    spec["servers"] = [{"url": "/agent-tools"}]
    spec["paths"] = {path.removeprefix("/agent-tools"): value for path, value in spec["paths"].items()}
    return spec
