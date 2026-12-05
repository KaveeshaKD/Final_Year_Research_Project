package com.example.travelbudgetprediction.data

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query
import java.io.IOException
import java.util.concurrent.TimeUnit

interface CeylonGoApi {
    @POST("budget/predict")
    suspend fun predict(@Body trip: TripRequest): Prediction

    @POST("bookings")
    suspend fun book(@Body booking: BookingRequest): Booking

    @GET("bookings")
    suspend fun bookings(@Query("email") email: String): List<Booking>

    @GET("bookings/{id}")
    suspend fun booking(@Path("id") id: String): Booking

    @POST("bookings/{id}/cancel")
    suspend fun cancel(@Path("id") id: String): Booking

    @GET("places")
    suspend fun places(@Query("q") q: String = "", @Query("limit") limit: Int = 12): List<Place>

    @GET("route")
    suspend fun route(@Query("places") places: List<String>): RouteResult

    @GET("config")
    suspend fun config(): ClientConfig

    @GET("notifications")
    suspend fun notifications(@Query("email") email: String, @Query("after_id") afterId: Long = 0): List<AppNotification>

    @POST("devices")
    suspend fun registerDevice(@Body device: DeviceRequest): retrofit2.Response<Unit>

}

val AppJson = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
    coerceInputValues = true
}

object ApiFactory {
    val http: OkHttpClient = OkHttpClient.Builder()
        .connectTimeout(8, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .addInterceptor(HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC })
        .build()

    fun create(baseUrl: String): CeylonGoApi = Retrofit.Builder()
        .baseUrl(if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/")
        .client(http)
        .addConverterFactory(AppJson.asConverterFactory("application/json".toMediaType()))
        .build()
        .create(CeylonGoApi::class.java)
}

/** A message a tourist can understand, from any error the API call threw. */
fun Throwable.friendlyMessage(): String = when (this) {
    is HttpException -> {
        val body = response()?.errorBody()?.string().orEmpty()
        val detail = runCatching { AppJson.parseToJsonElement(body).jsonObject["detail"] }.getOrNull()
        if (detail is JsonPrimitive && detail.isString) detail.content
        else if (detail is JsonObject || detail != null) "Please check the trip details and try again"
        else "The server answered with error ${code()}"
    }
    is IOException -> "Can't reach the CeylonGo server. Make sure it is running on your computer (double-click start-backend.bat), then try again."
    else -> message ?: "Something went wrong"
}
