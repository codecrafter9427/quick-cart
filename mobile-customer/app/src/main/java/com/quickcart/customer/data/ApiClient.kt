package com.quickcart.customer.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import com.quickcart.customer.domain.OrderActions
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/**
 * HTTP client for QuickCart customer APIs (M2–M5 shopping flow).
 * Default base: emulator loopback to backend :8006.
 */
class ApiClient(
    private val tokenStore: TokenStore,
    var baseUrl: String = tokenStore.baseUrl,
) {
    var token: String?
        get() = tokenStore.accessToken
        private set(value) {
            tokenStore.accessToken = value
        }

    var onSessionExpired: (() -> Unit)? = null

    suspend fun demoLogin(email: String, password: String): DemoUser = withContext(Dispatchers.IO) {
        val body = JSONObject()
            .put("email", email)
            .put("password", password)
            .toString()
        val json = request("POST", "/auth/demo-login", body, auth = false)
        val user = DemoUser(
            accessToken = json.getString("access_token"),
            displayName = json.getString("display_name"),
            email = json.getString("email"),
            role = json.getString("role"),
            userId = json.getString("user_id"),
        )
        token = user.accessToken
        user
    }

    suspend fun register(
        email: String,
        password: String,
        displayName: String,
        phone: String? = null,
    ): DemoUser = withContext(Dispatchers.IO) {
        val body = JSONObject()
            .put("email", email.trim())
            .put("password", password)
            .put("display_name", displayName.trim())
        if (!phone.isNullOrBlank()) body.put("phone", phone.trim())
        val json = request("POST", "/auth/register", body.toString(), auth = false)
        val user = DemoUser(
            accessToken = json.getString("access_token"),
            displayName = json.getString("display_name"),
            email = json.getString("email"),
            role = "customer",
            userId = json.getString("user_id"),
        )
        token = user.accessToken
        user
    }

    fun clearSession() {
        token = null
        tokenStore.clear()
    }

    suspend fun getHome(storeId: String? = null): HomeFeed = withContext(Dispatchers.IO) {
        val path = if (storeId.isNullOrBlank()) "/home" else "/home?store_id=${enc(storeId)}"
        parseHome(request("GET", path, null, auth = true))
    }

    suspend fun listStores(): List<StoreInfo> = withContext(Dispatchers.IO) {
        val arr = requestJsonArray("GET", "/stores", null, auth = true)
        buildList {
            for (i in 0 until arr.length()) {
                val row = arr.getJSONObject(i)
                add(
                    StoreInfo(
                        id = row.getString("id"),
                        name = row.getString("name"),
                        code = row.getString("code"),
                        addressText = row.getString("address_text"),
                        deliveryEtaMinutes = row.optInt("delivery_eta_minutes", 15),
                    ),
                )
            }
        }
    }

    suspend fun searchProducts(
        q: String?,
        categoryId: String? = null,
        brandId: String? = null,
        sort: String? = null,
        page: Int = 1,
    ): PaginatedProducts = withContext(Dispatchers.IO) {
        val path = OrderActions.buildSearchPath(q, categoryId, brandId, sort, page)
        parseProductsPage(request("GET", path, null, auth = true))
    }

    suspend fun listBrands(): List<BrandItem> = withContext(Dispatchers.IO) {
        val arr = requestJsonArray("GET", "/brands", null, auth = true)
        buildList {
            for (i in 0 until arr.length()) {
                val row = arr.getJSONObject(i)
                add(BrandItem(id = row.getString("id"), name = row.getString("name")))
            }
        }
    }

    suspend fun listProducts(categoryId: String, page: Int = 1): PaginatedProducts = withContext(Dispatchers.IO) {
        val qs = "?category_id=${enc(categoryId)}&page=$page"
        parseProductsPage(request("GET", "/products$qs", null, auth = true))
    }

    suspend fun searchSuggestions(q: String): List<String> = withContext(Dispatchers.IO) {
        val json = request("GET", "/search/suggestions?q=${enc(q.trim())}", null, auth = true)
        val arr = json.optJSONArray("suggestions") ?: JSONArray()
        buildList {
            for (i in 0 until arr.length()) add(arr.getString(i))
        }
    }

    suspend fun popularSearchTerms(): List<String> = withContext(Dispatchers.IO) {
        val json = request("GET", "/search/popular", null, auth = true)
        val arr = json.optJSONArray("terms") ?: JSONArray()
        buildList {
            for (i in 0 until arr.length()) add(arr.getString(i))
        }
    }

    suspend fun getProduct(productId: String): ProductDetail = withContext(Dispatchers.IO) {
        parseProductDetail(request("GET", "/products/$productId", null, auth = true))
    }

    suspend fun getCart(coupon: String? = null): CartSnapshot = withContext(Dispatchers.IO) {
        val qs = if (coupon.isNullOrBlank()) "" else "?coupon=${enc(coupon.trim())}"
        parseCart(request("GET", "/cart$qs", null, auth = true))
    }

    suspend fun upsertCartItem(productId: String, quantity: Int, coupon: String? = null): CartSnapshot =
        withContext(Dispatchers.IO) {
            val body = JSONObject()
                .put("product_id", productId)
                .put("quantity", quantity)
                .toString()
            val qs = if (coupon.isNullOrBlank()) "" else "?coupon=${enc(coupon.trim())}"
            parseCart(request("PUT", "/cart/items$qs", body, auth = true))
        }

    suspend fun listAddresses(): List<AddressItem> = withContext(Dispatchers.IO) {
        val arr = requestJsonArray("GET", "/addresses", null, auth = true)
        buildList {
            for (i in 0 until arr.length()) add(parseAddress(arr.getJSONObject(i)))
        }
    }

    suspend fun createAddress(draft: AddressDraft): AddressItem = withContext(Dispatchers.IO) {
        parseAddress(request("POST", "/addresses", addressBody(draft), auth = true))
    }

    suspend fun updateAddress(id: String, draft: AddressDraft): AddressItem = withContext(Dispatchers.IO) {
        parseAddress(request("PATCH", "/addresses/$id", addressBody(draft), auth = true))
    }

    suspend fun deleteAddress(id: String) = withContext(Dispatchers.IO) {
        request("DELETE", "/addresses/$id", null, auth = true)
    }

    suspend fun setDefaultAddress(id: String): AddressItem = withContext(Dispatchers.IO) {
        parseAddress(request("POST", "/addresses/$id/default", "{}", auth = true))
    }

    suspend fun cancelOrder(orderId: String): OrderSummary = withContext(Dispatchers.IO) {
        parseOrder(request("POST", "/orders/$orderId/cancel", "{}", auth = true))
    }

    suspend fun reorder(orderId: String): ReorderResult = withContext(Dispatchers.IO) {
        val json = request("POST", "/orders/$orderId/reorder", "{}", auth = true)
        val skippedJson = json.optJSONArray("skipped") ?: JSONArray()
        ReorderResult(
            added = json.optInt("added", 0),
            skipped = buildList {
                for (i in 0 until skippedJson.length()) add(skippedJson.getString(i))
            },
        )
    }

    private fun addressBody(draft: AddressDraft): String = JSONObject()
        .put("label", draft.label)
        .put("line1", draft.line1)
        .put("city", draft.city)
        .put("state", draft.state)
        .put("postal_code", draft.postalCode)
        .toString()

    suspend fun placeOrder(
        addressId: String,
        paymentMethod: String,
        idempotencyKey: String,
        couponCode: String? = null,
        storeId: String? = null,
        deliveryInstructions: String? = null,
    ): OrderSummary = withContext(Dispatchers.IO) {
        val body = JSONObject()
            .put("address_id", addressId)
            .put("payment_method", paymentMethod)
        if (!couponCode.isNullOrBlank()) body.put("coupon_code", couponCode.trim())
        if (!storeId.isNullOrBlank()) body.put("store_id", storeId)
        if (!deliveryInstructions.isNullOrBlank()) body.put("delivery_instructions", deliveryInstructions.trim())
        parseOrder(
            request(
                "POST",
                "/orders",
                body.toString(),
                auth = true,
                extraHeaders = mapOf("Idempotency-Key" to idempotencyKey),
            ),
        )
    }

    suspend fun listOrders(page: Int = 1): OrderListPage = withContext(Dispatchers.IO) {
        val json = request("GET", "/orders?page=$page", null, auth = true)
        val items = json.optJSONArray("items") ?: JSONArray()
        OrderListPage(
            items = buildList {
                for (i in 0 until items.length()) add(parseOrder(items.getJSONObject(i)))
            },
            page = json.optInt("page", page),
            total = json.optInt("total", 0),
        )
    }

    suspend fun getOrder(orderId: String): OrderSummary = withContext(Dispatchers.IO) {
        parseOrder(request("GET", "/orders/$orderId", null, auth = true))
    }

    suspend fun getOrderTracking(orderId: String): OrderTracking = withContext(Dispatchers.IO) {
        val json = request("GET", "/orders/$orderId/tracking", null, auth = true)
        val events = json.optJSONArray("events") ?: JSONArray()
        OrderTracking(
            orderId = json.getString("order_id"),
            orderStatus = json.getString("order_status"),
            isSimulated = json.optBoolean("is_simulated", true),
            events = buildList {
                for (i in 0 until events.length()) {
                    val e = events.getJSONObject(i)
                    add(
                        TrackingEvent(
                            id = e.getString("id"),
                            status = e.getString("status"),
                            note = e.nullableString("note"),
                            isSimulated = e.optBoolean("is_simulated", true),
                            createdAt = e.getString("created_at"),
                        ),
                    )
                }
            },
        )
    }

    private fun enc(value: String): String = URLEncoder.encode(value, Charsets.UTF_8.name())

    private fun parseHome(json: JSONObject): HomeFeed {
        val storeJson = json.optJSONObject("store")
        val store = storeJson?.let {
            StoreInfo(
                id = it.getString("id"),
                name = it.getString("name"),
                code = it.getString("code"),
                addressText = it.getString("address_text"),
                deliveryEtaMinutes = it.optInt("delivery_eta_minutes", 15),
            )
        }
        return HomeFeed(
            store = store,
            categories = parseCategoryList(json.optJSONArray("categories")),
            trending = parseProductList(json.optJSONArray("trending")),
            specialOffers = parseProductList(json.optJSONArray("special_offers")),
            frequentlyPurchased = parseProductList(json.optJSONArray("frequently_purchased")),
        )
    }

    private fun parseCategoryList(arr: JSONArray?): List<CategoryItem> {
        val a = arr ?: return emptyList()
        return buildList {
            for (i in 0 until a.length()) {
                val c = a.getJSONObject(i)
                add(
                    CategoryItem(
                        id = c.getString("id"),
                        name = c.getString("name"),
                        slug = c.getString("slug"),
                        imageUrl = c.nullableString("image_url"),
                    ),
                )
            }
        }
    }

    private fun parseProductList(arr: JSONArray?): List<ProductItem> {
        val a = arr ?: return emptyList()
        return buildList {
            for (i in 0 until a.length()) add(parseProduct(a.getJSONObject(i)))
        }
    }

    private fun parseProductsPage(json: JSONObject): PaginatedProducts = PaginatedProducts(
        items = parseProductList(json.optJSONArray("items")),
        page = json.optInt("page", 1),
        pageSize = json.optInt("page_size", 20),
        total = json.optInt("total", 0),
    )

    private fun parseProduct(json: JSONObject): ProductItem = ProductItem(
        id = json.getString("id"),
        name = json.getString("name"),
        unitLabel = json.getString("unit_label"),
        mrp = json.getString("mrp"),
        price = json.getString("price"),
        discountPercent = json.optString("discount_percent", "0"),
        isTrending = json.optBoolean("is_trending", false),
        imageUrl = json.nullableString("image_url"),
        categoryId = json.getString("category_id"),
    )

    private fun parseProductDetail(json: JSONObject): ProductDetail {
        val related = json.optJSONArray("related") ?: JSONArray()
        return ProductDetail(
            item = parseProduct(json),
            description = json.nullableString("description"),
            availableQuantity = json.optInt("available_quantity", 0),
            related = buildList {
                for (i in 0 until related.length()) add(parseProduct(related.getJSONObject(i)))
            },
        )
    }

    private fun parseCart(json: JSONObject): CartSnapshot {
        val totalsJson = json.getJSONObject("totals")
        val warnings = json.optJSONArray("warnings") ?: JSONArray()
        return CartSnapshot(
            cartId = json.getString("cart_id"),
            storeId = json.nullableString("store_id"),
            items = parseCartItems(json.optJSONArray("items")),
            warnings = buildList {
                for (i in 0 until warnings.length()) add(warnings.getString(i))
            },
            totals = CartTotals(
                subtotal = totalsJson.getString("subtotal"),
                discountAmount = totalsJson.getString("discount_amount"),
                deliveryFee = totalsJson.getString("delivery_fee"),
                taxAmount = totalsJson.getString("tax_amount"),
                total = totalsJson.getString("total"),
                minOrderMet = totalsJson.optBoolean("min_order_met", true),
                couponCode = totalsJson.nullableString("coupon_code"),
            ),
        )
    }

    private fun parseCartItems(arr: JSONArray?): List<CartLine> {
        val a = arr ?: return emptyList()
        return buildList {
            for (i in 0 until a.length()) {
                val c = a.getJSONObject(i)
                add(
                    CartLine(
                        productId = c.getString("product_id"),
                        productName = c.getString("product_name"),
                        unitLabel = c.getString("unit_label"),
                        unitPrice = c.getString("unit_price"),
                        quantity = c.optInt("quantity", 1),
                        lineTotal = c.getString("line_total"),
                        available = c.optBoolean("available", true),
                        outOfStock = c.optBoolean("out_of_stock", false),
                        imageUrl = c.nullableString("image_url"),
                    ),
                )
            }
        }
    }

    private fun parseAddress(json: JSONObject): AddressItem = AddressItem(
        id = json.getString("id"),
        label = json.getString("label"),
        line1 = json.getString("line1"),
        line2 = json.nullableString("line2"),
        city = json.getString("city"),
        state = json.getString("state"),
        postalCode = json.getString("postal_code"),
        isDefault = json.optBoolean("is_default", false),
        isServiceable = json.optBoolean("is_serviceable", true),
    )

    private fun parseOrder(json: JSONObject): OrderSummary {
        val itemsJson = json.optJSONArray("items") ?: JSONArray()
        val paymentJson = json.optJSONObject("payment")
        return OrderSummary(
            id = json.getString("id"),
            status = json.getString("status"),
            total = json.getString("total"),
            placedAt = json.getString("placed_at"),
            storeId = json.getString("store_id"),
            addressId = json.getString("address_id"),
            items = buildList {
                for (i in 0 until itemsJson.length()) {
                    val it = itemsJson.getJSONObject(i)
                    add(
                        OrderItemLine(
                            productId = it.getString("product_id"),
                            productName = it.getString("product_name"),
                            unitLabel = it.getString("unit_label"),
                            unitPrice = it.getString("unit_price"),
                            quantity = it.optInt("quantity", 1),
                            lineTotal = it.getString("line_total"),
                        ),
                    )
                }
            },
            payment = paymentJson?.let {
                PaymentInfo(
                    method = it.getString("method"),
                    status = it.getString("status"),
                    amount = it.getString("amount"),
                    provider = it.getString("provider"),
                )
            },
        )
    }

    private fun JSONObject.nullableString(key: String): String? =
        if (isNull(key)) null else optString(key).takeIf { it.isNotBlank() }

    private fun request(
        method: String,
        path: String,
        body: String?,
        auth: Boolean,
        extraHeaders: Map<String, String> = emptyMap(),
    ): JSONObject {
        val url = URL(baseUrl.trimEnd('/') + path)
        val conn = (url.openConnection() as HttpURLConnection).apply {
            requestMethod = method
            connectTimeout = 12_000
            readTimeout = 20_000
            setRequestProperty("Accept", "application/json")
            if (body != null) {
                doOutput = true
                setRequestProperty("Content-Type", "application/json")
            }
            if (auth) {
                val t = token ?: throw ApiException(401, "unauthorized", "Not signed in")
                setRequestProperty("Authorization", "Bearer $t")
            }
            extraHeaders.forEach { (k, v) -> setRequestProperty(k, v) }
        }
        try {
            if (body != null) {
                OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { it.write(body) }
            }
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val text = stream?.let { BufferedReader(InputStreamReader(it, Charsets.UTF_8)).readText() }.orEmpty()
            if (code !in 200..299) {
                if (code == 401 && auth) {
                    clearSession()
                    onSessionExpired?.invoke()
                }
                val err = runCatching { JSONObject(text) }.getOrNull()
                val errorObj = err?.optJSONObject("error")
                throw ApiException(
                    code,
                    errorObj?.optString("code") ?: if (code == 401) "session_expired" else "http_error",
                    errorObj?.optString("message")
                        ?: if (code == 401) "Session expired — sign in again"
                        else friendlyHttpMessage(code, text),
                )
            }
            if (text.isBlank()) return JSONObject()
            return JSONObject(text)
        } finally {
            conn.disconnect()
        }
    }

    private fun requestJsonArray(
        method: String,
        path: String,
        body: String?,
        auth: Boolean,
        extraHeaders: Map<String, String> = emptyMap(),
    ): JSONArray {
        val url = URL(baseUrl.trimEnd('/') + path)
        val conn = (url.openConnection() as HttpURLConnection).apply {
            requestMethod = method
            connectTimeout = 12_000
            readTimeout = 20_000
            setRequestProperty("Accept", "application/json")
            if (body != null) {
                doOutput = true
                setRequestProperty("Content-Type", "application/json")
            }
            if (auth) {
                val t = token ?: throw ApiException(401, "unauthorized", "Not signed in")
                setRequestProperty("Authorization", "Bearer $t")
            }
            extraHeaders.forEach { (k, v) -> setRequestProperty(k, v) }
        }
        try {
            if (body != null) {
                OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { it.write(body) }
            }
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val text = stream?.let { BufferedReader(InputStreamReader(it, Charsets.UTF_8)).readText() }.orEmpty()
            if (code !in 200..299) {
                if (code == 401 && auth) {
                    clearSession()
                    onSessionExpired?.invoke()
                }
                throw ApiException(code, "http_error", friendlyHttpMessage(code, text))
            }
            return if (text.isBlank()) JSONArray()
            else if (text.trimStart().startsWith("[")) JSONArray(text)
            else JSONArray()
        } finally {
            conn.disconnect()
        }
    }

    private fun friendlyHttpMessage(code: Int, body: String): String = when (code) {
        404 -> "Endpoint not found — ensure QuickCart backend is running on :8006"
        503, 502 -> "Backend unavailable — start uvicorn and retry"
        else -> if (body.length > 120) "Request failed ($code)" else "Request failed ($code): $body"
    }
}

class ApiException(
    val status: Int,
    val code: String,
    override val message: String,
) : Exception(message)