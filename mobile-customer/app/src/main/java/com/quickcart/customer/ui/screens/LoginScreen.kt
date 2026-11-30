package com.quickcart.customer.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.ui.components.LimeButton
import com.quickcart.customer.ui.theme.CustomerColors
import com.quickcart.customer.viewmodel.LoginViewModel
import com.quickcart.customer.viewmodel.loginViewModelFactory

@Composable
fun LoginScreen(
    api: ApiClient,
    onLoggedIn: (displayName: String) -> Unit,
) {
    val viewModel: LoginViewModel = viewModel(factory = loginViewModelFactory(api))
    val state by viewModel.state.collectAsState()
    var email by rememberSaveable { mutableStateOf("customer@demo.quickcart.local") }
    var password by rememberSaveable { mutableStateOf("demo-password") }
    var displayName by rememberSaveable { mutableStateOf("QuickCart Shopper") }

    LaunchedEffect(state.displayName) {
        state.displayName?.let { name ->
            onLoggedIn(name)
            viewModel.consumeLoginSuccess()
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        verticalArrangement = Arrangement.Center,
    ) {
        Text("QUICK COMMERCE", style = MaterialTheme.typography.labelLarge, color = CustomerColors.Coral)
        Text("QuickCart", style = MaterialTheme.typography.headlineMedium, modifier = Modifier.padding(top = 4.dp))
        Text(
            text = "Demo customer app · API 10.0.2.2:8006",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(top = 8.dp, bottom = 16.dp),
        )

        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(
                selected = !state.isRegisterMode,
                onClick = { viewModel.setRegisterMode(false) },
                label = { Text("Login") },
            )
            FilterChip(
                selected = state.isRegisterMode,
                onClick = { viewModel.setRegisterMode(true) },
                label = { Text("Register") },
            )
        }

        Card(
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 12.dp),
            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        ) {
            Column(modifier = Modifier.padding(20.dp)) {
                OutlinedTextField(
                    value = email,
                    onValueChange = { email = it },
                    label = { Text("Email") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    enabled = !state.loading,
                )
                if (state.isRegisterMode) {
                    OutlinedTextField(
                        value = displayName,
                        onValueChange = { displayName = it },
                        label = { Text("Display name") },
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(top = 12.dp),
                        singleLine = true,
                        enabled = !state.loading,
                    )
                }
                OutlinedTextField(
                    value = password,
                    onValueChange = { password = it },
                    label = { Text("Password") },
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(top = 12.dp),
                    singleLine = true,
                    enabled = !state.loading,
                    visualTransformation = PasswordVisualTransformation(),
                )
                state.error?.let {
                    Text(
                        text = it,
                        color = CustomerColors.Danger,
                        modifier = Modifier.padding(top = 12.dp),
                    )
                }
                LimeButton(
                    text = if (state.loading) "Please wait…" else if (state.isRegisterMode) "Create account (demo)" else "Sign in (demo)",
                    onClick = {
                        if (state.isRegisterMode) {
                            viewModel.register(email, password, displayName)
                        } else {
                            viewModel.demoLogin(email, password)
                        }
                    },
                    enabled = !state.loading,
                    modifier = Modifier.padding(top = 16.dp),
                )
                if (state.loading) {
                    CircularProgressIndicator(modifier = Modifier.align(Alignment.CenterHorizontally).padding(top = 12.dp))
                }
            }
        }
    }
}