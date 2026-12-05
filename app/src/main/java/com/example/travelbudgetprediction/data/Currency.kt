package com.example.travelbudgetprediction.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.Request
import java.text.NumberFormat
import java.util.Locale
import kotlin.math.abs
import kotlin.math.roundToLong

data class CurrencyInfo(val code: String, val name: String, val symbol: String)

val CURRENCIES = listOf(
    CurrencyInfo("USD", "US Dollar", "$"),
    CurrencyInfo("LKR", "Sri Lankan Rupee", "Rs "),
    CurrencyInfo("EUR", "Euro", "€"),
    CurrencyInfo("GBP", "British Pound", "£"),
    CurrencyInfo("INR", "Indian Rupee", "₹"),
    CurrencyInfo("AUD", "Australian Dollar", "A$"),
    CurrencyInfo("CNY", "Chinese Yuan", "CN¥"),
    CurrencyInfo("JPY", "Japanese Yen", "¥"),
    CurrencyInfo("RUB", "Russian Ruble", "₽"),
    CurrencyInfo("CAD", "Canadian Dollar", "C$"),
    CurrencyInfo("CHF", "Swiss Franc", "CHF "),
)

data class CurrencyState(
    val code: String = "USD",
    /** Units of each currency per 1 USD. */
    val perUsd: Map<String, Double> = mapOf(
        "USD" to 1.0, "LKR" to 300.0, "EUR" to 0.92, "GBP" to 0.78, "INR" to 84.5, "AUD" to 1.52,
        "CNY" to 7.2, "JPY" to 150.0, "RUB" to 92.0, "CAD" to 1.38, "CHF" to 0.88,
    ),
    val live: Boolean = false,
) {
    val info: CurrencyInfo get() = CURRENCIES.first { it.code == code }

    /** Formats an LKR amount from the API in the chosen currency. */
    fun format(lkr: Double, signed: Boolean = false): String {
        val v = if (code == "LKR") lkr else lkr / (perUsd["LKR"] ?: 300.0) * (perUsd[code] ?: 1.0)
        val n = NumberFormat.getIntegerInstance(Locale.US).format(abs(v).roundToLong())
        val sign = when {
            v < 0 -> "−"
            signed && v > 0 -> "+"
            else -> ""
        }
        return sign + info.symbol + n
    }
}

/** Live exchange rates (no personal data is sent), with saved rates as a fallback. */
class CurrencyRepo(private val prefs: Prefs) {
    private val _state = MutableStateFlow(CurrencyState(code = prefs.currency))
    val state: StateFlow<CurrencyState> = _state.asStateFlow()

    fun select(code: String) {
        prefs.currency = code
        _state.update { it.copy(code = code) }
    }

    /** The company's own LKR rate from the backend, used until live rates arrive. */
    fun setCompanyLkrRate(lkrPerUsd: Double) {
        if (!_state.value.live) _state.update { it.copy(perUsd = it.perUsd + ("LKR" to lkrPerUsd)) }
    }

    suspend fun refresh(): Boolean = withContext(Dispatchers.IO) {
        runCatching {
            val req = Request.Builder().url("https://open.er-api.com/v6/latest/USD").build()
            ApiFactory.http.newCall(req).execute().use { res ->
                val root = AppJson.parseToJsonElement(res.body!!.string()).jsonObject
                val rates = root["rates"]!!.jsonObject
                val picked = CURRENCIES.associate { c -> c.code to rates[c.code]?.jsonPrimitive?.double }
                    .filterValues { it != null && it > 0 }.mapValues { it.value!! }
                _state.update { it.copy(perUsd = it.perUsd + picked, live = true) }
            }
        }.isSuccess
    }
}
