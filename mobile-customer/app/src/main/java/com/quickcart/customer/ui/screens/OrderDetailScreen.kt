package com.quickcart.customer.ui.screens

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.OutlinedButton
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
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.domain.CartDisplay
import com.quickcart.customer.ui.components.SimulatedTrackingBanner
import com.quickcart.customer.ui.theme.CustomerColors
import com.quickcart.customer.viewmodel.OrderDetailViewModel
import com.quickcart.customer.viewmodel.orderDetailViewModelFactory

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun OrderDetailScreen(
    api: ApiClient,
    orderId: String,
    onBack: () -> Unit,
    onReordered: () -> Unit,
) {
    val viewModel: OrderDetailViewModel = viewModel(factory = orderDetailViewModelFactory(api, orderId))
    val state by viewModel.state.collectAsState()

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Order") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
            )
        },
    ) { inner ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(inner)
                .padding(16.dp)
                .verticalScroll(rememberScrollState()),
        ) {
            if (state.loading) {
                CircularProgressIndicator()
                return@Column
            }
            state.error?.let { Text(it, color = CustomerColors.Danger) }
            state.message?.let { Text(it, color = CustomerColors.Lime) }
            val order = state.order ?: return@Column
            Text(order.status.replace('_', ' '), style = MaterialTheme.typography.headlineMedium)
            order.payment?.let {
                Text(
                    "Payment ${it.method} · ${it.status}",
                    style = MaterialTheme.typography.bodyMedium,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
            Text(
                "Total ${CartDisplay.formatInr(order.total)}",
                style = MaterialTheme.typography.titleLarge,
                modifier = Modifier.padding(top = 4.dp),
            )
            if (viewModel.canCancel()) {
                Button(
                    onClick = viewModel::cancel,
                    enabled = !state.acting,
                    modifier = Modifier.fillMaxWidth().padding(top = 12.dp),
                ) { Text("Cancel order") }
            }
            OutlinedButton(
                onClick = { viewModel.reorder(onReordered) },
                enabled = !state.acting,
                modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
            ) { Text("Reorder") }
            order.items.forEach { line ->
                Text(
                    "${line.productName} × ${line.quantity}",
                    style = MaterialTheme.typography.bodyLarge,
                    modifier = Modifier.padding(top = 4.dp),
                )
            }
            state.tracking?.let { tracking ->
                if (tracking.isSimulated) {
                    SimulatedTrackingBanner(modifier = Modifier.padding(top = 16.dp))
                }
                Text("Tracking timeline", style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 12.dp))
                tracking.events.forEach { event ->
                    Card(modifier = Modifier.fillMaxWidth().padding(top = 8.dp)) {
                        Column(Modifier.padding(12.dp)) {
                            Text(event.status.replace('_', ' '), style = MaterialTheme.typography.titleMedium)
                            event.note?.let { Text(it, style = MaterialTheme.typography.bodyMedium) }
                            Text(
                                event.createdAt.take(19).replace('T', ' '),
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            if (event.isSimulated) {
                                Text(
                                    "Simulated event",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = CustomerColors.Coral,
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}