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
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.SearchHistoryStore
import com.quickcart.customer.ui.components.ProductCard
import com.quickcart.customer.ui.theme.CustomerColors
import com.quickcart.customer.viewmodel.SearchViewModel
import com.quickcart.customer.viewmodel.searchViewModelFactory

@Composable
fun SearchScreen(
    api: ApiClient,
    history: SearchHistoryStore,
    onOpenProduct: (String) -> Unit,
    padding: PaddingValues,
) {
    val viewModel: SearchViewModel = viewModel(factory = searchViewModelFactory(api, history))
    val state by viewModel.state.collectAsState()

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(padding)
            .padding(16.dp),
    ) {
        OutlinedTextField(
            value = state.query,
            onValueChange = viewModel::onQueryChange,
            label = { Text("Search products") },
            modifier = Modifier.fillMaxWidth(),
            singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
            keyboardActions = KeyboardActions(onSearch = { viewModel.search() }),
        )
        if (state.suggestions.isNotEmpty()) {
            Column(Modifier.padding(top = 8.dp)) {
                state.suggestions.forEach { suggestion ->
                    Text(
                        text = suggestion,
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { viewModel.search(suggestion) }
                            .padding(vertical = 6.dp),
                        style = MaterialTheme.typography.bodyLarge,
                    )
                }
            }
        } else if (state.results.isEmpty() && !state.loading) {
            Text("Popular", style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 12.dp))
            state.popular.forEach { term ->
                Text(
                    text = term,
                    modifier = Modifier
                        .clickable { viewModel.search(term) }
                        .padding(vertical = 4.dp),
                    color = CustomerColors.Coral,
                )
            }
            if (state.history.isNotEmpty()) {
                Text("Recent", style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 12.dp))
                state.history.forEach { h ->
                    Text(
                        text = h,
                        modifier = Modifier
                            .clickable { viewModel.search(h) }
                            .padding(vertical = 4.dp),
                    )
                }
            }
        }
        if (state.loading) {
            CircularProgressIndicator(modifier = Modifier.padding(top = 16.dp))
        }
        state.error?.let { Text(it, color = CustomerColors.Danger, modifier = Modifier.padding(top = 8.dp)) }
        LazyColumn(
            contentPadding = PaddingValues(top = 12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
            modifier = Modifier
                .fillMaxSize()
                .weight(1f),
        ) {
            items(state.results) { product ->
                ProductCard(product, onClick = { onOpenProduct(product.id) })
            }
        }
    }
}