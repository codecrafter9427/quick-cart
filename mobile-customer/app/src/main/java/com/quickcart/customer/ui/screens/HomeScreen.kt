package com.quickcart.customer.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.ui.components.ProductCard
import com.quickcart.customer.ui.theme.CustomerColors
import com.quickcart.customer.viewmodel.HomeViewModel
import com.quickcart.customer.viewmodel.homeViewModelFactory

@Composable
fun HomeScreen(
    api: ApiClient,
    onOpenSearch: () -> Unit,
    onOpenCategory: (id: String, name: String) -> Unit,
    onOpenProduct: (id: String) -> Unit,
    padding: PaddingValues,
) {
    val viewModel: HomeViewModel = viewModel(factory = homeViewModelFactory(api))
    val state by viewModel.state.collectAsState()

    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(padding),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        item {
            val store = state.feed?.store
            Card(
                colors = CardDefaults.cardColors(containerColor = CustomerColors.LimeBright),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(Modifier.padding(16.dp)) {
                    Text("Delivering from", style = MaterialTheme.typography.bodyMedium)
                    Text(
                        text = store?.name ?: "QuickCart dark store",
                        style = MaterialTheme.typography.titleLarge,
                    )
                    Text(
                        text = store?.let { "~${it.deliveryEtaMinutes} min · ${it.addressText}" }
                            ?: "Start backend for live store ETA",
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.padding(top = 4.dp),
                    )
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(top = 8.dp)) {
                        items(state.stores) { choice ->
                            TextButton(onClick = { viewModel.selectStore(choice.id) }) {
                                Text(choice.code)
                            }
                        }
                    }
                }
            }
        }
        item {
            OutlinedTextField(
                value = "",
                onValueChange = {},
                readOnly = true,
                label = { Text("Search groceries…") },
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable(
                        interactionSource = MutableInteractionSource(),
                        indication = null,
                        onClick = onOpenSearch,
                    ),
            )
        }
        if (state.loading) {
            item { CircularProgressIndicator() }
        }
        state.error?.let { err ->
            item { Text(err, color = CustomerColors.Danger) }
        }
        state.feed?.let { feed ->
            item {
                Text("Categories", style = MaterialTheme.typography.titleMedium)
                LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(top = 8.dp)) {
                    items(feed.categories) { cat ->
                        Card(
                            modifier = Modifier
                                .clickable { onOpenCategory(cat.id, cat.name) },
                            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                        ) {
                            Text(cat.name, modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp))
                        }
                    }
                }
            }
            item {
                Text("Trending", style = MaterialTheme.typography.titleMedium)
            }
            items(feed.trending) { product ->
                ProductCard(product, onClick = { onOpenProduct(product.id) })
            }
        }
    }
}