package com.projectapex.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.projectapex.data.ApexRepository
import com.projectapex.network.AgentStatusDto
import com.projectapex.network.DecisionLogDto
import com.projectapex.network.TrainingEpisodeDto
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

data class AnalyticsSummary(
    val totalEpisodes: Int = 0,
    val meanReward: Float = 0f,
    val completionRatePct: Float = 0f,
    val latestModelVersion: String = "N/A"
)

data class DashboardUiState(
    val baseUrl: String = "http://127.0.0.1:8000",
    val apiToken: String = "apex-dev-token-change-in-prod",
    val selectedMode: String = "MULTIPLAYER",
    val objectiveInput: String = "Secure primary zone",
    val status: AgentStatusDto? = null,
    val decisions: List<DecisionLogDto> = emptyList(),
    val episodes: List<TrainingEpisodeDto> = emptyList(),
    val analytics: AnalyticsSummary = AnalyticsSummary(),
    val isConnected: Boolean = false,
    val errorMessage: String? = null
)

class ApexDashboardViewModel : ViewModel() {
    private val repository = ApexRepository(
        baseUrl = "http://127.0.0.1:8000",
        apiToken = "apex-dev-token-change-in-prod"
    )

    private val _uiState = MutableStateFlow(DashboardUiState())
    val uiState: StateFlow<DashboardUiState> = _uiState.asStateFlow()

    init {
        startPollingLoop()
    }

    private fun startPollingLoop() {
        viewModelScope.launch {
            while (isActive) {
                refreshAll()
                delay(2000L)
            }
        }
    }

    fun updateSettings(baseUrl: String, apiToken: String, mode: String, objective: String) {
        repository.updateConnection(baseUrl, apiToken)
        _uiState.update {
            it.copy(
                baseUrl = baseUrl,
                apiToken = apiToken,
                selectedMode = mode,
                objectiveInput = objective,
                errorMessage = null
            )
        }
        viewModelScope.launch { refreshAll() }
    }

    fun refreshAll() {
        viewModelScope.launch {
            try {
                val status = repository.fetchStatus()
                val decisions = repository.fetchDecisions()
                val episodes = repository.fetchTrainingEpisodes()
                _uiState.update {
                    it.copy(
                        status = status,
                        decisions = decisions,
                        episodes = episodes,
                        analytics = computeAnalytics(episodes),
                        isConnected = true,
                        errorMessage = null
                    )
                }
            } catch (e: Exception) {
                _uiState.update {
                    it.copy(isConnected = false, errorMessage = e.localizedMessage ?: "Connection failed")
                }
            }
        }
    }

    fun startAgent() = executeControl {
        repository.start(_uiState.value.selectedMode, _uiState.value.objectiveInput)
    }

    fun pauseAgent() = executeControl { repository.pause() }

    fun stopAgent() = executeControl { repository.stop() }

    fun emergencyStop() = executeControl {
        repository.emergencyStop("Operator triggered Emergency Stop from Android Dashboard")
    }

    private fun executeControl(block: suspend () -> AgentStatusDto) {
        viewModelScope.launch {
            try {
                val updated = block()
                _uiState.update { it.copy(status = updated, isConnected = true, errorMessage = null) }
            } catch (e: Exception) {
                _uiState.update { it.copy(errorMessage = e.localizedMessage ?: "Action failed") }
            }
        }
    }

    companion object {
        fun computeAnalytics(episodes: List<TrainingEpisodeDto>): AnalyticsSummary {
            if (episodes.isEmpty()) return AnalyticsSummary()
            val meanReward = episodes.map { it.totalReward }.average().toFloat()
            val completed = episodes.count { it.missionCompleted }
            val rate = (completed.toFloat() / episodes.size.toFloat()) * 100f
            return AnalyticsSummary(
                totalEpisodes = episodes.size,
                meanReward = meanReward,
                completionRatePct = rate,
                latestModelVersion = episodes.first().modelVersion
            )
        }
    }
}
