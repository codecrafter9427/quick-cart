package com.quickcart.customer.ui.screens

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.domain.CartDisplay
import com.quickcart.customer.ui.components.LimeButton
import com.quickcart.customer.ui.theme.CustomerColors
import com.quickcart.customer.viewmodel.CheckoutViewModel
import com.quickcart.customer.viewmodel.checkoutViewModelFactory

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CheckoutScreen(
    api: ApiClient,
    onBack: () -> Unit,
    onOrderPlaced: (orderId: String) -> Unit,
) {
    val viewModel: CheckoutViewModel = viewModel(factory = checkoutViewModelFactory(api))
    val state by viewModel.state.collectAsState()

    LaunchedEffect(state.placedOrderId) {
        state.placedOrderId?.let { id ->
            onOrderPlaced(id)
            viewModel.consumePlaced()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Checkout") },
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
            Text("Delivery address", style = MaterialTheme.typography.titleMedium)
            if (state.addresses.isEmpty()) {
                Text("No saved addresses — seed demo customer or add via API.", modifier = Modifier.padding(top = 8.dp))
            } else {
                state.addresses.forEach { addr ->
                    RowSelectableAddress(
                        selected = addr.id == state.selectedAddressId,
                        label = "${addr.label} · ${addr.line1}, ${addr.city}",
                        onSelect = { viewModel.selectAddress(addr.id) },
                    )
                }
            }
            Text("Payment", style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 16.dp))
            PaymentOption("cod", "Cash on delivery (COD)", state.paymentMethod, viewModel::setPayment)
            PaymentOption(
                "simulated_online",
                "Simulated online payment",
                state.paymentMethod,
                viewModel::setPayment,
            )
            state.cart?.let { cart ->
                Text(
                    "Order total ${CartDisplay.formatInr(cart.totals.total)}",
                    style = MaterialTheme.typography.titleLarge,
                    modifier = Modifier.padding(top = 16.dp),
                )
            }
            Text(
                "Places order with Idempotency-Key header (UUID).",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 4.dp),
            )
            LimeButton(
                text = if (state.placing) "Placing…" else "Place order",
                onClick = viewModel::placeOrder,
                enabled = !state.placing && state.selectedAddressId != null,
                modifier = Modifier.padding(top = 16.dp),
            )
        }
    }
}

@Composable
private fun RowSelectableAddress(selected: Boolean, label: String, onSelect: () -> Unit) {
    androidx.compose.foundation.layout.Row(
        modifier = Modifier
            .fillMaxWidth()
            .selectable(selected = selected, onClick = onSelect)
            .padding(vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        RadioButton(selected = selected, onClick = onSelect)
        Text(label, style = MaterialTheme.typography.bodyLarge)
    }
}

@Composable
private fun PaymentOption(
    value: String,
    label: String,
    selected: String,
    onSelect: (String) -> Unit,
) {
    androidx.compose.foundation.layout.Row(
        modifier = Modifier
            .fillMaxWidth()
            .selectable(selected = selected == value, onClick = { onSelect(value) })
            .padding(vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        RadioButton(selected = selected == value, onClick = { onSelect(value) })
        Text(label)
    }
}