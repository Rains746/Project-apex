package com.projectapex.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ApexDashboardScreen(viewModel: ApexDashboardViewModel) {
    val state by viewModel.uiState.collectAsState()
    var selectedTab by remember { mutableIntStateOf(0) }
    val tabs = listOf("Monitor", "Decisions", "Training", "Settings")

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Project APEX • Autonomous FPS Agent", fontWeight = FontWeight.Bold) }
            )
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
        ) {
            TabRow(selectedTabIndex = selectedTab) {
                tabs.forEachIndexed { index, title ->
                    Tab(
                        selected = selectedTab == index,
                        onClick = { selectedTab = index },
                        text = { Text(title) }
                    )
                }
            }

            state.errorMessage?.let { err ->
                Card(
                    colors = CardDefaults.cardColors(containerColor = Color(0xFF4A1515)),
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(12.dp)
                ) {
                    Text(
                        text = "Backend Notice: $err",
                        color = Color.White,
                        modifier = Modifier.padding(12.dp)
                    )
                }
            }

            when (selectedTab) {
                0 -> MonitorTab(state, viewModel)
                1 -> DecisionsTab(state)
                2 -> TrainingTab(state)
                3 -> SettingsTab(state, viewModel)
            }
        }
    }
}

@Composable
private fun MonitorTab(state: DashboardUiState, viewModel: ApexDashboardViewModel) {
    val s = state.status
    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Agent Status", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Text("Connection: ${if (state.isConnected) "ONLINE" else "OFFLINE"}")
                    Text("Lifecycle: ${s?.lifecycleState ?: "UNKNOWN"}")
                    Text("Mode: ${s?.mode ?: state.selectedMode}")
                    Text("Objective: ${s?.currentObjective ?: state.objectiveInput}")
                    Text("Emergency Stop: ${if (s?.emergencyStopActive == true) "ACTIVE" else "CLEAR"}")
                }
            }
        }

        item {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Health & Resources", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    val health = (s?.health ?: 100f) / 100f
                    val armor = (s?.armor ?: 100f) / 100f
                    Text("Health: ${s?.health?.toInt() ?: 100}/100")
                    LinearProgressIndicator(progress = { health.coerceIn(0f, 1f) }, modifier = Modifier.fillMaxWidth())
                    Text("Armor: ${s?.armor?.toInt() ?: 100}/100")
                    LinearProgressIndicator(progress = { armor.coerceIn(0f, 1f) }, modifier = Modifier.fillMaxWidth())
                    Text("Ammo: ${s?.ammoInMag ?: 30} / ${s?.ammoReserve ?: 120}")
                }
            }
        }

        item {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("AI Subsystems", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Text("Visual Perception: ${s?.perceptionStatus ?: "READY"}")
                    Text("Decision Engine (Groq + Local): ${s?.decisionEngineStatus ?: "READY"}")
                    Text("Navigation (A*): ${s?.navigationStatus ?: "READY"}")
                    Text("Autonomous Controller: ${s?.controllerStatus ?: "READY"}")
                }
            }
        }

        item {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = { viewModel.startAgent() }, modifier = Modifier.weight(1f)) {
                        Text("Start")
                    }
                    OutlinedButton(onClick = { viewModel.pauseAgent() }, modifier = Modifier.weight(1f)) {
                        Text("Pause")
                    }
                    OutlinedButton(onClick = { viewModel.stopAgent() }, modifier = Modifier.weight(1f)) {
                        Text("Stop")
                    }
                }
                Button(
                    onClick = { viewModel.emergencyStop() },
                    colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFB71C1C)),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("EMERGENCY STOP", color = Color.White, fontWeight = FontWeight.Bold)
                }
            }
        }
    }
}

@Composable
private fun DecisionsTab(state: DashboardUiState) {
    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        if (state.decisions.isEmpty()) {
            item { Text("No tactical decisions recorded yet.", modifier = Modifier.padding(8.dp)) }
        }
        items(state.decisions) { entry ->
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text(
                        "${entry.directive.strategy} • Risk: ${entry.directive.riskLevel}",
                        fontWeight = FontWeight.Bold
                    )
                    Text("Source: ${entry.source} (${entry.latencyMs.toInt()} ms)")
                    Text("Objective: ${entry.directive.targetObjective}")
                    Text(entry.directive.reasoning, style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }
}

@Composable
private fun TrainingTab(state: DashboardUiState) {
    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        item {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("PPO Training & Analytics", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Text("Episodes Logged: ${state.analytics.totalEpisodes}")
                    Text("Mean Reward: ${"%.2f".format(state.analytics.meanReward)}")
                    Text("Mission Completion: ${"%.1f".format(state.analytics.completionRatePct)}%")
                    Text("Latest Model: ${state.analytics.latestModelVersion}")
                }
            }
        }
        items(state.episodes) { ep ->
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp)) {
                    Text("Episode #${ep.episodeNumber} (${ep.mode})", fontWeight = FontWeight.Bold)
                    Text("Reward: ${"%.2f".format(ep.totalReward)} | Steps: ${ep.steps} | Completed: ${ep.missionCompleted}")
                    Text("Model: ${ep.modelVersion}", style = MaterialTheme.typography.bodySmall)
                }
            }
        }
    }
}

@Composable
private fun SettingsTab(state: DashboardUiState, viewModel: ApexDashboardViewModel) {
    var url by remember(state.baseUrl) { mutableStateOf(state.baseUrl) }
    var token by remember(state.apiToken) { mutableStateOf(state.apiToken) }
    var mode by remember(state.selectedMode) { mutableStateOf(state.selectedMode) }
    var objective by remember(state.objectiveInput) { mutableStateOf(state.objectiveInput) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text("Backend & Simulation Config", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
        OutlinedTextField(value = url, onValueChange = { url = it }, label = { Text("Backend URL") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(value = token, onValueChange = { token = it }, label = { Text("API Bearer Token") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(value = objective, onValueChange = { objective = it }, label = { Text("Default Objective") }, modifier = Modifier.fillMaxWidth())

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(selected = mode == "MULTIPLAYER", onClick = { mode = "MULTIPLAYER" }, label = { Text("Multiplayer") })
            FilterChip(selected = mode == "BATTLE_ROYALE", onClick = { mode = "BATTLE_ROYALE" }, label = { Text("Battle Royale") })
        }

        Spacer(modifier = Modifier.height(4.dp))
        Button(
            onClick = { viewModel.updateSettings(url, token, mode, objective) },
            modifier = Modifier.fillMaxWidth()
        ) {
            Text("Apply & Reconnect")
        }
    }
}
