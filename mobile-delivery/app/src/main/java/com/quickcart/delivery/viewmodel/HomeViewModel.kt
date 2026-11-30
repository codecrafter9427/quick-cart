package com.quickcart.delivery.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.delivery.data.ApiClient
import com.quickcart.delivery.data.ApiException
import com.quickcart.delivery.data.PartnerProfile
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class HomeUiState(
    val loading: Boolean = true,
    val profile: PartnerProfile? = null,
    val error: String? = null,
    val togglingAvailability: Boolean = false,
)

class HomeViewModel(private val api: ApiClient) : ViewModel() {
    private val _state = MutableStateFlow(HomeUiState())
    val state: StateFlow<HomeUiState> = _state.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val profile = api.getPartnerMe()
                _state.update { it.copy(loading = false, profile = profile) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.message) }
            }
        }
    }

    fun setAvailability(available: Boolean) {
        viewModelScope.launch {
            _state.update { it.copy(togglingAvailability = true, error = null) }
            try {
                val profile = api.patchAvailability(available)
                _state.update { it.copy(togglingAvailability = false, profile = profile) }
            } catch (e: ApiException) {
                _state.update { it.copy(togglingAvailability = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(togglingAvailability = false, error = e.message) }
            }
        }
    }
}