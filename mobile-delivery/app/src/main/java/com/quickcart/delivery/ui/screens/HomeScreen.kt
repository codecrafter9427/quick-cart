package com.quickcart.delivery.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.quickcart.delivery.data.ApiClient
import com.quickcart.delivery.ui.components.PrimaryOpsButton
import com.quickcart.delivery.ui.components.SecondaryOpsButton
import com.quickcart.delivery.ui.components.SimulatedTrackingBanner
import com.quickcart.delivery.ui.theme.DeliveryColors
import com.quickcart.delivery.viewmodel.HomeViewModel
import com.quickcart.delivery.viewmodel.homeViewModelFactory

@Composable
fun HomeScreen(
    api: ApiClient,
    displayName: String,
    onOpenAssignments: () -> Unit,
    onOpenHistory: () -> Unit,
    onOpenProfile: () -> Unit,
    onSignOut: () -> Unit,
) {
    val viewModel: HomeViewModel = viewModel(factory = homeViewModelFactory(api))
    val state by viewModel.state.collectAsState()
    val profile = state.profile

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Text(
            text = "Hello, ${profile?.displayName ?: displayName}",
            style = MaterialTheme.typography.headlineMedium,
        )
        SimulatedTrackingBanner()

        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        ) {
            Column(modifier = Modifier.padding(20.dp)) {
                if (state.loading && profile == null) {
                    CircularProgressIndicator()
                } else if (profile != null) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = if (profile.isAvailable) "You are online" else "You are offline",
                                style = MaterialTheme.typography.titleLarge,
                                color = if (profile.isAvailable) DeliveryColors.Accent else DeliveryColors.Muted,
                            )
                            Text(
                                text = "Toggle PATCH /delivery/me/availability",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        Switch(
                            checked = profile.isAvailable,
                            onCheckedChange = { viewModel.setAvailability(it) },
                            enabled = !state.togglingAvailability,
                        )
                    }
                    Text(
                        text = "Earnings: ₹${profile.earningsSummary.totalEarningsInr} " +
                            "(${profile.earningsSummary.completedDeliveries} completed)",
                        style = MaterialTheme.typography.bodyLarge,
                        modifier = Modifier.padding(top = 16.dp),
                    )
                    Text(
                        text = profile.earningsSummary.note,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(top = 6.dp),
                    )
                }
                if (state.error != null) {
                    Text(
                        text = state.error!!,
                        color = DeliveryColors.Danger,
                        modifier = Modifier.padding(top = 8.dp),
                    )
                }
            }
        }

        PrimaryOpsButton(
            text = "Active assignments",
            onClick = onOpenAssignments,
        )
        SecondaryOpsButton(text = "Delivery history", onClick = onOpenHistory)
        SecondaryOpsButton(text = "Profile", onClick = onOpenProfile)
        SecondaryOpsButton(text = "Sign out", onClick = onSignOut)
    }
}