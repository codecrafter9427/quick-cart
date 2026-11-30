package com.quickcart.customer.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.ApiException
import com.quickcart.customer.data.OrderSummary
import com.quickcart.customer.data.OrderTracking
import com.quickcart.customer.domain.OrderActions
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class OrderDetailUiState(
    val loading: Boolean = true,
    val acting: Boolean = false,
    val error: String? = null,
    val message: String? = null,
    val order: OrderSummary? = null,
    val tracking: OrderTracking? = null,
)

class OrderDetailViewModel(
    private val api: ApiClient,
    private val orderId: String,
) : ViewModel() {
    private val _state = MutableStateFlow(OrderDetailUiState())
    val state: StateFlow<OrderDetailUiState> = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val order = api.getOrder(orderId)
                val tracking = runCatching { api.getOrderTracking(orderId) }.getOrNull()
                _state.update { it.copy(loading = false, order = order, tracking = tracking) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.message ?: "Network error") }
            }
        }
    }

    fun canCancel(): Boolean = _state.value.order?.status?.let(OrderActions::canCancel) == true

    fun cancel() {
        if (!canCancel()) return
        viewModelScope.launch {
            _state.update { it.copy(acting = true, error = null) }
            try {
                val order = api.cancelOrder(orderId)
                _state.update { it.copy(acting = false, order = order, message = "Order cancelled") }
            } catch (e: Exception) {
                _state.update { it.copy(acting = false, error = e.message ?: "Could not cancel") }
            }
        }
    }

    fun reorder(onDone: () -> Unit) {
        viewModelScope.launch {
            _state.update { it.copy(acting = true, error = null) }
            try {
                val result = api.reorder(orderId)
                val note = if (result.skipped.isEmpty()) {
                    "Added ${result.added} item(s) to cart"
                } else {
                    "Added ${result.added}. Skipped: ${result.skipped.joinToString()}"
                }
                _state.update { it.copy(acting = false, message = note) }
                onDone()
            } catch (e: Exception) {
                _state.update { it.copy(acting = false, error = e.message ?: "Could not reorder") }
            }
        }
    }
}