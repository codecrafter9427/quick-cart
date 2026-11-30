package com.quickcart.customer.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.ApiException
import com.quickcart.customer.data.BrandItem
import com.quickcart.customer.data.ProductItem
import com.quickcart.customer.data.SearchHistoryStore
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class SearchUiState(
    val query: String = "",
    val loading: Boolean = false,
    val error: String? = null,
    val results: List<ProductItem> = emptyList(),
    val suggestions: List<String> = emptyList(),
    val popular: List<String> = emptyList(),
    val history: List<String> = emptyList(),
    val brands: List<BrandItem> = emptyList(),
    val brandId: String? = null,
    val sort: String = "name",
)

class SearchViewModel(
    private val api: ApiClient,
    private val historyStore: SearchHistoryStore,
) : ViewModel() {
    private val _state = MutableStateFlow(SearchUiState(history = historyStore.list()))
    val state: StateFlow<SearchUiState> = _state.asStateFlow()
    private var suggestJob: Job? = null

    init {
        viewModelScope.launch {
            try {
                val popular = api.popularSearchTerms()
                val brands = runCatching { api.listBrands() }.getOrDefault(emptyList())
                _state.update { it.copy(popular = popular, brands = brands) }
            } catch (_: Exception) { }
        }
    }

    fun onQueryChange(query: String) {
        _state.update { it.copy(query = query) }
        suggestJob?.cancel()
        if (query.length < 2) {
            _state.update { it.copy(suggestions = emptyList()) }
            return
        }
        suggestJob = viewModelScope.launch {
            delay(250)
            try {
                val suggestions = api.searchSuggestions(query)
                _state.update { it.copy(suggestions = suggestions) }
            } catch (_: Exception) { }
        }
    }

    fun search(submittedQuery: String? = null) {
        val q = (submittedQuery ?: _state.value.query).trim()
        if (q.length < 2) return
        historyStore.add(q)
        _state.update { it.copy(history = historyStore.list(), query = q, suggestions = emptyList()) }
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try {
                val page = api.searchProducts(
                    q,
                    brandId = _state.value.brandId,
                    sort = _state.value.sort,
                )
                _state.update { it.copy(loading = false, results = page.items) }
            } catch (e: ApiException) {
                _state.update { it.copy(loading = false, error = e.message) }
            } catch (e: Exception) {
                _state.update { it.copy(loading = false, error = e.message ?: "Network error") }
            }
        }
    }

    fun setSort(sort: String) {
        _state.update { it.copy(sort = sort) }
        if (_state.value.query.length >= 2) search()
    }

    fun setBrand(brandId: String?) {
        _state.update { it.copy(brandId = brandId) }
        if (_state.value.query.length >= 2) search()
    }
}