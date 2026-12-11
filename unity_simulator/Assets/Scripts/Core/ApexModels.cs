using System;
using System.Collections.Generic;

namespace ProjectApex.Core
{
    [Serializable]
    public struct Vector3Dto
    {
        public float x;
        public float y;
        public float z;

        public Vector3Dto(float x, float y, float z)
        {
            this.x = x;
            this.y = y;
            this.z = z;
        }
    }

    [Serializable]
    public class DetectedEntityDto
    {
        public string entity_id;
        public string label; // enemy, teammate, loot, objective, obstacle, cover
        public float confidence;
        public float distance_m;
        public Vector3Dto position;
    }

    [Serializable]
    public class SafeZoneStateDto
    {
        public Vector3Dto center;
        public float radius_m;
        public float shrink_countdown_s;
        public bool player_inside;
    }

    [Serializable]
    public class GameStateSnapshotDto
    {
        public string session_id;
        public int tick;
        public string mode; // MULTIPLAYER or BATTLE_ROYALE
        public float health;
        public float armor;
        public int ammo_in_mag;
        public int ammo_reserve;
        public Vector3Dto position;
        public string current_objective;
        public List<DetectedEntityDto> visible_entities = new List<DetectedEntityDto>();
        public SafeZoneStateDto safe_zone;
    }

    [Serializable]
    public class AgentActionDto
    {
        public string action_type; // MOVE, LOOK, FIRE, RELOAD, USE_MEDKIT, INTERACT, CROUCH, JUMP, IDLE
        public Vector3Dto move_vector;
        public float look_delta_yaw;
        public float look_delta_pitch;
        public int duration_ms;
    }
}
