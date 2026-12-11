package com.projectapex.network

import com.google.gson.annotations.SerializedName

data class AgentStatusDto(
    @SerializedName("session_id") val sessionId: String?,
    @SerializedName("lifecycle_state") val lifecycleState: String,
    val mode: String,
    @SerializedName("emergency_stop_active") val emergencyStopActive: Boolean,
    @SerializedName("perception_status") val perceptionStatus: String,
    @SerializedName("decision_engine_status") val decisionEngineStatus: String,
    @SerializedName("navigation_status") val navigationStatus: String,
    @SerializedName("controller_status") val controllerStatus: String,
    @SerializedName("current_objective") val currentObjective: String,
    val health: Float,
    val armor: Float,
    @SerializedName("ammo_in_mag") val ammoInMag: Int,
    @SerializedName("ammo_reserve") val ammoReserve: Int,
    @SerializedName("updated_at") val updatedAt: String
)

data class AgentStartRequestDto(
    val mode: String,
    @SerializedName("simulator_endpoint") val simulatorEndpoint: String = "ws://127.0.0.1:8000/ws/simulator",
    val objective: String
)

data class EmergencyStopRequestDto(
    val reason: String
)

data class TacticalDirectiveDto(
    val strategy: String,
    val priority: Int,
    @SerializedName("target_objective") val targetObjective: String,
    @SerializedName("risk_level") val riskLevel: String,
    val reasoning: String,
    val confidence: Float
)

data class DecisionLogDto(
    val id: Int?,
    @SerializedName("session_id") val sessionId: String,
    val source: String,
    val directive: TacticalDirectiveDto,
    @SerializedName("latency_ms") val latencyMs: Float,
    @SerializedName("created_at") val createdAt: String
)

data class TrainingEpisodeDto(
    val id: Int,
    @SerializedName("episode_number") val episodeNumber: Int,
    val mode: String,
    @SerializedName("total_reward") val totalReward: Float,
    val steps: Int,
    @SerializedName("mission_completed") val missionCompleted: Boolean,
    @SerializedName("model_version") val modelVersion: String,
    @SerializedName("created_at") val createdAt: String
)
