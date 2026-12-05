from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from app.config import settings
from app.database import Base, engine
from app import models  # noqa: F401 - registers SQLAlchemy models
from app.routers import agent_tools, api, voice

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Sakhi Sutra API", version="0.1.0",
              description="SHG Order Copilot backend. Prototype routes marked stub return contract-shaped demo data.")
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(api.router)
app.include_router(voice.router)
app.include_router(agent_tools.router)


@app.get("/health", tags=["system"])
def health():
    return {"ok": True, "service": "sakhi-sutra-api", "version": app.version}


@app.get("/openapi/voice.json", include_in_schema=False)
def voice_openapi():
    spec = get_openapi(title="Sakhi Sutra Voice Tools", version=app.version,
                       routes=voice.router.routes)
    spec["servers"] = [{"url": "/voice"}]
    spec["paths"] = {path.removeprefix("/voice"): value for path, value in spec["paths"].items()}
    return spec


@app.get("/openapi/agent-tools.json", include_in_schema=False)
def agent_tools_openapi():
    spec = get_openapi(title="Sakhi Sutra Recovery Agent Tools", version=app.version,
                       routes=agent_tools.router.routes)
    spec["servers"] = [{"url": "/agent-tools"}]
    spec["paths"] = {path.removeprefix("/agent-tools"): value for path, value in spec["paths"].items()}
    return spec
