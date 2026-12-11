"""SQLite persistence layer for Project APEX."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import closing
from datetime import datetime, timezone
from typing import List

from app.models.schemas import (
    DecisionLogEntry,
    ErrorLogRecord,
    GameMode,
    TacticalDirective,
    TrainingEpisodeCreate,
    TrainingEpisodeRecord,
)


class ApexDatabase:
    """Thread-safe SQLite repository for sessions, decisions, RL episodes, and error logs."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        db_dir = os.path.dirname(os.path.abspath(db_path))
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, closing(self._connect()) as conn, conn:
            conn.executescript(
                """
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS agent_sessions (
                    session_id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL,
                    objective TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    ended_at TEXT
                );

                CREATE TABLE IF NOT EXISTS decision_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    source TEXT NOT NULL,
                    directive_json TEXT NOT NULL,
                    latency_ms REAL NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS training_episodes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    episode_number INTEGER NOT NULL,
                    mode TEXT NOT NULL,
                    total_reward REAL NOT NULL,
                    steps INTEGER NOT NULL,
                    mission_completed INTEGER NOT NULL,
                    model_version TEXT NOT NULL,
                    metrics_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS model_versions (
                    version TEXT PRIMARY KEY,
                    algorithm TEXT NOT NULL,
                    mean_reward REAL NOT NULL,
                    notes TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS error_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    component TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def create_session(self, session_id: str, mode: GameMode, objective: str, status: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, closing(self._connect()) as conn, conn:
            conn.execute(
                """
                INSERT INTO agent_sessions (session_id, mode, objective, status, started_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, mode.value, objective, status, now),
            )

    def update_session_status(self, session_id: str, status: str, ended: bool = False) -> None:
        ended_at = datetime.now(timezone.utc).isoformat() if ended else None
        with self._lock, closing(self._connect()) as conn, conn:
            conn.execute(
                """
                UPDATE agent_sessions
                SET status = ?, ended_at = COALESCE(?, ended_at)
                WHERE session_id = ?
                """,
                (status, ended_at, session_id),
            )

    def log_decision(self, entry: DecisionLogEntry) -> int:
        now = entry.created_at.isoformat()
        with self._lock, closing(self._connect()) as conn, conn:
            cur = conn.execute(
                """
                INSERT INTO decision_logs (session_id, source, directive_json, latency_ms, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    entry.session_id,
                    entry.source,
                    entry.directive.model_dump_json(),
                    entry.latency_ms,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def list_decisions(self, limit: int = 50) -> List[DecisionLogEntry]:
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, session_id, source, directive_json, latency_ms, created_at
                FROM decision_logs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        results: List[DecisionLogEntry] = []
        for row in rows:
            directive = TacticalDirective.model_validate_json(row["directive_json"])
            results.append(
                DecisionLogEntry(
                    id=row["id"],
                    session_id=row["session_id"],
                    source=row["source"],
                    directive=directive,
                    latency_ms=row["latency_ms"],
                    created_at=datetime.fromisoformat(row["created_at"]),
                )
            )
        return results

    def record_training_episode(self, payload: TrainingEpisodeCreate) -> TrainingEpisodeRecord:
        now = datetime.now(timezone.utc)
        with self._lock, closing(self._connect()) as conn, conn:
            cur = conn.execute(
                """
                INSERT INTO training_episodes (
                    episode_number, mode, total_reward, steps,
                    mission_completed, model_version, metrics_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.episode_number,
                    payload.mode.value,
                    payload.total_reward,
                    payload.steps,
                    1 if payload.mission_completed else 0,
                    payload.model_version,
                    json.dumps(payload.metrics),
                    now.isoformat(),
                ),
            )
            row_id = int(cur.lastrowid)

        return TrainingEpisodeRecord(
            id=row_id,
            episode_number=payload.episode_number,
            mode=payload.mode,
            total_reward=payload.total_reward,
            steps=payload.steps,
            mission_completed=payload.mission_completed,
            model_version=payload.model_version,
            metrics=payload.metrics,
            created_at=now,
        )

    def list_training_episodes(self, limit: int = 50) -> List[TrainingEpisodeRecord]:
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, episode_number, mode, total_reward, steps,
                       mission_completed, model_version, metrics_json, created_at
                FROM training_episodes
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [
            TrainingEpisodeRecord(
                id=row["id"],
                episode_number=row["episode_number"],
                mode=GameMode(row["mode"]),
                total_reward=row["total_reward"],
                steps=row["steps"],
                mission_completed=bool(row["mission_completed"]),
                model_version=row["model_version"],
                metrics=json.loads(row["metrics_json"]),
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]

    def log_error(self, component: str, severity: str, message: str) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, closing(self._connect()) as conn, conn:
            cur = conn.execute(
                """
                INSERT INTO error_logs (component, severity, message, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (component, severity, message, now),
            )
            return int(cur.lastrowid)

    def list_errors(self, limit: int = 50) -> List[ErrorLogRecord]:
        with self._lock, closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT id, component, severity, message, created_at
                FROM error_logs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [
            ErrorLogRecord(
                id=row["id"],
                component=row["component"],
                severity=row["severity"],
                message=row["message"],
                created_at=datetime.fromisoformat(row["created_at"]),
            )
            for row in rows
        ]
