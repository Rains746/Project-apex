"""Phase 1 unit and integration tests for Project APEX backend foundation."""

from __future__ import annotations

import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.models.schemas import DecisionLogEntry, TacticalDirective


class TestPhase1Foundation(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_apex.db")
        self.token = "test-secure-token"
        settings = Settings(
            api_token=self.token,
            db_path=self.db_path,
            rate_limit_requests=50,
            rate_limit_window_seconds=60,
        )
        self.app = create_app(settings)
        self.client_ctx = TestClient(self.app)
        self.client = self.client_ctx.__enter__()
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def tearDown(self) -> None:
        self.client_ctx.__exit__(None, None, None)
        self.tmpdir.cleanup()

    def test_health_endpoint(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "ok")

    def test_auth_required_and_rejected_on_bad_token(self) -> None:
        res_missing = self.client.get("/api/v1/agent/status")
        self.assertEqual(res_missing.status_code, 401)

        res_bad = self.client.get(
            "/api/v1/agent/status",
            headers={"Authorization": "Bearer wrong-token"},
        )
        self.assertEqual(res_bad.status_code, 403)

    def test_agent_lifecycle_and_emergency_stop(self) -> None:
        start_res = self.client.post(
            "/api/v1/agent/start",
            json={"mode": "BATTLE_ROYALE", "objective": "Reach safe zone"},
            headers=self.headers,
        )
        self.assertEqual(start_res.status_code, 200)
        self.assertEqual(start_res.json()["lifecycle_state"], "RUNNING")
        self.assertEqual(start_res.json()["mode"], "BATTLE_ROYALE")

        action_ok = self.client.post(
            "/api/v1/actions/validate",
            json={
                "action_type": "MOVE",
                "move_vector": {"x": 0.0, "y": 0.0, "z": 1.0},
                "duration_ms": 100,
            },
            headers=self.headers,
        )
        self.assertEqual(action_ok.status_code, 200)

        pause_res = self.client.post("/api/v1/agent/pause", headers=self.headers)
        self.assertEqual(pause_res.status_code, 200)
        self.assertEqual(pause_res.json()["lifecycle_state"], "PAUSED")

        estop_res = self.client.post(
            "/api/v1/agent/emergency-stop",
            json={"reason": "Safety test trigger"},
            headers=self.headers,
        )
        self.assertEqual(estop_res.status_code, 200)
        self.assertTrue(estop_res.json()["emergency_stop_active"])
        self.assertEqual(estop_res.json()["lifecycle_state"], "EMERGENCY_STOPPED")

        action_blocked = self.client.post(
            "/api/v1/actions/validate",
            json={"action_type": "FIRE", "duration_ms": 50},
            headers=self.headers,
        )
        self.assertEqual(action_blocked.status_code, 423)

        errors_res = self.client.get("/api/v1/logs/errors", headers=self.headers)
        self.assertEqual(errors_res.status_code, 200)
        self.assertEqual(len(errors_res.json()), 1)
        self.assertEqual(errors_res.json()[0]["severity"], "CRITICAL")

    def test_action_bounds_validation(self) -> None:
        self.client.post("/api/v1/agent/start", json={}, headers=self.headers)
        bad_action = self.client.post(
            "/api/v1/actions/validate",
            json={"action_type": "MOVE", "move_vector": {"x": 5.0, "y": 0.0, "z": 0.0}},
            headers=self.headers,
        )
        self.assertEqual(bad_action.status_code, 422)

    def test_training_episode_and_decision_persistence(self) -> None:
        directive = TacticalDirective(
            strategy="CAPTURE_OBJECTIVE",
            priority=1,
            target_objective="Alpha Point",
            risk_level="MEDIUM",
            reasoning="Clear flank available with full magazine.",
            confidence=0.88,
        )
        self.app.state.db.log_decision(
            DecisionLogEntry(
                session_id="apex-test",
                source="GROQ_STRATEGIC",
                directive=directive,
                latency_ms=142.5,
            )
        )
        dec_res = self.client.get("/api/v1/decisions", headers=self.headers)
        self.assertEqual(dec_res.status_code, 200)
        self.assertEqual(dec_res.json()[0]["directive"]["strategy"], "CAPTURE_OBJECTIVE")

        ep_res = self.client.post(
            "/api/v1/training/episodes",
            json={
                "episode_number": 1,
                "mode": "MULTIPLAYER",
                "total_reward": 42.5,
                "steps": 310,
                "mission_completed": True,
                "model_version": "ppo-v0.1.0",
                "metrics": {"damage_taken": 15.0, "objectives_captured": 1},
            },
            headers=self.headers,
        )
        self.assertEqual(ep_res.status_code, 201)

        list_ep = self.client.get("/api/v1/training/episodes", headers=self.headers)
        self.assertEqual(list_ep.status_code, 200)
        self.assertEqual(list_ep.json()[0]["model_version"], "ppo-v0.1.0")


if __name__ == "__main__":
    unittest.main()
