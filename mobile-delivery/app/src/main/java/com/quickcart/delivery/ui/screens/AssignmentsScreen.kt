package com.quickcart.delivery.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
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
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.quickcart.delivery.data.ApiClient
import com.quickcart.delivery.data.AssignmentDetail
import com.quickcart.delivery.domain.PartnerStatusActions
import com.quickcart.delivery.ui.theme.DeliveryColors
import com.quickcart.delivery.viewmodel.AssignmentsViewModel
import com.quickcart.delivery.viewmodel.assignmentsViewModelFactory

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AssignmentsScreen(
    api: ApiClient,
    onBack: () -> Unit,
    onOpenDetail: (assignmentId: String) -> Unit,
) {
    val viewModel: AssignmentsViewModel = viewModel(factory = assignmentsViewModelFactory(api))
    val state by viewModel.state.collectAsState()

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Assignments") },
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
                .padding(horizontal = 16.dp),
        ) {
            if (state.loading) {
                CircularProgressIndicator(modifier = Modifier.padding(24.dp))
            } else if (state.error != null) {
                Text(
                    text = state.error!!,
                    color = DeliveryColors.Danger,
                    modifier = Modifier.padding(16.dp),
                )
            } else if (state.items.isEmpty()) {
                Text(
                    text = "No offered or active assignments. Ask admin to assign an order.",
                    style = MaterialTheme.typography.bodyLarge,
                    modifier = Modifier.padding(16.dp),
                )
            } else {
                LazyColumn(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    items(state.items, key = { it.id }) { item ->
                        AssignmentRow(item = item, onClick = { onOpenDetail(item.id) })
                    }
                }
            }
        }
    }
}

@Composable
private fun AssignmentRow(item: AssignmentDetail, onClick: () -> Unit) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp),
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            Text(
                text = PartnerStatusActions.formatStatusLabel(item.status),
                style = MaterialTheme.typography.titleMedium,
                color = DeliveryColors.Accent,
            )
            Text(
                text = item.order.address.formatted(),
                style = MaterialTheme.typography.bodyLarge,
                modifier = Modifier.padding(top = 6.dp),
            )
            Text(
                text = "Order ${PartnerStatusActions.formatStatusLabel(item.order.status)} · ₹${item.order.total}",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 4.dp),
            )
        }
    }
}