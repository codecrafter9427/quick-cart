package com.quickcart.customer.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.customer.data.AddressDraft
import com.quickcart.customer.data.AddressItem
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.ApiException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ProfileUiState(
    val loading: Boolean = true,
    val saving: Boolean = false,
    val error: String? = null,
    val message: String? = null,
    val addresses: List<AddressItem> = emptyList(),
    val editorOpen: Boolean = false,
    val editingId: String? = null,
    val draftLabel: String = "",
    val draftLine1: String = "",
    val draftCity: String = "Bengaluru",
    val draftState: String = "Karnataka",
    val draftPostal: String = "",
)

class ProfileViewModel(private val api: ApiClient) : ViewModel() {
    private val _state = MutableStateFlow(ProfileUiState())
    val state: StateFlow<ProfileUiState> = _state.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val addresses = api.listAddresses()
                _state.update { it.copy(loading = false, addresses = addresses) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.message ?: "Network error") }
            }
        }
    }

    fun beginCreate() {
        _state.update {
            it.copy(
                editorOpen = true,
                editingId = null,
                draftLabel = "",
                draftLine1 = "",
                draftPostal = "",
                error = null,
                message = null,
            )
        }
    }

    fun beginEdit(address: AddressItem) {
        _state.update {
            it.copy(
                editorOpen = true,
                editingId = address.id,
                draftLabel = address.label,
                draftLine1 = address.line1,
                draftCity = address.city,
                draftState = address.state,
                draftPostal = address.postalCode,
                error = null,
            )
        }
    }

    fun updateDraft(label: String? = null, line1: String? = null, city: String? = null, state: String? = null, postal: String? = null) {
        _state.update {
            it.copy(
                draftLabel = label ?: it.draftLabel,
                draftLine1 = line1 ?: it.draftLine1,
                draftCity = city ?: it.draftCity,
                draftState = state ?: it.draftState,
                draftPostal = postal ?: it.draftPostal,
            )
        }
    }

    fun saveDraft() {
        val draft = AddressDraft(
            label = _state.value.draftLabel.trim(),
            line1 = _state.value.draftLine1.trim(),
            city = _state.value.draftCity.trim(),
            state = _state.value.draftState.trim(),
            postalCode = _state.value.draftPostal.trim(),
        )
        if (draft.label.isEmpty() || draft.line1.isEmpty() || draft.postalCode.isEmpty()) {
            _state.update { it.copy(error = "Label, street, and postal code are required") }
            return
        }
        val editingId = _state.value.editingId
        viewModelScope.launch {
            _state.update { it.copy(saving = true, error = null) }
            try {
                if (editingId == null) api.createAddress(draft) else api.updateAddress(editingId, draft)
                val addresses = api.listAddresses()
                _state.update {
                    it.copy(saving = false, editorOpen = false, addresses = addresses, message = "Address saved")
                }
            } catch (e: Exception) {
                _state.update { it.copy(saving = false, error = e.message ?: "Could not save address") }
            }
        }
    }

    fun delete(id: String) {
        viewModelScope.launch {
            _state.update { it.copy(saving = true, error = null) }
            try {
                api.deleteAddress(id)
                _state.update { it.copy(saving = false, addresses = api.listAddresses(), message = "Address removed") }
            } catch (e: Exception) {
                _state.update { it.copy(saving = false, error = e.message ?: "Could not delete address") }
            }
        }
    }

    fun makeDefault(id: String) {
        viewModelScope.launch {
            _state.update { it.copy(saving = true, error = null) }
            try {
                api.setDefaultAddress(id)
                _state.update { it.copy(saving = false, addresses = api.listAddresses(), message = "Default address updated") }
            } catch (e: Exception) {
                _state.update { it.copy(saving = false, error = e.message ?: "Could not set default") }
            }
        }
    }
}