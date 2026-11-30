package com.quickcart.customer.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.SearchHistoryStore

inline fun <reified VM : ViewModel> simpleFactory(crossinline creator: () -> VM): ViewModelProvider.Factory =
    object : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            if (modelClass.isAssignableFrom(VM::class.java)) {
                return creator() as T
            }
            throw IllegalArgumentException("Unknown ViewModel ${modelClass.name}")
        }
    }

fun loginViewModelFactory(api: ApiClient) = simpleFactory { LoginViewModel(api) }
fun homeViewModelFactory(api: ApiClient) = simpleFactory { HomeViewModel(api) }
fun searchViewModelFactory(api: ApiClient, history: SearchHistoryStore) =
    simpleFactory { SearchViewModel(api, history) }
fun categoryViewModelFactory(api: ApiClient, categoryId: String) =
    simpleFactory { CategoryViewModel(api, categoryId) }
fun productDetailViewModelFactory(api: ApiClient, productId: String) =
    simpleFactory { ProductDetailViewModel(api, productId) }
fun cartViewModelFactory(api: ApiClient) = simpleFactory { CartViewModel(api) }
fun checkoutViewModelFactory(api: ApiClient) = simpleFactory { CheckoutViewModel(api) }
fun ordersViewModelFactory(api: ApiClient) = simpleFactory { OrdersViewModel(api) }
fun orderDetailViewModelFactory(api: ApiClient, orderId: String) =
    simpleFactory { OrderDetailViewModel(api, orderId) }
fun profileViewModelFactory(api: ApiClient) = simpleFactory { ProfileViewModel(api) }
fun cartBadgeViewModelFactory(api: ApiClient) = simpleFactory { CartBadgeViewModel(api) }