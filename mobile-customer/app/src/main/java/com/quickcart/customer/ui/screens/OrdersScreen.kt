package com.quickcart.customer.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.domain.CartDisplay
import com.quickcart.customer.ui.theme.CustomerColors
import com.quickcart.customer.viewmodel.OrdersViewModel
import com.quickcart.customer.viewmodel.ordersViewModelFactory

@Composable
fun OrdersScreen(
    api: ApiClient,
    onOpenOrder: (String) -> Unit,
    padding: PaddingValues,
) {
    val viewModel: OrdersViewModel = viewModel(factory = ordersViewModelFactory(api))
    val state by viewModel.state.collectAsState()

    if (state.loading) {
        CircularProgressIndicator(modifier = Modifier.padding(24.dp))
        return
    }
    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(padding),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        item { Text("Orders", style = MaterialTheme.typography.headlineMedium) }
        state.error?.let { item { Text(it, color = CustomerColors.Danger) } }
        if (state.orders.isEmpty()) {
            item { Text("No orders yet — checkout from Cart.") }
        }
        items(state.orders, key = { it.id }) { order ->
            Card(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { onOpenOrder(order.id) },
            ) {
                Column(Modifier.padding(14.dp)) {
                    Text(order.status.replace('_', ' ').uppercase(), style = MaterialTheme.typography.labelLarge)
                    Text(
                        CartDisplay.formatInr(order.total),
                        style = MaterialTheme.typography.titleMedium,
                        modifier = Modifier.padding(top = 4.dp),
                    )
                    Text(
                        order.placedAt.take(19).replace('T', ' '),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}