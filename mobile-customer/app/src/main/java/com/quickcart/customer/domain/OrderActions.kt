package com.quickcart.customer.domain

import java.net.URLEncoder

object OrderActions {
    private val cancellable = setOf("placed", "confirmed", "picking", "packed")

    fun canCancel(status: String): Boolean = status in cancellable

    fun buildSearchPath(
        q: String?,
        categoryId: String? = null,
        brandId: String? = null,
        sort: String? = null,
        page: Int = 1,
    ): String {
        val params = buildList {
            if (!q.isNullOrBlank()) add("q=${enc(q.trim())}")
            if (!categoryId.isNullOrBlank()) add("category_id=${enc(categoryId)}")
            if (!brandId.isNullOrBlank()) add("brand_id=${enc(brandId)}")
            if (!sort.isNullOrBlank()) add("sort=${enc(sort)}")
            add("page=$page")
        }
        return "/search?" + params.joinToString("&")
    }

    private fun enc(value: String): String = URLEncoder.encode(value, Charsets.UTF_8.name())
}
