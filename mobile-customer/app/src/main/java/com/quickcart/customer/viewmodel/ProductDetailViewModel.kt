package com.quickcart.customer.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.ApiException
import com.quickcart.customer.data.ProductDetail
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ProductDetailUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val detail: ProductDetail? = null,
    val addInFlight: Boolean = false,
    val addMessage: String? = null,
)

class ProductDetailViewModel(
    private val api: ApiClient,
    private val productId: String,
) : ViewModel() {
    private val _state = MutableStateFlow(ProductDetailUiState())
    val state: StateFlow<ProductDetailUiState> = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val detail = api.getProduct(productId)
                _state.update { it.copy(loading = false, detail = detail) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.message) }
            }
        }
    }

    fun addToCart(quantity: Int = 1, onDone: () -> Unit = {}) {
        viewModelScope.launch {
            _state.update { it.copy(addInFlight = true, addMessage = null) }
            try {
                api.upsertCartItem(productId, quantity)
                _state.update { it.copy(addInFlight = false, addMessage = "Added to cart") }
                onDone()
            } catch (e: ApiException) {
                _state.update { it.copy(addInFlight = false, addMessage = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(addInFlight = false, addMessage = e.message) }
            }
        }
    }
}