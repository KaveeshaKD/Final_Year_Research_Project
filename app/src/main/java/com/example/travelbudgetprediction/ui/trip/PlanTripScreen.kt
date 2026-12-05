package com.example.travelbudgetprediction.ui.trip

import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.WindowInsets
import kotlinx.coroutines.delay
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.material.icons.filled.Route
import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Map
import androidx.compose.material.icons.filled.Place
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SelectableDates
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.travelbudgetprediction.data.Place
import com.example.travelbudgetprediction.data.Prediction
import com.example.travelbudgetprediction.ui.components.CgCard
import com.example.travelbudgetprediction.ui.components.CtaButton
import com.example.travelbudgetprediction.ui.components.CurrencyButton
import com.example.travelbudgetprediction.ui.components.mapRoute
import com.example.travelbudgetprediction.ui.components.RouteMap
import com.example.travelbudgetprediction.ui.components.SeasonTag
import com.example.travelbudgetprediction.ui.components.SectionLabel
import com.example.travelbudgetprediction.ui.components.Stepper
import com.example.travelbudgetprediction.ui.components.TopBar
import com.example.travelbudgetprediction.ui.theme.DeepTeal
import com.example.travelbudgetprediction.ui.theme.IceBlue
import com.example.travelbudgetprediction.ui.theme.Line
import com.example.travelbudgetprediction.ui.theme.Mist
import com.example.travelbudgetprediction.ui.theme.Muted
import com.example.travelbudgetprediction.ui.theme.Navy
import com.example.travelbudgetprediction.ui.theme.Orange
import com.example.travelbudgetprediction.ui.theme.Sun
import com.example.travelbudgetprediction.ui.theme.Teal
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import kotlin.math.roundToInt

val DAY_MONTH: DateTimeFormatter = DateTimeFormatter.ofPattern("d MMM")
val DAY_MONTH_YEAR: DateTimeFormatter = DateTimeFormatter.ofPattern("d MMM yyyy")

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun PlanTripScreen(vm: TripViewModel, onBack: () -> Unit, onPredict: () -> Unit) {
    val f by vm.form.collectAsStateWithLifecycle()
    val est by vm.estimate.collectAsStateWithLifecycle()
    val places by vm.places.collectAsStateWithLifecycle()
    val cur by vm.currency.collectAsStateWithLifecycle()
    val ctx = LocalContext.current
    val pred: Prediction? = when (val e = est) {
        is EstimateState.Ready -> e.prediction
        is EstimateState.Loading -> e.previous
        else -> null
    }?.takeIf { f.problem == null }
    val route by vm.route.collectAsStateWithLifecycle()
    val map = mapRoute(f.stops, route, vm::place)
    // The route belongs to the current stops when the map could use its road shape.
    val routeNow = route?.takeIf { f.problem == null && map.stops.size == f.stops.size && (map.roads.isNotEmpty() || !it.onRoads) }

    Column(
        Modifier.fillMaxSize().statusBarsPadding().verticalScroll(rememberScrollState())
            .padding(start = 18.dp, end = 18.dp, top = 12.dp, bottom = 40.dp),
    ) {
        TopBar("Plan Trip Cost", onBack) { CurrencyButton(cur, vm::selectCurrency) { vm.refreshRates() } }
        Text(
            "Tell us about your tour. Our model predicts the transport cost from the company's past trips.",
            style = MaterialTheme.typography.bodySmall, color = Muted, modifier = Modifier.padding(top = 14.dp),
        )

        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Column(Modifier.weight(1f)) {
                SectionLabel("Start date")
                DateField(f.startDate, vm::setDate)
            }
            Column(Modifier.weight(1f)) {
                SectionLabel("Number of days")
                Stepper("${f.days}", { vm.changeDays(-1) }, { vm.changeDays(1) }, "Fewer days", "More days")
            }
        }

        SectionLabel("Pickup location")
        SinglePlaceField(f.pickup, "Pickup location", Teal, places, vm::search, onPick = vm::setPickup, onClear = { vm.setPickup("") })

        SectionLabel("Destinations (in visiting order)")
        Column(
            Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(Color.White)
                .border(1.5.dp, Line, RoundedCornerShape(16.dp)).padding(8.dp),
        ) {
            if (f.destinations.isNotEmpty()) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    f.destinations.forEachIndexed { i, d -> StopChip("${i + 1}. $d", IceBlue, DeepTeal) { vm.removeDestination(i) } }
                }
                Spacer(Modifier.height(6.dp))
            }
            PlaceSearch("Search any town or place in Sri Lanka…", places, vm::search, vm::addDestination)
        }
        routeNow?.bestOrder?.takeIf { it.destinations != f.destinations }?.let { b ->
            BestOrderCard(b.destinations, b.savesKm) { vm.useOrder(b.destinations) }
        }

        Row(Modifier.fillMaxWidth().padding(top = 14.dp, bottom = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("Drop-off location", style = MaterialTheme.typography.labelMedium, color = Muted, modifier = Modifier.weight(1f))
            if (f.pickup.isNotBlank() && f.pickup != f.dropoff) LinkText("Same as pickup", vm::dropoffSameAsPickup)
            if (f.pickup.isNotBlank() && f.dropoff.isNotBlank()) LinkText("⇅ Swap", vm::swapEnds)
        }
        SinglePlaceField(f.dropoff, "Drop-off location", Orange, places, vm::search, onPick = vm::setDropoff, onClear = { vm.setDropoff("") })

        Row(Modifier.padding(top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Filled.Map, null, Modifier.size(14.dp), tint = Muted)
            Spacer(Modifier.width(6.dp))
            Text(
                f.problem ?: routeNow?.let {
                    val how = if (it.onRoads) "by road" else "estimated (offline)"
                    "${it.distanceKm.roundToInt()} km $how · about ${it.drivingHours.roundToInt()} h driving"
                } ?: "Finding the best road route…",
                style = MaterialTheme.typography.bodySmall, color = Muted,
            )
        }

        if (pred != null) {
            CgCard(Modifier.padding(top = 12.dp), padding = androidx.compose.foundation.layout.PaddingValues(horizontal = 14.dp, vertical = 12.dp)) {
                Row(Modifier.fillMaxWidth().padding(bottom = 4.dp)) {
                    Text("Season at each destination", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    Text("from your dates", style = MaterialTheme.typography.bodySmall, color = Muted)
                }
                pred.stops.forEachIndexed { i, s ->
                    val prefix = when (s.role) { "pickup" -> "Pickup · "; "dropoff" -> "Drop-off · "; else -> "$i. " }
                    Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(prefix + s.name, style = MaterialTheme.typography.titleSmall, fontSize = 13.sp)
                            Text("${LocalDate.parse(s.date).format(DAY_MONTH)} · ${s.region}", style = MaterialTheme.typography.bodySmall, color = Muted)
                        }
                        SeasonTag(s.season)
                    }
                }
            }
        }

        SectionLabel("Route preview · pickup in blue, drop-off in orange")
        RouteMap(
            map,
            Modifier.fillMaxWidth().height(240.dp).clip(RoundedCornerShape(20.dp)),
            interactive = false,
        )

        CgCard(Modifier.padding(top = 12.dp), padding = androidx.compose.foundation.layout.PaddingValues(horizontal = 14.dp, vertical = 12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text("Travel season for pricing", style = MaterialTheme.typography.titleSmall)
                    Text("Set automatically from your dates and destinations", style = MaterialTheme.typography.bodySmall, color = Muted)
                }
                SeasonTag(pred?.season ?: "—")
            }
        }

        SectionLabel("Group size")
        Stepper(
            "${f.groupSize} traveller${if (f.groupSize > 1) "s" else ""}",
            { vm.changeGroup(-1) }, { vm.changeGroup(1) }, "Fewer travellers", "More travellers",
        )

        SectionLabel("Vehicle type")
        VehicleChips(f.vehicle, f.groupSize, vm::setVehicle)

        Spacer(Modifier.height(22.dp))
        CtaButton("Predict transport cost", icon = Icons.AutoMirrored.Filled.ArrowForward, onClick = {
            val p = f.problem
            if (p != null) Toast.makeText(ctx, p, Toast.LENGTH_SHORT).show() else onPredict()
        })
    }
}

/** The router found a shorter order for the same destinations. */
@Composable
private fun BestOrderCard(order: List<String>, savesKm: Double, onUse: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(top = 8.dp).clip(RoundedCornerShape(16.dp)).background(IceBlue)
            .padding(horizontal = 14.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(Icons.Filled.Route, null, Modifier.size(20.dp), tint = DeepTeal)
        Spacer(Modifier.width(10.dp))
        Column(Modifier.weight(1f)) {
            Text("Shorter route: save ${savesKm.roundToInt()} km", style = MaterialTheme.typography.titleSmall, color = DeepTeal)
            Text(order.joinToString(" → "), style = MaterialTheme.typography.bodySmall, color = Navy)
        }
        Spacer(Modifier.width(8.dp))
        Text(
            "Use it", color = Color.White, style = MaterialTheme.typography.labelMedium,
            modifier = Modifier.clip(CircleShape).background(DeepTeal).clickable(onClick = onUse).padding(horizontal = 14.dp, vertical = 8.dp),
        )
    }
}

@Composable
fun VehicleChips(selected: String, groupSize: Int, onSelect: (String) -> Unit) {
    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        VEHICLE_CAPACITY.forEach { (v, cap) ->
            val ok = cap >= groupSize
            val on = v == selected
            Column(
                Modifier.weight(1f).clip(RoundedCornerShape(14.dp))
                    .background(if (on) Sun else Color.White)
                    .border(1.5.dp, if (on) Sun else Line, RoundedCornerShape(14.dp))
                    .clickable(enabled = ok) { onSelect(v) }
                    .padding(vertical = 10.dp, horizontal = 4.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                val alpha = if (ok) 1f else .45f
                Text(v, style = MaterialTheme.typography.labelMedium, color = Navy.copy(alpha), maxLines = 1)
                Text("≤$cap pax", fontSize = 10.sp, fontWeight = FontWeight.SemiBold, color = Navy.copy(alpha * .75f))
            }
        }
    }
}

@Composable
private fun LinkText(text: String, onClick: () -> Unit) {
    Text(
        text, color = Teal, style = MaterialTheme.typography.labelMedium,
        modifier = Modifier.clip(RoundedCornerShape(6.dp)).clickable(onClick = onClick).padding(horizontal = 6.dp, vertical = 4.dp),
    )
}

@Composable
private fun StopChip(text: String, bg: Color, fg: Color, onRemove: () -> Unit) {
    Row(
        Modifier.clip(CircleShape).background(bg).padding(start = 10.dp, end = 5.dp, top = 5.dp, bottom = 5.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(text, color = fg, style = MaterialTheme.typography.labelMedium)
        Spacer(Modifier.width(5.dp))
        Box(
            Modifier.size(22.dp).clip(CircleShape).background(Color.White.copy(alpha = .8f)).clickable(onClickLabel = "Remove $text", onClick = onRemove),
            contentAlignment = Alignment.Center,
        ) { Icon(Icons.Filled.Close, "Remove", Modifier.size(13.dp), tint = DeepTeal) }
    }
}

/** A pickup or drop-off: a coloured chip when chosen, a search box when empty. */
@Composable
private fun SinglePlaceField(
    value: String, hint: String, color: Color, popular: List<Place>, search: suspend (String) -> List<Place>,
    onPick: (String) -> Unit, onClear: () -> Unit,
) {
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(Color.White)
            .border(1.5.dp, Line, RoundedCornerShape(16.dp)).padding(8.dp),
    ) {
        if (value.isNotBlank()) {
            StopChip(value, color, Color.White, onClear)
            Spacer(Modifier.height(6.dp))
        }
        PlaceSearch(if (value.isBlank()) "Search $hint…" else "Change ${hint.lowercase()}…", popular, search) { onPick(it) }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun PlaceSearch(hint: String, popular: List<Place>, search: suspend (String) -> List<Place>, onPick: (String) -> Unit) {
    var q by rememberSaveable { mutableStateOf("") }
    var focused by remember { mutableStateOf(false) }
    var results by remember { mutableStateOf(emptyList<Place>()) }
    var searching by remember { mutableStateOf(false) }
    LaunchedEffect(q) {
        val t = q.trim()
        if (t.isEmpty()) { results = emptyList(); searching = false; return@LaunchedEffect }
        searching = true
        delay(220) // wait until the tourist stops typing
        results = search(t)
        searching = false
    }
    // Before typing: the company's popular places as quick picks, while the keyboard is open.
    val typing = focused && WindowInsets.isImeVisible
    val shown = if (q.isBlank()) (if (typing) popular.take(8) else emptyList()) else results
    Column {
        Row(
            Modifier.fillMaxWidth().height(42.dp).clip(RoundedCornerShape(12.dp)).background(Mist).padding(horizontal = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Filled.Search, null, Modifier.size(18.dp), tint = Teal)
            Spacer(Modifier.width(8.dp))
            Box(Modifier.weight(1f)) {
                if (q.isEmpty()) Text(hint, color = Muted.copy(.8f), fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                BasicTextField(
                    q, { q = it }, singleLine = true,
                    modifier = Modifier.fillMaxWidth().onFocusChanged { focused = it.isFocused },
                    textStyle = TextStyle(color = Navy, fontSize = 13.sp, fontWeight = FontWeight.SemiBold),
                )
            }
            if (searching) CircularProgressIndicator(Modifier.size(16.dp), color = Teal, strokeWidth = 2.dp)
        }
        if (q.isBlank() && shown.isNotEmpty()) Text(
            "Popular places", style = MaterialTheme.typography.labelSmall, color = Muted,
            modifier = Modifier.padding(start = 10.dp, top = 8.dp),
        )
        if (q.isNotBlank() || shown.isNotEmpty()) {
            Column(Modifier.padding(top = 4.dp)) {
                if (q.isNotBlank() && results.isEmpty() && !searching) Text(
                    "No place called \"${q.trim()}\". Check the spelling, or try the nearest town.",
                    style = MaterialTheme.typography.bodySmall, color = Muted, modifier = Modifier.padding(10.dp),
                )
                shown.forEach { p ->
                    Row(
                        Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp)).clickable { onPick(p.name); q = "" }.padding(10.dp),
                        verticalAlignment = Alignment.Top,
                    ) {
                        Icon(Icons.Filled.Place, null, Modifier.size(18.dp), tint = Orange)
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f)) {
                            Text(p.name, style = MaterialTheme.typography.titleSmall, fontSize = 13.sp)
                            Text(p.subtitle, style = MaterialTheme.typography.bodySmall, color = Muted, fontSize = 11.sp)
                        }
                        if (p.popular) Text("Popular", color = DeepTeal, fontSize = 10.sp, fontWeight = FontWeight.Bold)
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun DateField(date: LocalDate, onPick: (LocalDate) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Row(
        Modifier.fillMaxWidth().height(48.dp).clip(RoundedCornerShape(16.dp)).background(Color.White)
            .border(1.5.dp, Line, RoundedCornerShape(16.dp)).clickable(onClickLabel = "Choose start date") { open = true }
            .padding(horizontal = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(date.format(DAY_MONTH_YEAR), style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
        Icon(Icons.Filled.CalendarMonth, null, Modifier.size(18.dp), tint = Navy)
    }
    if (open) {
        val today = LocalDate.now()
        val state = rememberDatePickerState(
            initialSelectedDateMillis = date.atStartOfDay().toInstant(ZoneOffset.UTC).toEpochMilli(),
            selectableDates = object : SelectableDates {
                override fun isSelectableDate(utcTimeMillis: Long): Boolean =
                    !Instant.ofEpochMilli(utcTimeMillis).atZone(ZoneOffset.UTC).toLocalDate().isBefore(today)
                override fun isSelectableYear(year: Int) = year in today.year..today.year + 2
            },
        )
        DatePickerDialog(
            onDismissRequest = { open = false },
            confirmButton = {
                TextButton(onClick = {
                    state.selectedDateMillis?.let { onPick(Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate()) }
                    open = false
                }) { Text("OK") }
            },
            dismissButton = { TextButton(onClick = { open = false }) { Text("Cancel") } },
        ) { DatePicker(state) }
    }
}
