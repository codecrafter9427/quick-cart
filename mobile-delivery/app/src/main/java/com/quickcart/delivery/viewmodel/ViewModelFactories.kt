package com.quickcart.delivery.viewmodel

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import com.quickcart.delivery.data.ApiClient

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

fun assignmentsViewModelFactory(api: ApiClient) = simpleFactory { AssignmentsViewModel(api) }

fun assignmentDetailViewModelFactory(api: ApiClient, assignmentId: String) =
    simpleFactory { AssignmentDetailViewModel(api, assignmentId) }

fun historyViewModelFactory(api: ApiClient) = simpleFactory { HistoryViewModel(api) }

fun profileViewModelFactory(api: ApiClient) = simpleFactory { ProfileViewModel(api) }