package com.quickcart.delivery.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL

/**
 * Thin HTTP client for QuickCart delivery partner APIs.
 * Default base URL: emulator host loopback to backend on :8006.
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

    fun clearSession() {
        token = null
        tokenStore.clear()
    }

    suspend fun getPartnerMe(): PartnerProfile = withContext(Dispatchers.IO) {
        parsePartner(request("GET", "/delivery/me", null, auth = true))
    }

    suspend fun patchAvailability(isAvailable: Boolean): PartnerProfile = withContext(Dispatchers.IO) {
        val body = JSONObject().put("is_available", isAvailable).toString()
        parsePartner(request("PATCH", "/delivery/me/availability", body, auth = true))
    }

    suspend fun listAssignments(): List<AssignmentDetail> = withContext(Dispatchers.IO) {
        val json = request("GET", "/delivery/assignments", null, auth = true)
        parseAssignmentList(json)
    }

    suspend fun getAssignment(id: String): AssignmentDetail = withContext(Dispatchers.IO) {
        parseAssignment(request("GET", "/delivery/assignments/$id", null, auth = true))
    }

    suspend fun acceptAssignment(id: String): AssignmentDetail = withContext(Dispatchers.IO) {
        parseAssignment(request("POST", "/delivery/assignments/$id/accept", null, auth = true))
    }

    suspend fun rejectAssignment(id: String) = withContext(Dispatchers.IO) {
        request("POST", "/delivery/assignments/$id/reject", null, auth = true)
    }

    suspend fun updateDeliveryStatus(id: String, status: String, note: String? = null): AssignmentDetail =
        withContext(Dispatchers.IO) {
            val body = JSONObject().put("status", status)
            if (!note.isNullOrBlank()) {
                body.put("note", note.trim())
            }
            parseAssignment(
                request(
                    "POST",
                    "/delivery/assignments/$id/status",
                    body.toString(),
                    auth = true,
                ),
            )
        }

    suspend fun listHistory(): List<AssignmentDetail> = withContext(Dispatchers.IO) {
        val json = request("GET", "/delivery/history", null, auth = true)
        parseAssignmentList(json)
    }

    suspend fun getEarnings(): EarningsSummary = withContext(Dispatchers.IO) {
        parseEarnings(request("GET", "/delivery/earnings", null, auth = true))
    }

    private fun parseEarnings(json: JSONObject): EarningsSummary = EarningsSummary(
        completedDeliveries = json.optInt("completed_deliveries", 0),
        feePerDeliveryInr = json.optString("fee_per_delivery_inr", "0"),
        totalEarningsInr = json.optString("total_earnings_inr", "0"),
        note = json.optString("note", ""),
    )

    private fun parsePartner(json: JSONObject): PartnerProfile {
        val earningsJson = json.optJSONObject("earnings_summary") ?: JSONObject()
        return PartnerProfile(
            userId = json.getString("user_id"),
            email = json.getString("email"),
            displayName = json.getString("display_name"),
            vehicleType = json.getString("vehicle_type"),
            isAvailable = json.getBoolean("is_available"),
            rating = json.optString("rating", "0"),
            totalDeliveries = json.optInt("total_deliveries", 0),
            earningsSummary = parseEarnings(earningsJson),
        )
    }

    private fun parseAssignmentList(json: JSONObject): List<AssignmentDetail> {
        val items = json.optJSONArray("items") ?: JSONArray()
        return buildList {
            for (i in 0 until items.length()) {
                add(parseAssignment(items.getJSONObject(i)))
            }
        }
    }

    private fun parseAssignment(json: JSONObject): AssignmentDetail {
        val orderJson = json.getJSONObject("order")
        val addressJson = orderJson.getJSONObject("address")
        val itemsJson = orderJson.optJSONArray("items") ?: JSONArray()
        val items = buildList {
            for (i in 0 until itemsJson.length()) {
                val item = itemsJson.getJSONObject(i)
                add(
                    AssignmentItem(
                        productName = item.getString("product_name"),
                        quantity = item.optInt("quantity", 1),
                        unitLabel = item.optString("unit_label", ""),
                    ),
                )
            }
        }
        val order = AssignmentOrder(
            id = orderJson.getString("id"),
            status = orderJson.getString("status"),
            total = orderJson.getString("total"),
            deliveryInstructions = orderJson.nullableString("delivery_instructions"),
            items = items,
            address = AssignmentAddress(
                line1 = addressJson.getString("line1"),
                line2 = addressJson.nullableString("line2"),
                city = addressJson.getString("city"),
                lat = addressJson.nullableString("lat"),
                lng = addressJson.nullableString("lng"),
            ),
            mapsGeoIntentUrl = orderJson.nullableString("maps_geo_intent_url"),
        )
        return AssignmentDetail(
            id = json.getString("id"),
            status = json.getString("status"),
            offeredAt = json.nullableString("offered_at"),
            acceptedAt = json.nullableString("accepted_at"),
            completedAt = json.nullableString("completed_at"),
            order = order,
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
            return if (text.isBlank()) JSONObject() else JSONObject(text)
        } finally {
            conn.disconnect()
        }
    }

    private fun friendlyHttpMessage(code: Int, body: String): String = when (code) {
        404 -> "Endpoint not found — ensure QuickCart backend M3 is running on :8006"
        503, 502 -> "Backend unavailable — start uvicorn and retry"
        else -> if (body.length > 120) "Request failed ($code)" else "Request failed ($code): $body"
    }
}

class ApiException(
    val status: Int,
    val code: String,
    override val message: String,
) : Exception(message)