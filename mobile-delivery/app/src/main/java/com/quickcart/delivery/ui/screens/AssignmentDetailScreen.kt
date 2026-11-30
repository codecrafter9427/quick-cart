package com.quickcart.delivery.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.quickcart.delivery.data.ApiClient
import com.quickcart.delivery.domain.PartnerStatusActions
import com.quickcart.delivery.ui.components.DangerOpsButton
import com.quickcart.delivery.ui.components.PrimaryOpsButton
import com.quickcart.delivery.ui.components.SecondaryOpsButton
import com.quickcart.delivery.ui.components.SimulatedTrackingBanner
import com.quickcart.delivery.ui.theme.DeliveryColors
import com.quickcart.delivery.util.openDeliveryLocation
import com.quickcart.delivery.viewmodel.AssignmentDetailViewModel
import com.quickcart.delivery.viewmodel.assignmentDetailViewModelFactory

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AssignmentDetailScreen(
    api: ApiClient,
    assignmentId: String,
    onBack: () -> Unit,
    onRejectedOrDone: () -> Unit,
) {
    val viewModel: AssignmentDetailViewModel = viewModel(
        key = assignmentId,
        factory = assignmentDetailViewModelFactory(api, assignmentId),
    )
    val state by viewModel.state.collectAsState()
    val detail = state.detail
    val context = LocalContext.current
    val nextStatus = viewModel.nextStatus

    LaunchedEffect(state.statusMessage) {
        if (state.statusMessage != null) {
            onRejectedOrDone()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Assignment") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
            )
        },
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            SimulatedTrackingBanner()

            if (state.loading && detail == null) {
                CircularProgressIndicator()
                return@Column
            }

            if (detail == null) {
                Text(state.error ?: "Assignment not found", color = DeliveryColors.Danger)
                return@Column
            }

            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text(
                        text = PartnerStatusActions.formatStatusLabel(detail.status),
                        style = MaterialTheme.typography.titleLarge,
                        color = DeliveryColors.Accent,
                    )
                    Text(
                        text = detail.order.address.formatted(),
                        style = MaterialTheme.typography.bodyLarge,
                        modifier = Modifier.padding(top = 8.dp),
                    )
                    if (!detail.order.deliveryInstructions.isNullOrBlank()) {
                        Text(
                            text = "Instructions: ${detail.order.deliveryInstructions}",
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.padding(top = 8.dp),
                        )
                    }
                    Text(
                        text = "Order total: ₹${detail.order.total}",
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.padding(top = 8.dp),
                    )
                }
            }

            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text("Items", style = MaterialTheme.typography.titleMedium)
                    detail.order.items.forEach { item ->
                        Text(
                            text = "· ${item.productName} × ${item.quantity} ${item.unitLabel}",
                            style = MaterialTheme.typography.bodyLarge,
                            modifier = Modifier.padding(top = 6.dp),
                        )
                    }
                }
            }

            SecondaryOpsButton(
                text = "Open in Maps",
                onClick = {
                    openDeliveryLocation(
                        context,
                        detail.order.address,
                        detail.order.mapsGeoIntentUrl,
                    )
                },
            )

            if (PartnerStatusActions.isOffered(detail.status)) {
                PrimaryOpsButton(
                    text = "Accept assignment",
                    onClick = { viewModel.accept() },
                    enabled = !state.actionInFlight,
                )
                DangerOpsButton(
                    text = "Reject assignment",
                    onClick = { viewModel.reject() },
                    enabled = !state.actionInFlight,
                )
            } else if (nextStatus != null && !detail.status.equals("completed", ignoreCase = true)) {
                PrimaryOpsButton(
                    text = PartnerStatusActions.actionLabel(nextStatus),
                    onClick = { viewModel.advanceStatus() },
                    enabled = !state.actionInFlight,
                )
            }

            if (state.error != null) {
                Text(text = state.error!!, color = DeliveryColors.Danger)
            }
            if (state.actionInFlight) {
                CircularProgressIndicator(modifier = Modifier.padding(8.dp))
            }

            if (detail.status.equals("completed", ignoreCase = true) ||
                detail.order.status.equals("delivered", ignoreCase = true)
            ) {
                Text(
                    text = "Delivery complete",
                    style = MaterialTheme.typography.titleMedium,
                    color = DeliveryColors.AccentBright,
                )
            }
        }
    }
}