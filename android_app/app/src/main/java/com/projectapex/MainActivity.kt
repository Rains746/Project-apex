package com.projectapex

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import com.projectapex.ui.ApexDashboardScreen
import com.projectapex.ui.ApexDashboardViewModel

class MainActivity : ComponentActivity() {
    private val viewModel: ApexDashboardViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme(colorScheme = darkColorScheme()) {
                ApexDashboardScreen(viewModel = viewModel)
            }
        }
    }
}
