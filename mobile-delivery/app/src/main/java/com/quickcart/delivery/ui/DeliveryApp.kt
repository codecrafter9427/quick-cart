package com.quickcart.delivery.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.quickcart.delivery.data.ApiClient
import com.quickcart.delivery.data.TokenStore
import com.quickcart.delivery.ui.screens.AssignmentDetailScreen
import com.quickcart.delivery.ui.screens.AssignmentsScreen
import com.quickcart.delivery.ui.screens.HistoryScreen
import com.quickcart.delivery.ui.screens.HomeScreen
import com.quickcart.delivery.ui.screens.LoginScreen
import com.quickcart.delivery.ui.screens.ProfileScreen

@Composable
fun DeliveryApp(api: ApiClient, tokenStore: TokenStore) {
    val navController = rememberNavController()
    var loggedIn by rememberSaveable { mutableStateOf(tokenStore.accessToken != null) }
    var displayName by rememberSaveable { mutableStateOf("Partner") }

    LaunchedEffect(Unit) {
        api.baseUrl = tokenStore.baseUrl
        api.onSessionExpired = {
            loggedIn = false
            navController.navigate("login") {
                popUpTo(0) { inclusive = true }
            }
        }
    }

    val start = if (loggedIn) "home" else "login"

    NavHost(navController = navController, startDestination = start) {
        composable("login") {
            LoginScreen(
                api = api,
                onLoggedIn = { name ->
                    displayName = name
                    loggedIn = true
                    navController.navigate("home") {
                        popUpTo("login") { inclusive = true }
                    }
                },
            )
        }
        composable("home") {
            HomeScreen(
                api = api,
                displayName = displayName,
                onOpenAssignments = { navController.navigate("assignments") },
                onOpenHistory = { navController.navigate("history") },
                onOpenProfile = { navController.navigate("profile") },
                onSignOut = {
                    api.clearSession()
                    loggedIn = false
                    navController.navigate("login") {
                        popUpTo("home") { inclusive = true }
                    }
                },
            )
        }
        composable("assignments") {
            AssignmentsScreen(
                api = api,
                onBack = { navController.popBackStack() },
                onOpenDetail = { id -> navController.navigate("assignment/$id") },
            )
        }
        composable(
            route = "assignment/{assignmentId}",
            arguments = listOf(navArgument("assignmentId") { type = NavType.StringType }),
        ) { entry ->
            val id = entry.arguments?.getString("assignmentId") ?: return@composable
            AssignmentDetailScreen(
                api = api,
                assignmentId = id,
                onBack = { navController.popBackStack() },
                onRejectedOrDone = { navController.popBackStack() },
            )
        }
        composable("history") {
            HistoryScreen(api = api, onBack = { navController.popBackStack() })
        }
        composable("profile") {
            ProfileScreen(api = api, onBack = { navController.popBackStack() })
        }
    }
}