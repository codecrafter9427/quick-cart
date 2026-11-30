package com.quickcart.delivery.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.quickcart.delivery.data.ApiClient
import com.quickcart.delivery.ui.components.PrimaryOpsButton
import com.quickcart.delivery.ui.theme.DeliveryColors
import com.quickcart.delivery.viewmodel.LoginViewModel
import com.quickcart.delivery.viewmodel.loginViewModelFactory

@Composable
fun LoginScreen(
    api: ApiClient,
    onLoggedIn: (displayName: String) -> Unit,
) {
    val viewModel: LoginViewModel = viewModel(factory = loginViewModelFactory(api))
    val state by viewModel.state.collectAsState()
    var email by rememberSaveable { mutableStateOf("rider@demo.quickcart.local") }
    var password by rememberSaveable { mutableStateOf("demo-password") }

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
        Text(
            text = "DELIVERY OPS",
            style = MaterialTheme.typography.labelLarge,
            color = DeliveryColors.AccentBright,
        )
        Text(
            text = "QuickCart Delivery",
            style = MaterialTheme.typography.headlineMedium,
            modifier = Modifier.padding(top = 6.dp),
        )
        Text(
            text = "POST /auth/demo-login · Emulator API: 10.0.2.2:8006",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(top = 8.dp, bottom = 20.dp),
        )

        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
            elevation = CardDefaults.cardElevation(defaultElevation = 2.dp),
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
                if (state.error != null) {
                    Text(
                        text = state.error!!,
                        color = DeliveryColors.Danger,
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.padding(top = 12.dp),
                    )
                }
                PrimaryOpsButton(
                    text = if (state.loading) "Signing in…" else "Sign in (demo)",
                    onClick = { viewModel.login(email, password) },
                    enabled = !state.loading,
                    modifier = Modifier.padding(top = 16.dp),
                )
                if (state.loading) {
                    CircularProgressIndicator(
                        modifier = Modifier
                            .padding(top = 12.dp)
                            .align(Alignment.CenterHorizontally),
                    )
                }
            }
        }
    }
}