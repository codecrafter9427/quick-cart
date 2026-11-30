package com.quickcart.customer.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.ApiException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class LoginUiState(
    val loading: Boolean = false,
    val error: String? = null,
    val displayName: String? = null,
    val isRegisterMode: Boolean = false,
)

class LoginViewModel(private val api: ApiClient) : ViewModel() {
    private val _state = MutableStateFlow(LoginUiState())
    val state: StateFlow<LoginUiState> = _state.asStateFlow()

    fun setRegisterMode(register: Boolean) {
        _state.update { it.copy(isRegisterMode = register, error = null) }
    }

    fun demoLogin(email: String, password: String) {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val user = api.demoLogin(email.trim(), password)
                if (!user.role.equals("customer", ignoreCase = true)) {
                    api.clearSession()
                    _state.update {
                        it.copy(
                            loading = false,
                            error = "Use a customer account (customer@demo.quickcart.local).",
                        )
                    }
                    return@launch
                }
                _state.update { it.copy(loading = false, displayName = user.displayName) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update {
                    it.copy(loading = false, error = e.message ?: "Cannot reach API — start backend on :8006.")
                }
            }
        }
    }

    fun register(email: String, password: String, displayName: String) {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val user = api.register(email, password, displayName)
                _state.update { it.copy(loading = false, displayName = user.displayName) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.message ?: "Registration failed") }
            }
        }
    }

    fun consumeLoginSuccess() {
        _state.update { it.copy(displayName = null) }
    }
}