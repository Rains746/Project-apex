using System;
using System.Collections.Concurrent;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using ProjectApex.Core;
using ProjectApex.Modes;
using UnityEngine;

namespace ProjectApex.Networking
{
    public class ApexWebSocketClient : MonoBehaviour
    {
        [Header("Backend Connection")]
        public string backendWsUrl = "ws://127.0.0.1:8000/ws/simulator";
        public string sessionId = "unity-sim-001";
        public string gameMode = "MULTIPLAYER"; // MULTIPLAYER or BATTLE_ROYALE
        public float sendIntervalSeconds = 0.05f; // 20 Hz

        [Header("References")]
        public ApexAgentController agentController;
        public MultiplayerArenaManager multiplayerManager;
        public BattleRoyaleManager battleRoyaleManager;

        private ClientWebSocket _ws;
        private CancellationTokenSource _cts;
        private readonly ConcurrentQueue<AgentActionDto> _actionQueue = new ConcurrentQueue<AgentActionDto>();
        private float _sendTimer;
        private int _tick;

        private async void Start()
        {
            _cts = new CancellationTokenSource();
            await ConnectAndListenAsync(_cts.Token);
        }

        private async Task ConnectAndListenAsync(CancellationToken token)
        {
            _ws = new ClientWebSocket();
            try
            {
                await _ws.ConnectAsync(new Uri(backendWsUrl), token);
                _ = Task.Run(() => ReceiveLoopAsync(token), token);
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"[APEX] WebSocket connect failed: {ex.Message}");
            }
        }

        private async Task ReceiveLoopAsync(CancellationToken token)
        {
            var buffer = new byte[8192];
            while (_ws != null && _ws.State == WebSocketState.Open && !token.IsCancellationRequested)
            {
                try
                {
                    WebSocketReceiveResult result = await _ws.ReceiveAsync(new ArraySegment<byte>(buffer), token);
                    if (result.MessageType == WebSocketMessageType.Close)
                    {
                        await _ws.CloseAsync(WebSocketCloseStatus.NormalClosure, "Closed", token);
                        break;
                    }
                    string json = Encoding.UTF8.GetString(buffer, 0, result.Count);
                    if (json.Contains("EMERGENCY_STOP"))
                    {
                        agentController?.SetEmergencyStop(true);
                        continue;
                    }
                    AgentActionDto action = JsonUtility.FromJson<AgentActionDto>(json);
                    if (action != null && !string.IsNullOrEmpty(action.action_type))
                    {
                        _actionQueue.Enqueue(action);
                    }
                }
                catch (Exception ex)
                {
                    Debug.LogWarning($"[APEX] Receive error: {ex.Message}");
                    break;
                }
            }
        }

        private void Update()
        {
            if (agentController == null) return;

            if (gameMode == "MULTIPLAYER" && multiplayerManager != null)
            {
                multiplayerManager.TickObjective(agentController.transform, Time.deltaTime);
            }
            else if (gameMode == "BATTLE_ROYALE" && battleRoyaleManager != null)
            {
                battleRoyaleManager.TickSafeZone(agentController, Time.deltaTime);
            }

            while (_actionQueue.TryDequeue(out AgentActionDto action))
            {
                agentController.ApplyAction(action);
            }

            _sendTimer += Time.deltaTime;
            if (_sendTimer >= sendIntervalSeconds && _ws != null && _ws.State == WebSocketState.Open)
            {
                _sendTimer = 0f;
                _ = SendSnapshotAsync();
            }
        }

        private async Task SendSnapshotAsync()
        {
            _tick++;
            string objective = gameMode == "BATTLE_ROYALE"
                ? "Survive and stay inside safe zone"
                : (multiplayerManager != null ? multiplayerManager.GetCurrentObjective(agentController.transform) : "Secure Zone");

            var snapshot = new GameStateSnapshotDto
            {
                session_id = sessionId,
                tick = _tick,
                mode = gameMode,
                health = agentController.health,
                armor = agentController.armor,
                ammo_in_mag = agentController.ammoInMag,
                ammo_reserve = agentController.ammoReserve,
                position = new Vector3Dto(agentController.transform.position.x, agentController.transform.position.y, agentController.transform.position.z),
                current_objective = objective,
                visible_entities = agentController.ScanVisibleEntities(),
                safe_zone = gameMode == "BATTLE_ROYALE" && battleRoyaleManager != null
                    ? battleRoyaleManager.GetSafeZoneState(agentController.transform)
                    : null
            };

            string payload = JsonUtility.ToJson(snapshot);
            byte[] bytes = Encoding.UTF8.GetBytes(payload);
            try
            {
                await _ws.SendAsync(new ArraySegment<byte>(bytes), WebSocketMessageType.Text, true, _cts.Token);
            }
            catch (Exception ex)
            {
                Debug.LogWarning($"[APEX] Send error: {ex.Message}");
            }
        }

        private async void OnDestroy()
        {
            _cts?.Cancel();
            if (_ws != null)
            {
                if (_ws.State == WebSocketState.Open)
                {
                    await _ws.CloseAsync(WebSocketCloseStatus.NormalClosure, "Shutdown", CancellationToken.None);
                }
                _ws.Dispose();
            }
            _cts?.Dispose();
        }
    }
}
