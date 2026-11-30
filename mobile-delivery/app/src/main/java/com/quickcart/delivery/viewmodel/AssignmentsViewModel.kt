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

data class AssignmentsUiState(
    val loading: Boolean = true,
    val items: List<AssignmentDetail> = emptyList(),
    val error: String? = null,
)

class AssignmentsViewModel(private val api: ApiClient) : ViewModel() {
    private val _state = MutableStateFlow(AssignmentsUiState())
    val state: StateFlow<AssignmentsUiState> = _state.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val all = api.listAssignments()
                val active = all.filter { PartnerStatusActions.isActiveAssignment(it.status) }
                _state.update { it.copy(loading = false, items = active) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.message) }
            }
        }
    }
}