package com.example.travelbudgetprediction.ui.trip

import androidx.compose.runtime.getValue
import android.widget.Toast
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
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
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.BookmarkAdd
import androidx.compose.material.icons.filled.Map
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.travelbudgetprediction.data.CurrencyState
import com.example.travelbudgetprediction.data.Prediction
import com.example.travelbudgetprediction.ui.components.CgCard
import com.example.travelbudgetprediction.ui.components.CtaButton
import com.example.travelbudgetprediction.ui.components.CurrencyButton
import com.example.travelbudgetprediction.ui.components.ErrorCard
import com.example.travelbudgetprediction.ui.components.GhostButton
import com.example.travelbudgetprediction.ui.components.InfoRow
import com.example.travelbudgetprediction.ui.components.Pill
import com.example.travelbudgetprediction.ui.components.RoundIcon
import com.example.travelbudgetprediction.ui.components.Tag
import com.example.travelbudgetprediction.ui.components.TopBar
import com.example.travelbudgetprediction.ui.theme.Brown
import com.example.travelbudgetprediction.ui.theme.Divider
import com.example.travelbudgetprediction.ui.theme.Muted
import com.example.travelbudgetprediction.ui.theme.Navy
import com.example.travelbudgetprediction.ui.theme.Sky
import com.example.travelbudgetprediction.ui.theme.Sun
import com.example.travelbudgetprediction.ui.theme.Teal
import kotlin.math.roundToInt

@Composable
fun EstimateScreen(vm: TripViewModel, onBack: () -> Unit, onRoute: () -> Unit, onBook: () -> Unit) {
    val f by vm.form.collectAsStateWithLifecycle()
    val est by vm.estimate.collectAsStateWithLifecycle()
    val cur by vm.currency.collectAsStateWithLifecycle()
    val ctx = LocalContext.current

    Column(
        Modifier.fillMaxSize().statusBarsPadding().verticalScroll(rememberScrollState())
            .padding(start = 18.dp, end = 18.dp, top = 12.dp, bottom = 40.dp),
    ) {
        TopBar("Your Estimate", onBack) {
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                CurrencyButton(cur, vm::selectCurrency) { vm.refreshRates() }
                RoundIcon(Icons.Filled.BookmarkAdd, "Save quote", {
                    val ok = vm.saveQuote()
                    Toast.makeText(ctx, if (ok) "Quote saved to My bookings" else "Wait for the estimate first", Toast.LENGTH_SHORT).show()
                }, size = 40.dp)
            }
        }
        Spacer(Modifier.height(16.dp))

        when (val e = est) {
            is EstimateState.Error -> ErrorCard(e.message, vm::retry)
            EstimateState.Idle -> ErrorCard(f.problem ?: "Go back and enter your trip details.")
            is EstimateState.Loading -> if (e.previous == null) {
                Box(Modifier.fillMaxWidth().height(260.dp), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        CircularProgressIndicator(color = Teal)
                        Spacer(Modifier.height(12.dp))
                        Text("Predicting your transport cost…", color = Muted, style = MaterialTheme.typography.bodySmall)
                    }
                }
            } else EstimateBody(e.previous, f, cur, true, vm, onRoute, onBook, onBack)
            is EstimateState.Ready -> EstimateBody(e.prediction, f, cur, false, vm, onRoute, onBook, onBack)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun EstimateBody(
    p: Prediction, f: TripForm, cur: CurrencyState, updating: Boolean,
    vm: TripViewModel, onRoute: () -> Unit, onBook: () -> Unit, onEdit: () -> Unit,
) {
    CgCard(color = Sun, radius = 28.dp, padding = PaddingValues(20.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Pill("Estimated price")
            Spacer(Modifier.weight(1f))
            Text("±${p.rangePct.roundToInt()}% range", style = MaterialTheme.typography.labelMedium)
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(cur.format(p.sellingPriceLkr), fontSize = 44.sp, fontWeight = FontWeight.ExtraBold, letterSpacing = (-1).sp,
                modifier = Modifier.padding(top = 8.dp).alpha(if (updating) .5f else 1f))
            if (updating) { Spacer(Modifier.width(12.dp)); CircularProgressIndicator(Modifier.size(22.dp), color = Navy, strokeWidth = 2.5.dp) }
        }
        Text("Likely between ${cur.format(p.priceLowLkr)} – ${cur.format(p.priceHighLkr)}",
            style = MaterialTheme.typography.bodySmall, color = Brown, fontWeight = FontWeight.SemiBold)
        Spacer(Modifier.height(12.dp))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            listOf(f.vehicle, "${p.distanceKm.roundToInt()} km", "${f.days} days", "${f.groupSize} pax", p.season)
                .forEach { Tag(it, Color.White.copy(alpha = .6f)) }
        }
    }

    Spacer(Modifier.height(12.dp))
    CgCard(padding = PaddingValues(horizontal = 18.dp, vertical = 4.dp)) {
        p.breakdown.forEach { part ->
            val label = when (part.key) {
                "fuel" -> "Fuel (${p.distanceKm.roundToInt()} km)"
                "driver" -> "Driver · ${f.days} days"
                else -> part.label
            }
            InfoRow(label, cur.format(part.lkr, signed = part.key == "season_adjustment"))
        }
        InfoRow("Service & operator fee", cur.format(p.serviceFeeLkr), last = true)
    }

    Spacer(Modifier.height(12.dp))
    CgCard {
        Text("Compare vehicles", style = MaterialTheme.typography.titleSmall)
        val max = p.vehicles.mapNotNull { it.sellingPriceLkr }.maxOrNull() ?: 1.0
        p.vehicles.forEach { v ->
            val selected = v.vehicle == f.vehicle
            Column(
                Modifier.fillMaxWidth().clip(MaterialTheme.shapes.small)
                    .clickable(enabled = v.fits && !selected) { vm.setVehicle(v.vehicle) }
                    .alpha(if (v.fits) 1f else .45f).padding(top = 10.dp, bottom = 2.dp),
            ) {
                Row {
                    Text(
                        v.vehicle + when { selected -> " · selected"; !v.fits -> " · too small"; else -> "" },
                        style = MaterialTheme.typography.bodySmall,
                        fontWeight = if (selected) FontWeight.ExtraBold else FontWeight.Medium,
                        modifier = Modifier.weight(1f),
                    )
                    Text(v.sellingPriceLkr?.let { cur.format(it) } ?: "—", style = MaterialTheme.typography.labelMedium)
                }
                Spacer(Modifier.height(6.dp))
                LinearProgressIndicator(
                    progress = { ((v.sellingPriceLkr ?: 0.0) / max).toFloat() },
                    modifier = Modifier.fillMaxWidth().height(8.dp).clip(CircleShape),
                    color = if (selected) Sun else Sky, trackColor = Divider, drawStopIndicator = {}, gapSize = 0.dp,
                )
            }
        }
    }

    Text(
        "Predicted by the ${p.model} model trained on the company's past trips · fuel ${p.fuelType} at Rs ${p.fuelPriceLkr.roundToInt()}/L",
        style = MaterialTheme.typography.bodySmall, color = Muted, modifier = Modifier.padding(vertical = 12.dp),
    )

    CtaButton("View route on map", onRoute, color = Teal, icon = Icons.Filled.Map)
    Spacer(Modifier.height(10.dp))
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        GhostButton("Edit & recalculate", onEdit, Modifier.weight(1f))
        CtaButton("Book now", onBook, Modifier.weight(1f), enabled = !updating)
    }
}
