package com.quickcart.customer.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.ui.components.ProductCard
import com.quickcart.customer.ui.theme.CustomerColors
import com.quickcart.customer.viewmodel.CategoryViewModel
import com.quickcart.customer.viewmodel.categoryViewModelFactory

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CategoryScreen(
    api: ApiClient,
    categoryId: String,
    categoryName: String,
    onBack: () -> Unit,
    onOpenProduct: (String) -> Unit,
) {
    val viewModel: CategoryViewModel = viewModel(factory = categoryViewModelFactory(api, categoryId))
    val state by viewModel.state.collectAsState()

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(categoryName) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
            )
        },
    ) { inner ->
        if (state.loading) {
            CircularProgressIndicator(modifier = Modifier.padding(24.dp))
            return@Scaffold
        }
        state.error?.let {
            Text(it, color = CustomerColors.Danger, modifier = Modifier.padding(16.dp))
        }
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(inner),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items(state.products) { product ->
                ProductCard(product, onClick = { onOpenProduct(product.id) })
            }
        }
    }
}