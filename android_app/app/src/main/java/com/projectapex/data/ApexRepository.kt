package com.projectapex.data

import com.projectapex.network.AgentStartRequestDto
import com.projectapex.network.AgentStatusDto
import com.projectapex.network.ApexNetworkClient
import com.projectapex.network.DecisionLogDto
import com.projectapex.network.EmergencyStopRequestDto
import com.projectapex.network.TrainingEpisodeDto

class ApexRepository(
    private var baseUrl: String,
    private var apiToken: String
) {
    private var api = ApexNetworkClient.createService(baseUrl, apiToken)

    fun updateConnection(newBaseUrl: String, newApiToken: String) {
        baseUrl = newBaseUrl.trim()
        apiToken = newApiToken.trim()
        api = ApexNetworkClient.createService(baseUrl, apiToken)
    }

    suspend fun fetchStatus(): AgentStatusDto = api.getStatus()

    suspend fun start(mode: String, objective: String): AgentStatusDto =
        api.startAgent(AgentStartRequestDto(mode = mode, objective = objective))

    suspend fun pause(): AgentStatusDto = api.pauseAgent()

    suspend fun stop(): AgentStatusDto = api.stopAgent()

    suspend fun emergencyStop(reason: String): AgentStatusDto =
        api.emergencyStop(EmergencyStopRequestDto(reason = reason))

    suspend fun fetchDecisions(): List<DecisionLogDto> = api.getDecisions(limit = 25)

    suspend fun fetchTrainingEpisodes(): List<TrainingEpisodeDto> = api.getTrainingEpisodes(limit = 50)
}
