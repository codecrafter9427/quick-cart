package com.quickcart.delivery.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.delivery.data.ApiClient
import com.quickcart.delivery.data.ApiException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class LoginUiState(
    val loading: Boolean = false,
    val error: String? = null,
    val displayName: String? = null,
)

class LoginViewModel(private val api: ApiClient) : ViewModel() {
    private val _state = MutableStateFlow(LoginUiState())
    val state: StateFlow<LoginUiState> = _state.asStateFlow()

    fun login(email: String, password: String) {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val user = api.demoLogin(email.trim(), password)
                if (!user.role.equals("delivery_partner", ignoreCase = true)) {
                    api.clearSession()
                    _state.update {
                        it.copy(
                            loading = false,
                            error = "This account is not a delivery partner. Use rider@demo.quickcart.local.",
                        )
                    }
                    return@launch
                }
                _state.update { it.copy(loading = false, displayName = user.displayName) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update {
                    it.copy(
                        loading = false,
                        error = e.message ?: "Cannot reach API. Start backend on :8006 and sync Gradle.",
                    )
                }
            }
        }
    }

    fun consumeLoginSuccess() {
        _state.update { it.copy(displayName = null) }
    }
}