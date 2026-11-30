package com.quickcart.customer.domain

object CustomerRoutes {
    const val LOGIN = "login"
    const val HOME = "home"
    const val SEARCH = "search"
    const val CART = "cart"
    const val ORDERS = "orders"
    const val PROFILE = "profile"
    const val CHECKOUT = "checkout"

    const val CATEGORY = "category/{categoryId}/{categoryName}"
    const val PRODUCT = "product/{productId}"
    const val ORDER_DETAIL = "order/{orderId}"

    fun category(categoryId: String, categoryName: String): String =
        "category/$categoryId/${categoryName.replace('/', '-')}"

    fun product(productId: String): String = "product/$productId"

    fun order(orderId: String): String = "order/$orderId"

    fun isMainTab(route: String?): Boolean =
        route == HOME || route == SEARCH || route == CART || route == ORDERS || route == PROFILE
}