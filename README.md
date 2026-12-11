# Project APEX — Autonomous AI FPS Gaming Agent

**Project APEX (Autonomous Player EXperiment)** is a modular, research-grade autonomous FPS AI platform built for an **authorized Unity FPS simulator**.

> **Compliance & Safety Boundary:** Project APEX is strictly an autonomous FPS simulation and testing platform. It does not implement unauthorized automation, OS input injection, anti-cheat evasion, memory manipulation, or automated gameplay in live commercial titles (such as COD Mobile).

## Architecture Overview

1. **Unity FPS Simulator (`unity_simulator/`)**: Authorized 3D FPS sandbox supporting Multiplayer and Battle Royale modes, emitting telemetry/frames and executing validated simulator actions over WebSocket.
2. **AI Core (`apex_ai/`)**:
   - **Visual Perception (`perception/`)**: OpenCV + YOLO detection of characters, objects, obstacles, and navigation cues.
   - **Game State Intelligence (`state/`)**: Tracks health, ammo, armor, objectives, safe-zone, and entity awareness.
   - **AI Decision Engine (`decision/`)**: Two-tier hybrid intelligence — asynchronous Groq API strategic reasoning (strict JSON schema) + high-frequency local real-time control.
   - **Navigation Engine (`navigation/`)**: A* pathfinding, dynamic obstacle avoidance, route optimization, and stuck recovery.
   - **Tactical Engine (`tactics/`)**: Independent `Multiplayer` and `Battle Royale` policies.
   - **Autonomous Controller (`controller/`)**: Action state machine, conflict prevention, and emergency stop enforcement.
   - **Reinforcement Learning (`rl/`)**: PyTorch PPO trainer with multi-objective reward shaping and SQLite metric tracking.
3. **Backend API (`backend/`)**: Python + FastAPI server managing authentication, rate limiting, Groq key isolation, SQLite persistence, and WebSocket telemetry.
4. **Android Dashboard (`android_app/`)**: Kotlin + Jetpack Compose control and monitoring interface.

## Phase 1 Setup & Verification

```bash
cd project-apex
cp .env.example .env
pip install -r requirements.txt
```

Run the Phase 1 test suite:

```bash
PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v
```

Start the FastAPI backend server:

```bash
PYTHONPATH=backend uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
