package com.quickcart.customer.ui.screens

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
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
import com.quickcart.customer.ui.components.LimeButton
import com.quickcart.customer.ui.theme.CustomerColors
import com.quickcart.customer.viewmodel.ProductDetailViewModel
import com.quickcart.customer.viewmodel.productDetailViewModelFactory

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ProductDetailScreen(
    api: ApiClient,
    productId: String,
    onBack: () -> Unit,
    onCartChanged: () -> Unit,
) {
    val viewModel: ProductDetailViewModel = viewModel(factory = productDetailViewModelFactory(api, productId))
    val state by viewModel.state.collectAsState()

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Product") },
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
            val detail = state.detail ?: return@Column
            Text(detail.item.name, style = MaterialTheme.typography.headlineMedium)
            Text(detail.item.unitLabel, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(top = 4.dp))
            Text(
                CartDisplay.formatInr(detail.item.price),
                style = MaterialTheme.typography.titleLarge,
                color = CustomerColors.Lime,
                modifier = Modifier.padding(top = 8.dp),
            )
            Text(
                "In stock: ${detail.availableQuantity}",
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.padding(top = 4.dp),
            )
            detail.description?.let {
                Text(it, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.padding(top = 12.dp))
            }
            state.addMessage?.let {
                Text(it, color = CustomerColors.Success, modifier = Modifier.padding(top = 8.dp))
            }
            LimeButton(
                text = if (state.addInFlight) "Adding…" else "Add to cart",
                onClick = { viewModel.addToCart(onDone = onCartChanged) },
                enabled = !state.addInFlight,
                modifier = Modifier.padding(top = 16.dp),
            )
        }
    }
}