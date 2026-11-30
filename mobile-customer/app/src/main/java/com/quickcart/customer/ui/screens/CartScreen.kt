package com.quickcart.customer.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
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
import com.quickcart.customer.viewmodel.CartViewModel
import com.quickcart.customer.viewmodel.cartViewModelFactory

@Composable
fun CartScreen(
    api: ApiClient,
    onCheckout: () -> Unit,
    onCartChanged: () -> Unit,
    padding: PaddingValues,
) {
    val viewModel: CartViewModel = viewModel(factory = cartViewModelFactory(api))
    val state by viewModel.state.collectAsState()

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(padding)
            .padding(horizontal = 16.dp),
    ) {
        Text("Your cart", style = MaterialTheme.typography.headlineMedium, modifier = Modifier.padding(vertical = 8.dp))
        if (state.loading) {
            CircularProgressIndicator()
            return
        }
        state.error?.let { Text(it, color = CustomerColors.Danger) }
        val cart = state.cart
        if (cart == null || cart.items.isEmpty()) {
            Text("Cart is empty — browse Home or Search.", style = MaterialTheme.typography.bodyLarge)
            return
        }
        OutlinedTextField(
            value = state.couponDraft,
            onValueChange = viewModel::onCouponChange,
            label = { Text("Coupon (try WELCOME50)") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
            trailingIcon = {
                TextButton(onClick = viewModel::applyCoupon) { Text("Apply") }
            },
        )
        LazyColumn(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(8.dp),
            contentPadding = PaddingValues(vertical = 12.dp),
        ) {
            items(cart.items, key = { it.productId }) { line ->
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(12.dp)) {
                        Text(line.productName, style = MaterialTheme.typography.titleMedium)
                        Text(
                            "${CartDisplay.formatInr(line.unitPrice)} × ${line.quantity} = ${CartDisplay.formatInr(line.lineTotal)}",
                            style = MaterialTheme.typography.bodyMedium,
                        )
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            modifier = Modifier.padding(top = 8.dp),
                        ) {
                            TextButton(
                                onClick = {
                                    viewModel.setQuantity(line.productId, line.quantity - 1)
                                    onCartChanged()
                                },
                            ) { Text("−") }
                            Text("${line.quantity}")
                            TextButton(
                                onClick = {
                                    viewModel.setQuantity(line.productId, line.quantity + 1)
                                    onCartChanged()
                                },
                            ) { Text("+") }
                        }
                    }
                }
            }
        }
        val t = cart.totals
        Column(Modifier.padding(bottom = 12.dp)) {
            Text("Subtotal ${CartDisplay.formatInr(t.subtotal)}", style = MaterialTheme.typography.bodyMedium)
            if (t.discountAmount != "0" && t.discountAmount != "0.00") {
                Text("Discount −${CartDisplay.formatInr(t.discountAmount)}", color = CustomerColors.Success)
            }
            Text("Delivery ${CartDisplay.formatInr(t.deliveryFee)} · Tax ${CartDisplay.formatInr(t.taxAmount)}")
            Text(
                "Total ${CartDisplay.formatInr(t.total)}",
                style = MaterialTheme.typography.titleLarge,
                modifier = Modifier.padding(top = 4.dp),
            )
            if (!t.minOrderMet) {
                Text("Minimum order not met", color = CustomerColors.Danger)
            }
        }
        LimeButton(
            text = "Proceed to checkout",
            onClick = onCheckout,
            enabled = t.minOrderMet && !state.mutating,
        )
    }
}