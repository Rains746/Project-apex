"""FastAPI application entry point for Project APEX."""

from __future__ import annotations

import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.api.routes import router  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.core.runtime import AgentRuntimeManager  # noqa: E402
from app.db.database import ApexDatabase  # noqa: E402
from apex_ai.controller.autonomous import AutonomousController  # noqa: E402
from apex_ai.decision.engine import HybridDecisionEngine  # noqa: E402
from apex_ai.decision.groq_client import GroqStrategicAdvisor  # noqa: E402
from apex_ai.navigation.astar import NavigationEngine  # noqa: E402
from apex_ai.state.intelligence import GameStateIntelligence  # noqa: E402


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()

    def _build_controller(db: ApexDatabase) -> AutonomousController:
        advisor = GroqStrategicAdvisor(api_key=cfg.groq_api_key, model=cfg.groq_model)
        decision = HybridDecisionEngine(advisor=advisor, db=db)
        return AutonomousController(
            intelligence=GameStateIntelligence(),
            decision_engine=decision,
            navigation=NavigationEngine(),
        )

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        db = ApexDatabase(cfg.db_path)
        application.state.settings = cfg
        application.state.db = db
        application.state.runtime = AgentRuntimeManager()
        application.state.controller = _build_controller(db)
        yield

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        lifespan=lifespan,
    )
    app.state.settings = cfg

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    app.include_router(router)
    return app


app = create_app()
