package com.quickcart.customer.ui

import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.ShoppingCart
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.collectAsState
import androidx.compose.ui.Modifier
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.quickcart.customer.data.ApiClient
import com.quickcart.customer.data.SearchHistoryStore
import com.quickcart.customer.data.TokenStore
import com.quickcart.customer.domain.CustomerRoutes
import com.quickcart.customer.ui.components.StickyCartBar
import com.quickcart.customer.ui.screens.CartScreen
import com.quickcart.customer.ui.screens.CategoryScreen
import com.quickcart.customer.ui.screens.CheckoutScreen
import com.quickcart.customer.ui.screens.HomeScreen
import com.quickcart.customer.ui.screens.LoginScreen
import com.quickcart.customer.ui.screens.OrderDetailScreen
import com.quickcart.customer.ui.screens.OrdersScreen
import com.quickcart.customer.ui.screens.ProductDetailScreen
import com.quickcart.customer.ui.screens.ProfileScreen
import com.quickcart.customer.ui.screens.SearchScreen
import com.quickcart.customer.viewmodel.CartBadgeViewModel
import com.quickcart.customer.viewmodel.cartBadgeViewModelFactory

@Composable
fun CustomerApp(api: ApiClient, tokenStore: TokenStore, searchHistory: SearchHistoryStore) {
    val navController = rememberNavController()
    var loggedIn by rememberSaveable { mutableStateOf(tokenStore.accessToken != null) }
    var displayName by rememberSaveable { mutableStateOf("Shopper") }

    LaunchedEffect(Unit) {
        api.baseUrl = tokenStore.baseUrl
        api.onSessionExpired = {
            loggedIn = false
        }
    }

    if (!loggedIn) {
        LoginScreen(api = api) { name ->
            displayName = name
            loggedIn = true
        }
        return
    }

    val badgeVm: CartBadgeViewModel = viewModel(factory = cartBadgeViewModelFactory(api))
    val badge by badgeVm.state.collectAsState()
  val navBackStack by navController.currentBackStackEntryAsState()
    val currentRoute = navBackStack?.destination?.route

    LaunchedEffect(loggedIn, currentRoute) {
        if (loggedIn && CustomerRoutes.isMainTab(currentRoute?.substringBefore("/"))) {
            badgeVm.refresh()
        }
    }

    fun refreshBadge() = badgeVm.refresh()

    Scaffold(
        bottomBar = {
            if (CustomerRoutes.isMainTab(currentRoute?.substringBefore("/"))) {
                NavigationBar {
                    navItem(navController, CustomerRoutes.HOME, "Home", Icons.Default.Home, currentRoute)
                    navItem(navController, CustomerRoutes.SEARCH, "Search", Icons.Default.Search, currentRoute)
                    NavigationBarItem(
                        selected = currentRoute == CustomerRoutes.CART,
                        onClick = {
                            navController.navigate(CustomerRoutes.CART) {
                                popUpTo(CustomerRoutes.HOME) { saveState = true }
                                launchSingleTop = true
                                restoreState = true
                            }
                        },
                        icon = {
                            BadgedBox(
                                badge = {
                                    if (badge.itemCount > 0) Badge { Text("${badge.itemCount}") }
                                },
                            ) {
                                Icon(Icons.Default.ShoppingCart, contentDescription = "Cart")
                            }
                        },
                        label = { Text("Cart") },
                    )
                    navItem(
                        navController,
                        CustomerRoutes.ORDERS,
                        "Orders",
                        Icons.AutoMirrored.Filled.List,
                        currentRoute,
                    )
                    navItem(navController, CustomerRoutes.PROFILE, "Profile", Icons.Default.Person, currentRoute)
                }
            }
        },
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = CustomerRoutes.HOME,
            modifier = Modifier.padding(padding),
        ) {
            composable(CustomerRoutes.HOME) {
                androidx.compose.foundation.layout.Column {
                    HomeScreen(
                        api = api,
                        onOpenSearch = { navController.navigate(CustomerRoutes.SEARCH) },
                        onOpenCategory = { id, name ->
                            navController.navigate(CustomerRoutes.category(id, name))
                        },
                        onOpenProduct = { navController.navigate(CustomerRoutes.product(it)) },
                        padding = androidx.compose.foundation.layout.PaddingValues(),
                    )
                    if (badge.totalLabel != null) {
                        StickyCartBar(
                            label = badge.totalLabel,
                            onOpenCart = { navController.navigate(CustomerRoutes.CART) },
                        )
                    }
                }
            }
            composable(CustomerRoutes.SEARCH) {
                SearchScreen(
                    api = api,
                    history = searchHistory,
                    onOpenProduct = { navController.navigate(CustomerRoutes.product(it)) },
                    padding = androidx.compose.foundation.layout.PaddingValues(),
                )
            }
            composable(CustomerRoutes.CART) {
                CartScreen(
                    api = api,
                    onCheckout = { navController.navigate(CustomerRoutes.CHECKOUT) },
                    onCartChanged = { refreshBadge() },
                    padding = androidx.compose.foundation.layout.PaddingValues(),
                )
            }
            composable(CustomerRoutes.CHECKOUT) {
                CheckoutScreen(
                    api = api,
                    onBack = { navController.popBackStack() },
                    onOrderPlaced = { orderId ->
                        refreshBadge()
                        navController.navigate(CustomerRoutes.order(orderId)) {
                            popUpTo(CustomerRoutes.HOME)
                        }
                    },
                )
            }
            composable(CustomerRoutes.ORDERS) {
                OrdersScreen(
                    api = api,
                    onOpenOrder = { navController.navigate(CustomerRoutes.order(it)) },
                    padding = androidx.compose.foundation.layout.PaddingValues(),
                )
            }
            composable(CustomerRoutes.PROFILE) {
                ProfileScreen(
                    api = api,
                    displayName = displayName,
                    onSignOut = {
                        loggedIn = false
                        navController.navigate(CustomerRoutes.LOGIN) {
                            popUpTo(0) { inclusive = true }
                        }
                    },
                    padding = androidx.compose.foundation.layout.PaddingValues(),
                )
            }
            composable(
                route = CustomerRoutes.CATEGORY,
                arguments = listOf(
                    navArgument("categoryId") { type = NavType.StringType },
                    navArgument("categoryName") { type = NavType.StringType },
                ),
            ) { entry ->
                val id = entry.arguments?.getString("categoryId") ?: return@composable
                val name = entry.arguments?.getString("categoryName") ?: "Category"
                CategoryScreen(
                    api = api,
                    categoryId = id,
                    categoryName = name,
                    onBack = { navController.popBackStack() },
                    onOpenProduct = { navController.navigate(CustomerRoutes.product(it)) },
                )
            }
            composable(
                route = CustomerRoutes.PRODUCT,
                arguments = listOf(navArgument("productId") { type = NavType.StringType }),
            ) { entry ->
                val id = entry.arguments?.getString("productId") ?: return@composable
                ProductDetailScreen(
                    api = api,
                    productId = id,
                    onBack = { navController.popBackStack() },
                    onCartChanged = { refreshBadge() },
                )
            }
            composable(
                route = CustomerRoutes.ORDER_DETAIL,
                arguments = listOf(navArgument("orderId") { type = NavType.StringType }),
            ) { entry ->
                val id = entry.arguments?.getString("orderId") ?: return@composable
                OrderDetailScreen(
                    api = api,
                    orderId = id,
                    onBack = { navController.popBackStack() },
                    onReordered = {
                        navController.navigate(CustomerRoutes.CART) { launchSingleTop = true }
                    },
                )
            }
        }
    }
}

@Composable
private fun RowScope.navItem(
    navController: androidx.navigation.NavHostController,
    route: String,
    label: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    currentRoute: String?,
) {
    NavigationBarItem(
        selected = currentRoute == route,
        onClick = {
            navController.navigate(route) {
                popUpTo(CustomerRoutes.HOME) { saveState = true }
                launchSingleTop = true
                restoreState = true
            }
        },
        icon = { Icon(icon, contentDescription = label) },
        label = { Text(label) },
    )
}