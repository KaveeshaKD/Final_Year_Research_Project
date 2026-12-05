package com.example.travelbudgetprediction.ui.trip

import androidx.compose.runtime.getValue
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.DirectionsCar
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.travelbudgetprediction.ui.components.CtaButton
import com.example.travelbudgetprediction.data.RouteResult
import com.example.travelbudgetprediction.ui.components.mapRoute
import com.example.travelbudgetprediction.ui.components.Pill
import com.example.travelbudgetprediction.ui.components.RoundIcon
import com.example.travelbudgetprediction.ui.components.RouteMap
import com.example.travelbudgetprediction.ui.components.Tag
import com.example.travelbudgetprediction.ui.theme.Line
import com.example.travelbudgetprediction.ui.theme.Muted
import com.example.travelbudgetprediction.ui.theme.Navy
import com.example.travelbudgetprediction.ui.theme.Orange
import com.example.travelbudgetprediction.ui.theme.Sun
import com.example.travelbudgetprediction.ui.theme.Teal
import java.util.Locale
import kotlin.math.roundToInt

data class ItineraryStop(val name: String, val day: Int?, val nextKm: Double?, val nextHours: Double?, val nextName: String?)

@Composable
fun RouteScreen(vm: TripViewModel, onBack: () -> Unit, onContinue: () -> Unit) {
    val f by vm.form.collectAsStateWithLifecycle()
    val est by vm.estimate.collectAsStateWithLifecycle()
    val route by vm.route.collectAsStateWithLifecycle()
    val p = (est as? EstimateState.Ready)?.prediction ?: (est as? EstimateState.Loading)?.previous
    val ctx = LocalContext.current

    // The prediction carries the same road route; use whichever matches the current stops.
    val fromPrediction = p?.let { RouteResult(it.onRoads, it.distanceKm, it.drivingHours, it.legs) }
    val map = mapRoute(f.stops, route, vm::place).takeIf { it.roads.isNotEmpty() }
        ?: mapRoute(f.stops, fromPrediction, vm::place)
    val itinerary = p?.stops?.mapIndexed { i, s ->
        val leg = p.legs.getOrNull(i)
        ItineraryStop(s.name, s.day, leg?.km, leg?.hours, leg?.end)
    } ?: emptyList()

    Box(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            RouteMap(map, Modifier.fillMaxWidth().height(440.dp))
            Column(
                Modifier.offset(y = (-24).dp).clip(RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp)).background(Color.White)
                    .padding(start = 20.dp, end = 20.dp, top = 12.dp, bottom = 110.dp),
            ) {
                Box(Modifier.align(Alignment.CenterHorizontally).size(width = 40.dp, height = 5.dp).clip(CircleShape).background(Line))
                Spacer(Modifier.height(12.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Trip route · ${f.days} days", style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                    Text(
                        "Open in Google Maps ↗", style = MaterialTheme.typography.labelMedium, color = Teal,
                        modifier = Modifier.clickable { ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(googleMapsUrl(f.stops)))) }.padding(4.dp),
                    )
                }
                Spacer(Modifier.height(12.dp))
                Itinerary(itinerary)
            }
        }
        Row(
            Modifier.statusBarsPadding().padding(16.dp).fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            RoundIcon(Icons.AutoMirrored.Filled.ArrowBack, "Back", onBack)
            Spacer(Modifier.weight(1f))
            if (p != null) Pill("${p.distanceKm.roundToInt()} km · ~${p.drivingHours.roundToInt()} h driving", Color.White, Navy)
        }
        CtaButton(
            "Continue to booking", onContinue, icon = Icons.AutoMirrored.Filled.ArrowForward,
            modifier = Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(horizontal = 18.dp, vertical = 18.dp),
            enabled = p != null,
        )
    }
}

/** Day-by-day timeline: each stop, and the drive to the next one. */
@Composable
fun Itinerary(stops: List<ItineraryStop>) {
    stops.forEachIndexed { i, s ->
        val color = when (i) { 0 -> Teal; stops.lastIndex -> Orange; else -> Sun }
        Row {
            Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.width(22.dp)) {
                Box(Modifier.padding(top = 3.dp).size(14.dp).clip(CircleShape).background(Navy).padding(2.dp).clip(CircleShape).background(color))
                if (i < stops.lastIndex) Box(Modifier.width(2.dp).height(44.dp).background(Line))
            }
            Spacer(Modifier.width(10.dp))
            Column(Modifier.weight(1f).padding(bottom = 10.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(s.name, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    if (s.day != null) Tag("Day ${s.day}")
                }
                if (s.nextKm != null && s.nextName != null) {
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(top = 2.dp)) {
                        Icon(Icons.Filled.DirectionsCar, null, Modifier.size(13.dp), tint = Muted)
                        Spacer(Modifier.width(4.dp))
                        Text(
                            "${s.nextKm.roundToInt()} km · ~${String.format(Locale.US, "%.1f", s.nextHours ?: 0.0)} h to ${s.nextName}",
                            style = MaterialTheme.typography.bodySmall, color = Muted,
                        )
                    }
                }
            }
        }
    }
}

fun googleMapsUrl(stops: List<String>): String {
    // "Ella (Badulla)" -> "Ella, Badulla, Sri Lanka" so Google finds the right town.
    fun q(s: String) = Uri.encode(s.replace(" (", ", ").removeSuffix(")") + ", Sri Lanka")
    val sb = StringBuilder("https://www.google.com/maps/dir/?api=1&travelmode=driving")
    sb.append("&origin=").append(q(stops.first())).append("&destination=").append(q(stops.last()))
    if (stops.size > 2) sb.append("&waypoints=").append(stops.subList(1, stops.size - 1).joinToString("%7C") { q(it) })
    return sb.toString()
}
