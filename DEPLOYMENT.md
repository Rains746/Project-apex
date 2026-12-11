# Project APEX — Deployment Guide (Phase 12)

## 1. Backend Server Deployment (Termux / Linux / Cloud)

```bash
cd project-apex
cp .env.example .env
# Edit .env and set a strong APEX_API_TOKEN and your server-side GROQ_API_KEY
PYTHONPATH=backend uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 2. Run Full Automated Test Suite

```bash
PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v
```

## 3. Unity FPS Simulator Setup

1. Open `unity_simulator/` in Unity 2022.3 LTS or newer.
2. Attach `ApexAgentController`, `MultiplayerArenaManager`, `BattleRoyaleManager`, and `ApexWebSocketClient` to your player rig.
3. Set `backendWsUrl` on `ApexWebSocketClient` to `ws://<BACKEND_IP>:8000/ws/simulator`.
4. Press **Play** in Unity (or run `unity_simulator/headless_sim.py` in Python for headless testing).

## 4. Android APK Packaging & Installation

- **Local / Android Studio**: Open `android_app/`, sync Gradle, and run **Build > Build Bundle(s) / APK(s) > Build APK(s)**.
- **GitHub Actions CI**: Push the repository to GitHub and trigger **Actions > Build Project APEX Android APK** to download `app-debug.apk`.
- **In the App**: Open the **Settings** tab, enter your backend URL (e.g., `http://127.0.0.1:8000` on-device or `http://<LAN_IP>:8000`), paste `APEX_API_TOKEN`, and tap **Apply & Reconnect**.
- **Security Reminder**: Never place `GROQ_API_KEY` inside `android_app/`. It stays strictly in the backend `.env`.
