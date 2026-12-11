"""Phase 10 & 11 tests for PPO Reinforcement Learning and End-to-End Integration."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

from fastapi.testclient import TestClient

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.schemas import AgentAction, GameMode, GameStateSnapshot, Vector3  # noqa: E402
from apex_ai.rl.ppo import compute_step_reward, run_training_episodes  # noqa: E402
from unity_simulator.headless_sim import HeadlessFpsSimulator  # noqa: E402


class TestPhase10And11Integration(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_e2e.db")
        self.token = "e2e-token"
        settings = Settings(api_token=self.token, db_path=self.db_path)
        self.app = create_app(settings)
        self.client_ctx = TestClient(self.app)
        self.client = self.client_ctx.__enter__()
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def tearDown(self) -> None:
        self.client_ctx.__exit__(None, None, None)
        self.tmpdir.cleanup()

    def test_reward_shaping_penalizes_failed_actions_and_rewards_completion(self) -> None:
        prev = GameStateSnapshot(
            session_id="s",
            tick=1,
            mode=GameMode.MULTIPLAYER,
            health=100.0,
            ammo_in_mag=0,
            ammo_reserve=30,
            position=Vector3(x=0.0, y=0.0, z=0.0),
            current_objective="Capture",
        )
        curr = prev.model_copy(update={"tick": 2, "position": Vector3(x=0.0, y=0.0, z=2.0)})
        rb = compute_step_reward(
            prev=prev,
            curr=curr,
            action=AgentAction(action_type="FIRE"),
            goal_pos=Vector3(x=0.0, y=0.0, z=10.0),
            mission_completed=True,
        )
        self.assertEqual(rb.failed_action_penalty, -0.5)
        self.assertEqual(rb.objective, 25.0)
        self.assertGreater(rb.navigation, 0.0)

    def test_ppo_training_endpoint_persists_episodes(self) -> None:
        res = self.client.post(
            "/api/v1/training/run",
            json={"episodes": 2, "max_steps": 25, "mode": "MULTIPLAYER"},
            headers=self.headers,
        )
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertEqual(len(data), 2)

        list_res = self.client.get("/api/v1/training/episodes", headers=self.headers)
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(len(list_res.json()), 2)

    def test_end_to_end_simulator_autonomous_loop(self) -> None:
        self.client.post(
            "/api/v1/agent/start",
            json={"mode": "MULTIPLAYER", "objective": "Capture Alpha"},
            headers=self.headers,
        )
        sim = HeadlessFpsSimulator(mode=GameMode.MULTIPLAYER)
        sim.ammo_in_mag = 0  # Force autonomous RELOAD on tick 1

        with self.client.websocket_connect("/ws/simulator") as ws:
            ws.send_text(sim.snapshot().model_dump_json())
            action1 = ws.receive_json()
            self.assertEqual(action1["action_type"], "RELOAD")

            # Apply RELOAD in simulator and step again -> should now MOVE toward objective
            sim.step(AgentAction.model_validate(action1))
            for _ in range(4):
                ws.send_text(sim.snapshot().model_dump_json())
                action_next = ws.receive_json()

            self.assertEqual(action_next["action_type"], "MOVE")


if __name__ == "__main__":
    unittest.main()
