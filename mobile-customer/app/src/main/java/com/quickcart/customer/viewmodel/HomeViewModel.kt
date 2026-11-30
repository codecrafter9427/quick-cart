package com.quickcart.customer.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.ApiException
import com.quickcart.customer.data.HomeFeed
import com.quickcart.customer.data.StoreInfo
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class HomeUiState(
    val loading: Boolean = true,
    val error: String? = null,
    val feed: HomeFeed? = null,
    val stores: List<StoreInfo> = emptyList(),
    val selectedStoreId: String? = null,
)

class HomeViewModel(private val api: ApiClient) : ViewModel() {
    private val _state = MutableStateFlow(HomeUiState())
    val state: StateFlow<HomeUiState> = _state.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        load(_state.value.selectedStoreId)
    }

    fun selectStore(storeId: String) {
        _state.update { it.copy(selectedStoreId = storeId) }
        load(storeId)
    }

    private fun load(storeId: String?) {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val stores = api.listStores()
                val feed = api.getHome(storeId)
                _state.update {
                    it.copy(loading = false, feed = feed, stores = stores, selectedStoreId = feed.store?.id ?: storeId)
                }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.message ?: "Failed to load home") }
            }
        }
    }
}