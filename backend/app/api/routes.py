"""REST API and WebSocket routes for Project APEX."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field, ValidationError

from app.core.runtime import AgentRuntimeManager
from app.core.security import verify_api_token
from app.db.database import ApexDatabase
from app.models.schemas import (
    AgentAction,
    AgentLifecycleState,
    AgentStartRequest,
    AgentStatusResponse,
    DecisionLogEntry,
    EmergencyStopRequest,
    ErrorLogRecord,
    GameMode,
    GameStateSnapshot,
    TrainingEpisodeCreate,
    TrainingEpisodeRecord,
)
from apex_ai.controller.autonomous import AutonomousController
from apex_ai.rl.ppo import run_training_episodes

router = APIRouter()


class TrainingRunRequest(BaseModel):
    episodes: int = Field(default=3, ge=1, le=100)
    max_steps: int = Field(default=60, ge=10, le=500)
    mode: GameMode = GameMode.MULTIPLAYER


def get_db(request: Request) -> ApexDatabase:
    return request.app.state.db


def get_runtime(request: Request) -> AgentRuntimeManager:
    return request.app.state.runtime


@router.get("/health")
def health_check() -> dict:
    """Unauthenticated liveness probe."""
    return {"status": "ok", "service": "project-apex-backend"}


@router.get("/api/v1/agent/status", response_model=AgentStatusResponse)
def get_agent_status(
    _: str = Depends(verify_api_token),
    runtime: AgentRuntimeManager = Depends(get_runtime),
) -> AgentStatusResponse:
    return runtime.snapshot()


@router.post("/api/v1/agent/start", response_model=AgentStatusResponse)
def start_agent(
    payload: AgentStartRequest,
    request: Request,
    _: str = Depends(verify_api_token),
    runtime: AgentRuntimeManager = Depends(get_runtime),
    db: ApexDatabase = Depends(get_db),
) -> AgentStatusResponse:
    session_id = runtime.start(mode=payload.mode, objective=payload.objective)
    controller: AutonomousController | None = getattr(request.app.state, "controller", None)
    if controller is not None:
        controller.reset_emergency_stop()
    db.create_session(
        session_id=session_id,
        mode=payload.mode,
        objective=payload.objective,
        status=AgentLifecycleState.RUNNING.value,
    )
    return runtime.snapshot()


@router.post("/api/v1/agent/pause", response_model=AgentStatusResponse)
def pause_agent(
    _: str = Depends(verify_api_token),
    runtime: AgentRuntimeManager = Depends(get_runtime),
    db: ApexDatabase = Depends(get_db),
) -> AgentStatusResponse:
    snap = runtime.snapshot()
    if snap.lifecycle_state != AgentLifecycleState.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot pause agent from state {snap.lifecycle_state.value}",
        )
    runtime.pause()
    if snap.session_id:
        db.update_session_status(snap.session_id, AgentLifecycleState.PAUSED.value)
    return runtime.snapshot()


@router.post("/api/v1/agent/stop", response_model=AgentStatusResponse)
def stop_agent(
    _: str = Depends(verify_api_token),
    runtime: AgentRuntimeManager = Depends(get_runtime),
    db: ApexDatabase = Depends(get_db),
) -> AgentStatusResponse:
    sid = runtime.stop()
    if sid:
        db.update_session_status(sid, AgentLifecycleState.STOPPED.value, ended=True)
    return runtime.snapshot()


@router.post("/api/v1/agent/emergency-stop", response_model=AgentStatusResponse)
def emergency_stop(
    payload: EmergencyStopRequest,
    request: Request,
    _: str = Depends(verify_api_token),
    runtime: AgentRuntimeManager = Depends(get_runtime),
    db: ApexDatabase = Depends(get_db),
) -> AgentStatusResponse:
    sid = runtime.trigger_emergency_stop()
    controller: AutonomousController | None = getattr(request.app.state, "controller", None)
    if controller is not None:
        controller.trigger_emergency_stop()
    if sid:
        db.update_session_status(sid, AgentLifecycleState.EMERGENCY_STOPPED.value, ended=True)
    db.log_error(component="emergency_stop", severity="CRITICAL", message=payload.reason)
    return runtime.snapshot()


@router.post("/api/v1/actions/validate", response_model=AgentAction)
def validate_action(
    action: AgentAction,
    _: str = Depends(verify_api_token),
    runtime: AgentRuntimeManager = Depends(get_runtime),
) -> AgentAction:
    """Validate an AI-generated simulator action and block execution if emergency-stopped."""
    snap = runtime.snapshot()
    if snap.emergency_stop_active or snap.lifecycle_state != AgentLifecycleState.RUNNING:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=f"Action blocked: agent is in {snap.lifecycle_state.value} state.",
        )
    return action


@router.get("/api/v1/decisions", response_model=List[DecisionLogEntry])
def get_decision_history(
    limit: int = Query(50, ge=1, le=200),
    _: str = Depends(verify_api_token),
    db: ApexDatabase = Depends(get_db),
) -> List[DecisionLogEntry]:
    return db.list_decisions(limit=limit)


@router.post("/api/v1/training/episodes", response_model=TrainingEpisodeRecord, status_code=201)
def create_training_episode(
    payload: TrainingEpisodeCreate,
    _: str = Depends(verify_api_token),
    db: ApexDatabase = Depends(get_db),
) -> TrainingEpisodeRecord:
    return db.record_training_episode(payload)


@router.post("/api/v1/training/run", response_model=List[TrainingEpisodeRecord], status_code=201)
def trigger_ppo_training(
    payload: TrainingRunRequest,
    _: str = Depends(verify_api_token),
    db: ApexDatabase = Depends(get_db),
) -> List[TrainingEpisodeRecord]:
    return run_training_episodes(
        episodes=payload.episodes,
        max_steps=payload.max_steps,
        mode=payload.mode,
        db=db,
    )


@router.get("/api/v1/training/episodes", response_model=List[TrainingEpisodeRecord])
def get_training_episodes(
    limit: int = Query(50, ge=1, le=200),
    _: str = Depends(verify_api_token),
    db: ApexDatabase = Depends(get_db),
) -> List[TrainingEpisodeRecord]:
    return db.list_training_episodes(limit=limit)


@router.get("/api/v1/logs/errors", response_model=List[ErrorLogRecord])
def get_error_logs(
    limit: int = Query(50, ge=1, le=200),
    _: str = Depends(verify_api_token),
    db: ApexDatabase = Depends(get_db),
) -> List[ErrorLogRecord]:
    return db.list_errors(limit=limit)


@router.websocket("/ws/telemetry")
async def telemetry_websocket(websocket: WebSocket) -> None:
    """Real-time telemetry stream for Android dashboard."""
    await websocket.accept()
    runtime: AgentRuntimeManager = websocket.app.state.runtime
    try:
        await websocket.send_json(runtime.snapshot().model_dump(mode="json"))
        while True:
            _ = await websocket.receive_text()
            await websocket.send_json(runtime.snapshot().model_dump(mode="json"))
    except WebSocketDisconnect:
        return


@router.websocket("/ws/simulator")
async def simulator_websocket(websocket: WebSocket) -> None:
    """Bi-directional WebSocket bridge driving Unity/Headless simulator via AutonomousController."""
    await websocket.accept()
    runtime: AgentRuntimeManager = websocket.app.state.runtime
    db: ApexDatabase = websocket.app.state.db
    controller: AutonomousController = websocket.app.state.controller
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                snap = GameStateSnapshot.model_validate_json(raw)
            except ValidationError as exc:
                db.log_error(component="ws_simulator", severity="WARNING", message=str(exc))
                await websocket.send_json({"action_type": "IDLE", "error": "invalid_snapshot"})
                continue

            runtime.update_from_snapshot(snap)
            state = runtime.snapshot()
            if state.emergency_stop_active:
                controller.trigger_emergency_stop()
                await websocket.send_json({"status": "EMERGENCY_STOP", "action_type": "IDLE"})
                continue

            if state.lifecycle_state != AgentLifecycleState.RUNNING:
                await websocket.send_json(AgentAction(action_type="IDLE").model_dump(mode="json"))
                continue

            action = controller.step(snap)
            await websocket.send_json(action.model_dump(mode="json"))
    except WebSocketDisconnect:
        return
