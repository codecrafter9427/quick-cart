package com.quickcart.customer.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.domain.CartDisplay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class CartBadgeState(
    val itemCount: Int = 0,
    val totalLabel: String? = null,
)

class CartBadgeViewModel(private val api: ApiClient) : ViewModel() {
    private val _state = MutableStateFlow(CartBadgeState())
    val state: StateFlow<CartBadgeState> = _state.asStateFlow()

    fun refresh() {
        viewModelScope.launch {
            try {
                val cart = api.getCart()
                val count = CartDisplay.itemCount(cart.items)
                _state.update {
                    it.copy(
                        itemCount = count,
                        totalLabel = CartDisplay.stickySummaryLabel(count, cart.totals.total),
                    )
                }
            } catch (_: Exception) {
                _state.update { CartBadgeState() }
            }
        }
    }
}