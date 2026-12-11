using System;
using System.Collections.Generic;
using UnityEngine;

namespace ProjectApex.Core
{
    [RequireComponent(typeof(CharacterController))]
    public class ApexAgentController : MonoBehaviour
    {
        [Header("Agent Stats")]
        public float maxHealth = 100f;
        public float health = 100f;
        public float armor = 50f;
        public int magCapacity = 30;
        public int ammoInMag = 30;
        public int ammoReserve = 120;
        public int medkits = 2;

        [Header("Movement & Look")]
        public float moveSpeed = 6.0f;
        public float jumpForce = 5.0f;
        public float gravity = -18.0f;
        public Camera sensorCamera;
        public float sensorRadius = 40f;

        private CharacterController _cc;
        private float _verticalVelocity;
        private float _pitch;
        private bool _isCrouching;
        private bool _emergencyStopped;

        private void Awake()
        {
            _cc = GetComponent<CharacterController>();
            if (sensorCamera == null)
            {
                sensorCamera = GetComponentInChildren<Camera>();
            }
        }

        public void SetEmergencyStop(bool active)
        {
            _emergencyStopped = active;
        }

        public void ApplyAction(AgentActionDto action)
        {
            if (_emergencyStopped || action == null || health <= 0f)
            {
                return;
            }

            switch (action.action_type)
            {
                case "MOVE":
                    Vector3 localMove = new Vector3(
                        Mathf.Clamp(action.move_vector.x, -1f, 1f),
                        0f,
                        Mathf.Clamp(action.move_vector.z, -1f, 1f)
                    );
                    Vector3 worldMove = transform.TransformDirection(localMove) * (moveSpeed * (_isCrouching ? 0.55f : 1.0f));
                    MoveCharacter(worldMove);
                    break;

                case "LOOK":
                    float yaw = Mathf.Clamp(action.look_delta_yaw, -180f, 180f);
                    float pitchDelta = Mathf.Clamp(action.look_delta_pitch, -90f, 90f);
                    transform.Rotate(Vector3.up, yaw);
                    _pitch = Mathf.Clamp(_pitch + pitchDelta, -80f, 80f);
                    if (sensorCamera != null)
                    {
                        sensorCamera.transform.localEulerAngles = new Vector3(_pitch, 0f, 0f);
                    }
                    break;

                case "FIRE":
                    TryFire();
                    break;

                case "RELOAD":
                    TryReload();
                    break;

                case "USE_MEDKIT":
                    TryUseMedkit();
                    break;

                case "CROUCH":
                    _isCrouching = !_isCrouching;
                    _cc.height = _isCrouching ? 1.1f : 2.0f;
                    break;

                case "JUMP":
                    if (_cc.isGrounded)
                    {
                        _verticalVelocity = jumpForce;
                    }
                    MoveCharacter(Vector3.zero);
                    break;

                case "IDLE":
                default:
                    MoveCharacter(Vector3.zero);
                    break;
            }
        }

        private void MoveCharacter(Vector3 horizontalVelocity)
        {
            if (_cc.isGrounded && _verticalVelocity < 0f)
            {
                _verticalVelocity = -2f;
            }
            _verticalVelocity += gravity * Time.deltaTime;
            Vector3 velocity = horizontalVelocity + Vector3.up * _verticalVelocity;
            _cc.Move(velocity * Time.deltaTime);
        }

        private void TryFire()
        {
            if (ammoInMag <= 0 || sensorCamera == null)
            {
                return;
            }
            ammoInMag--;
            Ray ray = new Ray(sensorCamera.transform.position, sensorCamera.transform.forward);
            if (Physics.Raycast(ray, out RaycastHit hit, 100f))
            {
                Debug.DrawLine(ray.origin, hit.point, Color.red, 0.1f);
            }
        }

        private void TryReload()
        {
            if (ammoInMag >= magCapacity || ammoReserve <= 0)
            {
                return;
            }
            int needed = magCapacity - ammoInMag;
            int loaded = Mathf.Min(needed, ammoReserve);
            ammoInMag += loaded;
            ammoReserve -= loaded;
        }

        private void TryUseMedkit()
        {
            if (medkits <= 0 || health >= maxHealth)
            {
                return;
            }
            medkits--;
            health = Mathf.Min(maxHealth, health + 40f);
        }

        public void ApplyDamage(float amount)
        {
            if (amount <= 0f) return;
            float absorbed = Mathf.Min(armor, amount * 0.5f);
            armor -= absorbed;
            health = Mathf.Max(0f, health - (amount - absorbed));
        }

        public List<DetectedEntityDto> ScanVisibleEntities()
        {
            var results = new List<DetectedEntityDto>();
            Collider[] hits = Physics.OverlapSphere(transform.position, sensorRadius);
            foreach (var col in hits)
            {
                if (col.transform == transform) continue;
                string tag = col.gameObject.tag;
                string label = tag switch
                {
                    "Enemy" => "enemy",
                    "Teammate" => "teammate",
                    "Loot" => "loot",
                    "Objective" => "objective",
                    "Cover" => "cover",
                    _ => "obstacle"
                };
                float dist = Vector3.Distance(transform.position, col.transform.position);
                results.Add(new DetectedEntityDto
                {
                    entity_id = col.gameObject.name,
                    label = label,
                    confidence = 0.95f,
                    distance_m = dist,
                    position = new Vector3Dto(col.transform.position.x, col.transform.position.y, col.transform.position.z)
                });
            }
            return results;
        }
    }
}
