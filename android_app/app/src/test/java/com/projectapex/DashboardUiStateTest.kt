package com.projectapex

import com.projectapex.network.TrainingEpisodeDto
import com.projectapex.ui.ApexDashboardViewModel
import org.junit.Assert.assertEquals
import org.junit.Test

class DashboardUiStateTest {
    @Test
    fun computeAnalytics_aggregatesRewardsAndCompletionRate() {
        val episodes = listOf(
            TrainingEpisodeDto(1, 2, "MULTIPLAYER", 60.0f, 200, true, "ppo-v0.2", "2026-12-11T00:00:00Z"),
            TrainingEpisodeDto(2, 1, "MULTIPLAYER", 20.0f, 300, false, "ppo-v0.1", "2026-12-11T00:00:00Z")
        )
        val summary = ApexDashboardViewModel.computeAnalytics(episodes)
        assertEquals(2, summary.totalEpisodes)
        assertEquals(40.0f, summary.meanReward, 0.01f)
        assertEquals(50.0f, summary.completionRatePct, 0.01f)
        assertEquals("ppo-v0.2", summary.latestModelVersion)
    }
}
