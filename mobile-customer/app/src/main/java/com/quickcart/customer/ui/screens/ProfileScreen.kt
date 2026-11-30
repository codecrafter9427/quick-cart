package com.quickcart.customer.ui.screens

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
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.ui.theme.CustomerColors
import com.quickcart.customer.viewmodel.ProfileViewModel
import com.quickcart.customer.viewmodel.profileViewModelFactory

@Composable
fun ProfileScreen(
    api: ApiClient,
    displayName: String,
    onSignOut: () -> Unit,
    padding: PaddingValues,
) {
    val viewModel: ProfileViewModel = viewModel(factory = profileViewModelFactory(api))
    val state by viewModel.state.collectAsState()

    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(padding),
        contentPadding = PaddingValues(16.dp),
    ) {
        item {
            Text("Profile", style = MaterialTheme.typography.headlineMedium)
            Text(displayName, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 4.dp))
            Text(
                "Saved addresses (read-only in MVP)",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 12.dp, bottom = 8.dp),
            )
        }
        if (state.loading) {
            item { CircularProgressIndicator() }
        }
        state.error?.let { item { Text(it, color = CustomerColors.Danger) } }
        items(state.addresses) { addr ->
            Card(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
                Column(Modifier.padding(12.dp)) {
                    Text(addr.label, style = MaterialTheme.typography.titleMedium)
                    Text("${addr.line1}, ${addr.city} ${addr.postalCode}")
                    if (addr.isDefault) {
                        Text("Default", color = CustomerColors.Lime, style = MaterialTheme.typography.labelLarge)
                    }
                }
            }
        }
        item {
            OutlinedButton(
                onClick = {
                    api.clearSession()
                    onSignOut()
                },
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 24.dp),
            ) {
                Text("Log out")
            }
        }
    }
}