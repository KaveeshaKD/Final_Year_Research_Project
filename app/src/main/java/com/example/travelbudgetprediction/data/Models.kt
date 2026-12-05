package com.example.travelbudgetprediction.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/* Request and response bodies of the Component 1 FastAPI backend. Amounts are in LKR. */

@Serializable
data class TripRequest(
    val pickup: String,
    val destinations: List<String>,
    val dropoff: String,
    @SerialName("start_date") val startDate: String,
    val days: Int,
    @SerialName("group_size") val groupSize: Int,
    val vehicle: String,
)

@Serializable
data class StopInfo(
    val name: String,
    val role: String,
    val lat: Double,
    val lng: Double,
    val region: String,
    val district: String = "",
    val date: String,
    val day: Int,
    val season: String,
)

@Serializable
data class LegInfo(
    val start: String,
    val end: String,
    val km: Double,
    val hours: Double,
    val day: Int = 0,
    /** [lat, lng] points along the real road. */
    val path: List<List<Double>> = emptyList(),
)

/** A shorter order to visit the same destinations. */
@Serializable
data class BestOrder(val destinations: List<String>, val km: Double, @SerialName("saves_km") val savesKm: Double)

/** Road route from GET /route. */
@Serializable
data class RouteResult(
    @SerialName("on_roads") val onRoads: Boolean = false,
    @SerialName("distance_km") val distanceKm: Double,
    @SerialName("driving_hours") val drivingHours: Double,
    val legs: List<LegInfo>,
    @SerialName("best_order") val bestOrder: BestOrder? = null,
)

@Serializable
data class CostPart(val key: String, val label: String, val lkr: Double)

@Serializable
data class VehicleOption(
    val vehicle: String,
    val capacity: Int,
    val fits: Boolean,
    @SerialName("cost_lkr") val costLkr: Double? = null,
    @SerialName("selling_price_lkr") val sellingPriceLkr: Double? = null,
)

@Serializable
data class Prediction(
    val stops: List<StopInfo>,
    val legs: List<LegInfo>,
    @SerialName("on_roads") val onRoads: Boolean = false,
    @SerialName("best_order") val bestOrder: BestOrder? = null,
    val season: String,
    @SerialName("distance_km") val distanceKm: Double,
    @SerialName("driving_hours") val drivingHours: Double,
    @SerialName("fuel_type") val fuelType: String,
    @SerialName("fuel_price_lkr") val fuelPriceLkr: Double,
    val model: String,
    @SerialName("cost_lkr") val costLkr: Double,
    @SerialName("range_pct") val rangePct: Double,
    val breakdown: List<CostPart>,
    val margin: Double,
    @SerialName("selling_price_lkr") val sellingPriceLkr: Double,
    @SerialName("price_low_lkr") val priceLowLkr: Double,
    @SerialName("price_high_lkr") val priceHighLkr: Double,
    @SerialName("service_fee_lkr") val serviceFeeLkr: Double,
    val vehicles: List<VehicleOption>,
    @SerialName("lkr_per_usd") val lkrPerUsd: Double,
)

@Serializable
data class BookingRequest(
    val pickup: String,
    val destinations: List<String>,
    val dropoff: String,
    @SerialName("start_date") val startDate: String,
    val days: Int,
    @SerialName("group_size") val groupSize: Int,
    val vehicle: String,
    @SerialName("lead_traveller") val leadTraveller: String,
    val email: String?,
    val phone: String?,
    @SerialName("flight_no") val flightNo: String?,
    val country: String?,
    @SerialName("payment_option") val paymentOption: String,
)

@Serializable
data class Booking(
    val id: String,
    val pickup: String,
    val destinations: List<String>,
    val dropoff: String,
    @SerialName("start_date") val startDate: String,
    val days: Int,
    @SerialName("group_size") val groupSize: Int,
    val vehicle: String,
    val season: String,
    @SerialName("distance_km") val distanceKm: Double,
    @SerialName("selling_price_lkr") val sellingPriceLkr: Double,
    val breakdown: List<CostPart> = emptyList(),
    @SerialName("lead_traveller") val leadTraveller: String,
    val email: String? = null,
    val phone: String? = null,
    @SerialName("flight_no") val flightNo: String? = null,
    val country: String? = null,
    @SerialName("payment_option") val paymentOption: String,
    val source: String,
    val status: String,
    @SerialName("driver_name") val driverName: String? = null,
    @SerialName("driver_phone") val driverPhone: String? = null,
    @SerialName("vehicle_detail") val vehicleDetail: String? = null,
    /** Message from CeylonGo staff when they confirm or decline the booking. */
    @SerialName("client_message") val clientMessage: String? = null,
    @SerialName("handled_by") val handledBy: String? = null,
    @SerialName("created_at") val createdAt: String,
) {
    val stops: List<String> get() = listOf(pickup) + destinations + dropoff
}

@Serializable
data class Place(
    val name: String,
    val lat: Double,
    val lng: Double,
    val region: String,
    val district: String = "",
    val kind: String = "",
    /** One of the company's popular places (from the trip dataset). */
    val popular: Boolean = false,
) {
    val subtitle: String get() = listOf(kind.takeIf { !popular && it.isNotBlank() && it != "Town" }, district.ifBlank { region })
        .filterNotNull().joinToString(" · ")
}

@Serializable
data class ClientConfig(
    @SerialName("lkr_per_usd") val lkrPerUsd: Double = 300.0,
    @SerialName("default_margin") val defaultMargin: Double = 0.175,
    @SerialName("range_pct") val rangePct: Double = 6.0,
    val model: String = "",
    @SerialName("road_factor") val roadFactor: Double = 1.45,
    @SerialName("avg_speed_kmh") val avgSpeedKmh: Double = 38.0,
)



/** A price the tourist bookmarked on the estimate screen (kept on the phone). */
@Serializable
data class SavedQuote(
    val trip: TripRequest,
    val priceLkr: Double,
    val season: String,
    val savedAt: String,
)

/** A message for the tourist from the server, e.g. "Your booking is confirmed". */
@Serializable
data class AppNotification(
    val id: Long,
    @SerialName("booking_id") val bookingId: String,
    val kind: String,
    val title: String,
    val body: String,
)

@Serializable
data class DeviceRequest(val token: String, val email: String, val platform: String = "android")
