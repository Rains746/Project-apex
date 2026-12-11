"""Phase 10: PPO Reinforcement Learning with multi-objective reward shaping."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from app.db.database import ApexDatabase
from app.models.schemas import (
    AgentAction,
    GameMode,
    GameStateSnapshot,
    TrainingEpisodeCreate,
    TrainingEpisodeRecord,
    Vector3,
)
from unity_simulator.headless_sim import HeadlessFpsSimulator

DISCRETE_ACTIONS: List[AgentAction] = [
    AgentAction(action_type="MOVE", move_vector=Vector3(x=0.0, y=0.0, z=1.0)),   # 0: Forward
    AgentAction(action_type="MOVE", move_vector=Vector3(x=-1.0, y=0.0, z=0.0)),  # 1: Left
    AgentAction(action_type="MOVE", move_vector=Vector3(x=1.0, y=0.0, z=0.0)),   # 2: Right
    AgentAction(action_type="FIRE", duration_ms=50),                             # 3: Fire
    AgentAction(action_type="RELOAD", duration_ms=100),                          # 4: Reload
    AgentAction(action_type="USE_MEDKIT", duration_ms=100),                      # 5: Heal
    AgentAction(action_type="IDLE", duration_ms=50),                             # 6: Idle
]


@dataclass
class RewardBreakdown:
    total: float
    survival: float
    navigation: float
    objective: float
    resource: float
    damage_penalty: float
    failed_action_penalty: float


def compute_step_reward(
    prev: GameStateSnapshot,
    curr: GameStateSnapshot,
    action: AgentAction,
    goal_pos: Vector3,
    mission_completed: bool,
) -> RewardBreakdown:
    """Multi-objective FPS reward function covering survival, nav, objectives, resources, and errors."""
    survival = 0.05 if curr.health > 0.0 else -10.0

    prev_dist = math.hypot(prev.position.x - goal_pos.x, prev.position.z - goal_pos.z)
    curr_dist = math.hypot(curr.position.x - goal_pos.x, curr.position.z - goal_pos.z)
    navigation = (prev_dist - curr_dist) * 0.5

    objective = 25.0 if mission_completed else 0.0

    ammo_gain = max(0, (curr.ammo_in_mag + curr.ammo_reserve) - (prev.ammo_in_mag + prev.ammo_reserve))
    health_gain = max(0.0, curr.health - prev.health)
    resource = ammo_gain * 0.05 + health_gain * 0.05

    damage_taken = max(0.0, prev.health - curr.health)
    damage_penalty = -0.2 * damage_taken

    failed = 0.0
    if action.action_type == "FIRE" and prev.ammo_in_mag == 0:
        failed = -0.5
    elif action.action_type == "RELOAD" and (prev.ammo_in_mag >= 30 or prev.ammo_reserve == 0):
        failed = -0.3
    elif action.action_type == "USE_MEDKIT" and prev.health >= 99.9:
        failed = -0.3

    total = survival + navigation + objective + resource + damage_penalty + failed
    return RewardBreakdown(
        total=round(total, 4),
        survival=survival,
        navigation=round(navigation, 4),
        objective=objective,
        resource=round(resource, 4),
        damage_penalty=round(damage_penalty, 4),
        failed_action_penalty=failed,
    )


def encode_observation(snap: GameStateSnapshot, goal_pos: Vector3) -> List[float]:
    """Normalize GameStateSnapshot into a fixed 8-float feature vector."""
    dx = (goal_pos.x - snap.position.x) / 50.0
    dz = (goal_pos.z - snap.position.z) / 50.0
    in_zone = 1.0 if (snap.safe_zone is None or snap.safe_zone.player_inside) else 0.0
    return [
        snap.health / 100.0,
        snap.armor / 100.0,
        snap.ammo_in_mag / 30.0,
        min(1.0, snap.ammo_reserve / 120.0),
        max(-1.0, min(1.0, dx)),
        max(-1.0, min(1.0, dz)),
        in_zone,
        1.0 if snap.mode == GameMode.BATTLE_ROYALE else 0.0,
    ]


class PPOAgent:
    """PPO Actor-Critic using PyTorch when available, with a lightweight pure-Python fallback."""

    def __init__(
        self,
        obs_dim: int = 8,
        act_dim: int = len(DISCRETE_ACTIONS),
        lr: float = 3e-3,
        gamma: float = 0.99,
        clip_eps: float = 0.2,
    ) -> None:
        self.obs_dim = obs_dim
        self.act_dim = act_dim
        self.gamma = gamma
        self.clip_eps = clip_eps
        self.version = "ppo-v1.0.0"
        self._torch = None
        self._init_backend(lr)

    def _init_backend(self, lr: float) -> None:
        try:
            import torch
            import torch.nn as nn
            import torch.optim as optim

            self._torch = torch
            self.policy = nn.Sequential(
                nn.Linear(self.obs_dim, 32),
                nn.Tanh(),
                nn.Linear(32, self.act_dim),
            )
            self.value_fn = nn.Sequential(
                nn.Linear(self.obs_dim, 32),
                nn.Tanh(),
                nn.Linear(32, 1),
            )
            self.optimizer = optim.Adam(
                list(self.policy.parameters()) + list(self.value_fn.parameters()),
                lr=lr,
            )
        except ImportError:
            # Lightweight linear softmax policy fallback for Termux / CPU-only environments
            self.weights = [[0.0] * self.obs_dim for _ in range(self.act_dim)]
            self.lr = lr

    def select_action(self, obs: List[float]) -> Tuple[int, float]:
        if self._torch is not None:
            torch = self._torch
            with torch.no_grad():
                logits = self.policy(torch.tensor(obs, dtype=torch.float32))
                probs = torch.softmax(logits, dim=-1)
                dist = torch.distributions.Categorical(probs)
                act = int(dist.sample().item())
                log_prob = float(dist.log_prob(torch.tensor(act)).item())
                return act, log_prob

        logits = [sum(w * x for w, x in zip(row, obs)) for row in self.weights]
        max_l = max(logits)
        exps = [math.exp(l - max_l) for l in logits]
        total = sum(exps)
        probs = [e / total for e in exps]
        r = random.random()
        cum = 0.0
        for idx, p in enumerate(probs):
            cum += p
            if r <= cum:
                return idx, math.log(max(p, 1e-8))
        return len(probs) - 1, math.log(max(probs[-1], 1e-8))

    def update(
        self,
        observations: List[List[float]],
        actions: List[int],
        old_log_probs: List[float],
        rewards: List[float],
    ) -> float:
        """Perform a PPO clipped policy update over a collected rollout. Returns mean loss."""
        returns: List[float] = []
        g = 0.0
        for r in reversed(rewards):
            g = r + self.gamma * g
            returns.insert(0, g)

        if self._torch is not None:
            torch = self._torch
            obs_t = torch.tensor(observations, dtype=torch.float32)
            act_t = torch.tensor(actions, dtype=torch.long)
            old_lp_t = torch.tensor(old_log_probs, dtype=torch.float32)
            ret_t = torch.tensor(returns, dtype=torch.float32)

            values = self.value_fn(obs_t).squeeze(-1)
            advantages = ret_t - values.detach()
            if len(advantages) > 1:
                advantages = (advantages - advantages.mean()) / (advantages.std() + 1e-8)

            logits = self.policy(obs_t)
            dist = torch.distributions.Categorical(torch.softmax(logits, dim=-1))
            new_lp = dist.log_prob(act_t)
            ratio = torch.exp(new_lp - old_lp_t)
            surr1 = ratio * advantages
            surr2 = torch.clamp(ratio, 1.0 - self.clip_eps, 1.0 + self.clip_eps) * advantages
            policy_loss = -torch.min(surr1, surr2).mean()
            value_loss = 0.5 * ((ret_t - values) ** 2).mean()
            loss = policy_loss + value_loss

            self.optimizer.zero_grad()
            loss.backward()
            self.optimizer.step()
            return float(loss.item())

        # Pure-Python fallback policy-gradient update
        mean_ret = sum(returns) / max(1, len(returns))
        for obs, act, ret in zip(observations, actions, returns):
            adv = ret - mean_ret
            for j in range(self.obs_dim):
                self.weights[act][j] += self.lr * 0.05 * adv * obs[j]
        return 0.0


def run_training_episodes(
    episodes: int = 3,
    max_steps: int = 60,
    mode: GameMode = GameMode.MULTIPLAYER,
    db: Optional[ApexDatabase] = None,
    agent: Optional[PPOAgent] = None,
) -> List[TrainingEpisodeRecord]:
    """Execute PPO training episodes in HeadlessFpsSimulator and persist metrics to SQLite."""
    ppo = agent or PPOAgent()
    sim = HeadlessFpsSimulator(mode=mode)
    records: List[TrainingEpisodeRecord] = []

    for ep in range(1, episodes + 1):
        snap = sim.reset(mode=mode)
        sim.objective_pos = Vector3(x=0.0, y=0.0, z=6.0)
        goal = sim.objective_pos if mode == GameMode.MULTIPLAYER else sim.safe_zone_center

        obs_buf: List[List[float]] = []
        act_buf: List[int] = []
        lp_buf: List[float] = []
        rew_buf: List[float] = []
        total_reward = 0.0
        damage_taken = 0.0

        for step_idx in range(1, max_steps + 1):
            obs = encode_observation(snap, goal)
            act_idx, lp = ppo.select_action(obs)
            action = DISCRETE_ACTIONS[act_idx]
            next_snap = sim.step(action, dt=0.05)

            rb = compute_step_reward(snap, next_snap, action, goal, sim.mission_completed)
            damage_taken += max(0.0, snap.health - next_snap.health)
            total_reward += rb.total

            obs_buf.append(obs)
            act_buf.append(act_idx)
            lp_buf.append(lp)
            rew_buf.append(rb.total)
            snap = next_snap

            if sim.mission_completed or snap.health <= 0.0:
                break

        loss = ppo.update(obs_buf, act_buf, lp_buf, rew_buf)
        payload = TrainingEpisodeCreate(
            episode_number=ep,
            mode=mode,
            total_reward=round(total_reward, 3),
            steps=len(rew_buf),
            mission_completed=sim.mission_completed,
            model_version=ppo.version,
            metrics={"damage_taken": round(damage_taken, 2), "ppo_loss": round(loss, 4)},
        )
        if db is not None:
            records.append(db.record_training_episode(payload))
        else:
            from datetime import datetime, timezone

            records.append(
                TrainingEpisodeRecord(
                    id=ep,
                    created_at=datetime.now(timezone.utc),
                    **payload.model_dump(),
                )
            )

    return records
