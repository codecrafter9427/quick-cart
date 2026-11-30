package com.quickcart.delivery

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.ui.Modifier
import com.quickcart.delivery.data.ApiClient
import com.quickcart.delivery.data.TokenStore
import com.quickcart.delivery.ui.DeliveryApp
import com.quickcart.delivery.ui.theme.QuickCartDeliveryTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val tokenStore = TokenStore(applicationContext)
        val api = ApiClient(tokenStore = tokenStore)
        enableEdgeToEdge()
        setContent {
            QuickCartDeliveryTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = MaterialTheme.colorScheme.background,
                ) {
                    DeliveryApp(api = api, tokenStore = tokenStore)
                }
            }
        }
    }
}