using UnityEngine;

namespace ProjectApex.Modes
{
    public class MultiplayerArenaManager : MonoBehaviour
    {
        [Header("Objective Settings")]
        public Transform primaryObjectiveZone;
        public float captureRadius = 5.0f;
        public float captureTimeRequired = 10.0f;

        [Header("Live Match State")]
        public float captureProgress = 0.0f;
        public bool missionCompleted = false;

        public string GetCurrentObjective(Transform agentTransform)
        {
            if (missionCompleted)
            {
                return "Mission Complete: Hold Alpha Zone";
            }
            if (primaryObjectiveZone == null)
            {
                return "Eliminate Hostiles";
            }
            float dist = Vector3.Distance(agentTransform.position, primaryObjectiveZone.position);
            return $"Capture Alpha Zone ({dist:F1}m away, {captureProgress * 100f:F0}%)";
        }

        public void TickObjective(Transform agentTransform, float deltaTime)
        {
            if (missionCompleted || primaryObjectiveZone == null) return;

            float dist = Vector3.Distance(agentTransform.position, primaryObjectiveZone.position);
            if (dist <= captureRadius)
            {
                captureProgress = Mathf.Min(1.0f, captureProgress + deltaTime / captureTimeRequired);
                if (captureProgress >= 1.0f)
                {
                    missionCompleted = true;
                }
            }
        }
    }
}
