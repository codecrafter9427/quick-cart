package com.quickcart.customer

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.ui.Modifier
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.SearchHistoryStore
import com.quickcart.customer.data.TokenStore
import com.quickcart.customer.ui.CustomerApp
import com.quickcart.customer.ui.theme.QuickCartCustomerTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val tokenStore = TokenStore(applicationContext)
        val searchHistory = SearchHistoryStore(applicationContext)
        val api = ApiClient(tokenStore = tokenStore)
        enableEdgeToEdge()
        setContent {
            QuickCartCustomerTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = MaterialTheme.colorScheme.background,
                ) {
                    CustomerApp(api = api, tokenStore = tokenStore, searchHistory = searchHistory)
                }
            }
        }
    }
}