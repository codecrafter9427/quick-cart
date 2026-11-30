package com.quickcart.customer.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.customer.data.AddressItem
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.ApiException
import com.quickcart.customer.data.CartSnapshot
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.UUID

data class CheckoutUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val cart: CartSnapshot? = null,
    val addresses: List<AddressItem> = emptyList(),
    val selectedAddressId: String? = null,
    val paymentMethod: String = "cod",
    val coupon: String = "",
    val placing: Boolean = false,
    val placedOrderId: String? = null,
)

class CheckoutViewModel(private val api: ApiClient) : ViewModel() {
    private val _state = MutableStateFlow(CheckoutUiState())
    val state: StateFlow<CheckoutUiState> = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val coupon = _state.value.coupon.takeIf { it.isNotBlank() }
                val cart = api.getCart(coupon)
                val addresses = api.listAddresses()
                val selectable = addresses.filter { it.isServiceable }
                val defaultId = selectable.firstOrNull { it.isDefault }?.id ?: selectable.firstOrNull()?.id
                _state.update {
                    it.copy(
                        loading = false,
                        cart = cart,
                        addresses = addresses,
                        selectedAddressId = defaultId,
                    )
                }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.message ?: "Network error") }
            }
        }
    }

    fun selectAddress(id: String) {
        _state.update { it.copy(selectedAddressId = id) }
    }

    fun setPayment(method: String) {
        _state.update { it.copy(paymentMethod = method) }
    }

    fun placeOrder() {
        val addressId = _state.value.selectedAddressId
        val address = _state.value.addresses.firstOrNull { it.id == addressId }
        if (addressId == null || address == null || !address.isServiceable) {
            _state.update { it.copy(error = "Choose a serviceable address") }
            return
        }
        val cart = _state.value.cart ?: return
        viewModelScope.launch {
            _state.update { it.copy(placing = true, error = null) }
            try {
                val order = api.placeOrder(
                    addressId = addressId,
                    paymentMethod = _state.value.paymentMethod,
                    idempotencyKey = UUID.randomUUID().toString(),
                    couponCode = _state.value.coupon.takeIf { it.isNotBlank() },
                    storeId = cart.storeId,
                )
                _state.update { it.copy(placing = false, placedOrderId = order.id) }
            } catch (e: ApiException) {
                _state.update { it.copy(placing = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(placing = false, error = e.message ?: "Network error") }
            }
        }
    }

    fun consumePlaced() {
        _state.update { it.copy(placedOrderId = null) }
    }
}