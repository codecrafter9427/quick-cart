package com.quickcart.delivery.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.delivery.data.ApiClient
import com.quickcart.delivery.data.ApiException
import com.quickcart.delivery.data.AssignmentDetail
import com.quickcart.delivery.domain.PartnerStatusActions
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AssignmentDetailUiState(
    val loading: Boolean = true,
    val detail: AssignmentDetail? = null,
    val error: String? = null,
    val actionInFlight: Boolean = false,
    val statusMessage: String? = null,
)

class AssignmentDetailViewModel(
    private val api: ApiClient,
    private val assignmentId: String,
) : ViewModel() {
    private val _state = MutableStateFlow(AssignmentDetailUiState())
    val state: StateFlow<AssignmentDetailUiState> = _state.asStateFlow()

    val nextStatus: String?
        get() = _state.value.detail?.order?.status?.let { PartnerStatusActions.nextDeliveryStatus(it) }

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val detail = api.getAssignment(assignmentId)
                _state.update { it.copy(loading = false, detail = detail) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.message ?: "Network error") }
            }
        }
    }

    fun accept() = runMutation { api.acceptAssignment(assignmentId) }

    fun reject() {
        viewModelScope.launch {
            _state.update { it.copy(actionInFlight = true, error = null) }
            try {
                api.rejectAssignment(assignmentId)
                _state.update {
                    it.copy(
                        actionInFlight = false,
                        statusMessage = "Assignment declined. It stays in your history.",
                    )
                }
            } catch (e: ApiException) {
                _state.update { it.copy(actionInFlight = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(actionInFlight = false, error = e.message) }
            }
        }
    }

    fun advanceStatus() {
        val next = nextStatus ?: return
        runMutation {
            api.updateDeliveryStatus(
                assignmentId,
                next,
                note = "Demo location — simulated",
            )
        }
    }

    private fun runMutation(block: suspend () -> AssignmentDetail) {
        viewModelScope.launch {
            _state.update { it.copy(actionInFlight = true, error = null, statusMessage = null) }
            try {
                val detail = block()
                _state.update { it.copy(actionInFlight = false, detail = detail) }
            } catch (e: ApiException) {
                _state.update { it.copy(actionInFlight = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(actionInFlight = false, error = e.message) }
            }
        }
    }
}