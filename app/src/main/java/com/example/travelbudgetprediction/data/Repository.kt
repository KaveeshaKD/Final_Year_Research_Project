package com.example.travelbudgetprediction.data

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/** The company's popular places, used offline. Any other town comes from GET /places?q=. */
val BUILT_IN_PLACES: List<Place> = listOf(
    Place("Colombo Airport", 7.1806, 79.8837, "West & south coast", popular = true),
    Place("Colombo", 6.9271, 79.8612, "West & south coast", popular = true),
    Place("Negombo", 7.2083, 79.8358, "West & south coast", popular = true),
    Place("Bentota", 6.4213, 80.0026, "West & south coast", popular = true),
    Place("Hikkaduwa", 6.1395, 80.1063, "West & south coast", popular = true),
    Place("Galle", 6.0535, 80.2210, "West & south coast", popular = true),
    Place("Unawatuna", 6.0098, 80.2489, "West & south coast", popular = true),
    Place("Mirissa", 5.9483, 80.4716, "West & south coast", popular = true),
    Place("Tangalle", 6.0243, 80.7941, "West & south coast", popular = true),
    Place("Wilpattu", 8.4400, 80.0300, "West & south coast", popular = true),
    Place("Kandy", 7.2906, 80.6337, "Hill country & Cultural Triangle", popular = true),
    Place("Pinnawala", 7.3006, 80.3870, "Hill country & Cultural Triangle", popular = true),
    Place("Kitulgala", 6.9906, 80.4176, "Hill country & Cultural Triangle", popular = true),
    Place("Nuwara Eliya", 6.9497, 80.7891, "Hill country & Cultural Triangle", popular = true),
    Place("Horton Plains", 6.8090, 80.8030, "Hill country & Cultural Triangle", popular = true),
    Place("Haputale", 6.7656, 80.9510, "Hill country & Cultural Triangle", popular = true),
    Place("Ella", 6.8667, 81.0466, "Hill country & Cultural Triangle", popular = true),
    Place("Sigiriya", 7.9570, 80.7603, "Hill country & Cultural Triangle", popular = true),
    Place("Dambulla", 7.8742, 80.6511, "Hill country & Cultural Triangle", popular = true),
    Place("Habarana", 8.0352, 80.7497, "Hill country & Cultural Triangle", popular = true),
    Place("Polonnaruwa", 7.9403, 81.0188, "Hill country & Cultural Triangle", popular = true),
    Place("Anuradhapura", 8.3114, 80.4037, "Hill country & Cultural Triangle", popular = true),
    Place("Trincomalee", 8.5874, 81.2152, "East & north coast", popular = true),
    Place("Pasikudah", 7.9290, 81.5610, "East & north coast", popular = true),
    Place("Batticaloa", 7.7102, 81.6924, "East & north coast", popular = true),
    Place("Arugam Bay", 6.8406, 81.8361, "East & north coast", popular = true),
    Place("Jaffna", 9.6615, 80.0255, "East & north coast", popular = true),
    Place("Yala", 6.3728, 81.5168, "Yala & southern parks", popular = true),
    Place("Udawalawe", 6.4740, 80.8987, "Yala & southern parks", popular = true),
)

class Repository(private val prefs: Prefs) {
    var api: CeylonGoApi = ApiFactory.create(prefs.serverUrl)
        private set

    /** Popular places, shown before the tourist types anything. */
    private val _places = MutableStateFlow(BUILT_IN_PLACES)
    val places: StateFlow<List<Place>> = _places.asStateFlow()

    /** Every place seen so far (popular + search results), by lower-case name: the map needs coordinates. */
    private val known = java.util.concurrent.ConcurrentHashMap<String, Place>().apply {
        BUILT_IN_PLACES.forEach { put(it.name.lowercase(), it) }
    }
    private val routes = java.util.concurrent.ConcurrentHashMap<List<String>, RouteResult>()

    private val _config = MutableStateFlow(ClientConfig())
    val config: StateFlow<ClientConfig> = _config.asStateFlow()

    fun changeServer(url: String) {
        prefs.serverUrl = url
        api = ApiFactory.create(prefs.serverUrl)
        routes.clear()
    }

    /** Loads popular places and pricing settings. Returns false if the server can't be reached. */
    suspend fun warmUp(): Boolean = runCatching {
        _config.value = api.config()
        _places.value = api.places(limit = 40).also { remember(it) }
    }.isSuccess

    private fun remember(list: List<Place>) = list.forEach { known[it.name.lowercase()] = it }

    fun place(name: String): Place? = known[name.lowercase()]

    /** Any town, village or tourist site in Sri Lanka. Offline: the popular places only. */
    suspend fun searchPlaces(q: String): List<Place> = runCatching { api.places(q.trim(), 15) }
        .onSuccess { remember(it) }
        .getOrElse {
            val t = q.trim().lowercase()
            BUILT_IN_PLACES.filter { p -> p.name.lowercase().contains(t) }.take(8)
        }

    /**
     * Route along real roads (from the server's router), cached per list of stops.
     * Offline: straight lines between the stops, so the map still shows the trip.
     */
    suspend fun route(stops: List<String>): RouteResult? {
        if (stops.size < 2) return null
        routes[stops]?.let { return it }
        return runCatching { api.route(stops) }
            .onSuccess { if (it.onRoads) routes[stops] = it }
            .getOrElse { straightRoute(stops) }
    }

    private fun straightRoute(stops: List<String>): RouteResult? {
        val cfg = _config.value
        val pts = stops.map { place(it) ?: return null }
        val legs = pts.zipWithNext().map { (a, b) ->
            val km = haversineKm(a, b) * cfg.roadFactor
            LegInfo(a.name, b.name, km, km / cfg.avgSpeedKmh, path = listOf(listOf(a.lat, a.lng), listOf(b.lat, b.lng)))
        }
        return RouteResult(false, legs.sumOf { it.km }, legs.sumOf { it.hours }, legs)
    }

    suspend fun predict(trip: TripRequest) = api.predict(trip)
    suspend fun book(b: BookingRequest) = api.book(b)
    suspend fun bookings(email: String) = api.bookings(email)
    suspend fun booking(id: String) = api.booking(id)
    suspend fun cancel(id: String) = api.cancel(id)
}

fun haversineKm(a: Place, b: Place): Double {
    val r = Math.PI / 180
    val dLat = (b.lat - a.lat) * r
    val dLng = (b.lng - a.lng) * r
    val x = sin(dLat / 2) * sin(dLat / 2) + cos(a.lat * r) * cos(b.lat * r) * sin(dLng / 2) * sin(dLng / 2)
    return 2 * 6371 * asin(sqrt(x))
}

/** Which day of the tour the i-th stop falls on (stops spread evenly, as the backend does). */
fun stopDay(i: Int, nStops: Int, days: Int): Int =
    if (nStops <= 1) 1 else Math.round(i * (days - 1).toDouble() / (nStops - 1)).toInt() + 1
