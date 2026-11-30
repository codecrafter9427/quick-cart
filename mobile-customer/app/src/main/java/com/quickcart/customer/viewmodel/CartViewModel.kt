package com.quickcart.customer.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.ApiException
import com.quickcart.customer.data.CartSnapshot
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class CartUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val cart: CartSnapshot? = null,
    val couponDraft: String = "",
    val mutating: Boolean = false,
)

class CartViewModel(private val api: ApiClient) : ViewModel() {
    private val _state = MutableStateFlow(CartUiState())
    val state: StateFlow<CartUiState> = _state.asStateFlow()

    init {
        refresh()
    }

    fun onCouponChange(value: String) {
        _state.update { it.copy(couponDraft = value) }
    }

    fun refresh() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val coupon = _state.value.couponDraft.takeIf { it.isNotBlank() }
                val cart = api.getCart(coupon)
                _state.update { it.copy(loading = false, cart = cart) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.message) }
            }
        }
    }

    fun applyCoupon() = refresh()

    fun setQuantity(productId: String, quantity: Int) {
        viewModelScope.launch {
            _state.update { it.copy(mutating = true) }
            try {
                val coupon = _state.value.couponDraft.takeIf { it.isNotBlank() }
                val cart = api.upsertCartItem(productId, quantity.coerceAtLeast(0), coupon)
                _state.update { it.copy(mutating = false, cart = cart) }
            } catch (e: ApiException) {
                _state.update { it.copy(mutating = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(mutating = false, error = e.message) }
            }
        }
    }
}