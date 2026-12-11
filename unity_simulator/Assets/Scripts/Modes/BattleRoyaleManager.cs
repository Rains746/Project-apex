using ProjectApex.Core;
using UnityEngine;

namespace ProjectApex.Modes
{
    public class BattleRoyaleManager : MonoBehaviour
    {
        [Header("Safe Zone Settings")]
        public Vector3 zoneCenter = Vector3.zero;
        public float currentRadius = 120f;
        public float minRadius = 15f;
        public float shrinkRatePerSecond = 0.8f;
        public float zoneDamagePerSecond = 4.0f;

        public SafeZoneStateDto GetSafeZoneState(Transform agentTransform)
        {
            float dist = Vector3.Distance(
                new Vector3(agentTransform.position.x, 0f, agentTransform.position.z),
                new Vector3(zoneCenter.x, 0f, zoneCenter.z)
            );
            return new SafeZoneStateDto
            {
                center = new Vector3Dto(zoneCenter.x, zoneCenter.y, zoneCenter.z),
                radius_m = currentRadius,
                shrink_countdown_s = Mathf.Max(0f, (currentRadius - minRadius) / Mathf.Max(0.01f, shrinkRatePerSecond)),
                player_inside = dist <= currentRadius
            };
        }

        public void TickSafeZone(ApexAgentController agent, float deltaTime)
        {
            if (currentRadius > minRadius)
            {
                currentRadius = Mathf.Max(minRadius, currentRadius - shrinkRatePerSecond * deltaTime);
            }

            SafeZoneStateDto state = GetSafeZoneState(agent.transform);
            if (!state.player_inside)
            {
                agent.ApplyDamage(zoneDamagePerSecond * deltaTime);
            }
        }
    }
}
