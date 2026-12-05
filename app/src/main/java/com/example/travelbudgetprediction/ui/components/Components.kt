package com.example.travelbudgetprediction.ui.components

import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.CurrencyExchange
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Remove
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.travelbudgetprediction.data.CURRENCIES
import com.example.travelbudgetprediction.data.CurrencyState
import com.example.travelbudgetprediction.ui.theme.Divider
import com.example.travelbudgetprediction.ui.theme.Line
import com.example.travelbudgetprediction.ui.theme.Mist
import com.example.travelbudgetprediction.ui.theme.Muted
import com.example.travelbudgetprediction.ui.theme.Navy
import com.example.travelbudgetprediction.ui.theme.Sky
import com.example.travelbudgetprediction.ui.theme.Sun
import com.example.travelbudgetprediction.ui.theme.seasonColors
import java.util.Locale

@Composable
fun CgCard(
    modifier: Modifier = Modifier,
    color: Color = Color.White,
    contentColor: Color = Navy,
    radius: Dp = 24.dp,
    padding: PaddingValues = PaddingValues(16.dp),
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val shape = RoundedCornerShape(radius)
    val m = modifier.fillMaxWidth()
    if (onClick != null) {
        Surface(onClick = onClick, modifier = m, shape = shape, color = color, contentColor = contentColor) {
            Column(Modifier.padding(padding), content = content)
        }
    } else {
        Surface(modifier = m, shape = shape, color = color, contentColor = contentColor) {
            Column(Modifier.padding(padding), content = content)
        }
    }
}

@Composable
fun Pill(text: String, bg: Color = Navy, fg: Color = Color.White) {
    Text(
        text, color = fg, style = MaterialTheme.typography.labelMedium,
        modifier = Modifier.clip(CircleShape).background(bg).padding(horizontal = 12.dp, vertical = 6.dp),
    )
}

@Composable
fun Tag(text: String, bg: Color = Mist, fg: Color = Navy) {
    Text(
        text, color = fg, style = MaterialTheme.typography.labelSmall, maxLines = 1,
        modifier = Modifier.clip(CircleShape).background(bg).padding(horizontal = 10.dp, vertical = 4.dp),
    )
}

@Composable
fun SeasonTag(season: String) {
    val (bg, fg) = seasonColors(season)
    Tag(season, bg, fg)
}

@Composable
fun SectionLabel(text: String, modifier: Modifier = Modifier) {
    Text(text, style = MaterialTheme.typography.labelMedium, color = Muted, modifier = modifier.padding(top = 14.dp, bottom = 6.dp))
}

@Composable
fun CtaButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    color: Color = Navy,
    contentColor: Color = Color.White,
    icon: ImageVector? = null,
    enabled: Boolean = true,
    loading: Boolean = false,
) {
    Button(
        onClick = onClick, enabled = enabled && !loading,
        modifier = modifier.fillMaxWidth().height(56.dp), shape = CircleShape,
        colors = ButtonDefaults.buttonColors(containerColor = color, contentColor = contentColor,
            disabledContainerColor = color.copy(alpha = .45f), disabledContentColor = contentColor.copy(alpha = .8f)),
    ) {
        if (loading) {
            CircularProgressIndicator(Modifier.size(22.dp), color = contentColor, strokeWidth = 2.5.dp)
        } else {
            Text(text, style = MaterialTheme.typography.labelLarge)
            if (icon != null) {
                Spacer(Modifier.width(10.dp)); Icon(icon, null)
            }
        }
    }
}

@Composable
fun GhostButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true) {
    OutlinedButton(
        onClick = onClick, enabled = enabled, modifier = modifier.fillMaxWidth().height(56.dp), shape = CircleShape,
        border = BorderStroke(1.5.dp, if (enabled) Navy else Line),
        colors = ButtonDefaults.outlinedButtonColors(contentColor = Navy),
    ) { Text(text, style = MaterialTheme.typography.labelLarge, textAlign = TextAlign.Center) }
}

@Composable
fun RoundIcon(
    icon: ImageVector, description: String, onClick: () -> Unit,
    bg: Color = Color.White, fg: Color = Navy, size: Dp = 44.dp, shadow: Boolean = true,
) {
    Box(
        Modifier.size(size).then(if (shadow) Modifier.shadow(6.dp, CircleShape, ambientColor = Navy.copy(.2f)) else Modifier)
            .clip(CircleShape).background(bg).clickable(onClickLabel = description, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) { Icon(icon, description, tint = fg, modifier = Modifier.size(size * .48f)) }
}

@Composable
fun TopBar(title: String, onBack: () -> Unit, actions: @Composable () -> Unit = { Spacer(Modifier.width(44.dp)) }) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
        RoundIcon(Icons.AutoMirrored.Filled.ArrowBack, "Back", onBack)
        Text(title, style = MaterialTheme.typography.titleMedium)
        actions()
    }
}

@Composable
fun InfoRow(label: String, value: String, valueColor: Color = Navy, last: Boolean = false, labelContent: (@Composable () -> Unit)? = null) {
    Row(Modifier.fillMaxWidth().padding(vertical = 11.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.weight(1f)) { labelContent?.invoke() ?: Text(label, style = MaterialTheme.typography.bodyMedium) }
        Text(value, style = MaterialTheme.typography.titleSmall, color = valueColor, textAlign = TextAlign.End)
    }
    if (!last) HorizontalDivider(color = Divider)
}

@Composable
fun Stepper(value: String, onMinus: () -> Unit, onPlus: () -> Unit, minusLabel: String, plusLabel: String) {
    Row(
        Modifier.fillMaxWidth().height(48.dp).clip(RoundedCornerShape(16.dp)).background(Color.White)
            .border(1.5.dp, Line, RoundedCornerShape(16.dp)).padding(horizontal = 5.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        RoundIcon(Icons.Filled.Remove, minusLabel, onMinus, bg = Mist, size = 38.dp, shadow = false)
        Text(value, style = MaterialTheme.typography.titleSmall)
        RoundIcon(Icons.Filled.Add, plusLabel, onPlus, bg = Sun, size = 38.dp, shadow = false)
    }
}

/** "USD" button that opens the currency list, like the prototype's converter. */
@Composable
fun CurrencyButton(state: CurrencyState, onSelect: (String) -> Unit, onRefresh: () -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        Row(
            Modifier.height(40.dp).shadow(4.dp, CircleShape).clip(CircleShape).background(Color.White)
                .clickable(onClickLabel = "Change currency") { open = true }.padding(horizontal = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Filled.CurrencyExchange, null, Modifier.size(16.dp), tint = Navy)
            Spacer(Modifier.width(6.dp))
            Text(state.code, style = MaterialTheme.typography.labelMedium)
            Spacer(Modifier.width(6.dp))
            Box(Modifier.size(7.dp).clip(CircleShape).background(if (state.live) Color(0xFF2BB673) else Line))
        }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            Text(
                if (state.live) "Live exchange rates" else "Offline estimate rates",
                style = MaterialTheme.typography.labelSmall, color = Muted, modifier = Modifier.padding(horizontal = 16.dp, vertical = 6.dp),
            )
            CURRENCIES.forEach { c ->
                DropdownMenuItem(
                    text = {
                        Row(Modifier.width(220.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text("${c.code}  ${c.name}", fontWeight = if (c.code == state.code) FontWeight.ExtraBold else FontWeight.Medium, fontSize = 13.sp)
                            if (c.code != "USD") Text(
                                String.format(Locale.US, "%.2f", state.perUsd[c.code] ?: 0.0),
                                color = Muted, fontSize = 11.sp,
                            )
                        }
                    },
                    onClick = { onSelect(c.code); open = false },
                )
            }
            DropdownMenuItem(
                text = { Text("Refresh live rates", color = MaterialTheme.colorScheme.secondary, fontWeight = FontWeight.Bold) },
                leadingIcon = { Icon(Icons.Filled.Refresh, null, tint = MaterialTheme.colorScheme.secondary) },
                onClick = { onRefresh(); open = false },
            )
        }
    }
}

@Composable
fun ErrorCard(message: String, onRetry: (() -> Unit)? = null) {
    CgCard(color = Color(0xFFFFE9D6)) {
        Text(message, style = MaterialTheme.typography.bodyMedium, color = Color(0xFF8A3D00))
        if (onRetry != null) {
            Spacer(Modifier.height(8.dp))
            Text("Try again", color = Navy, fontWeight = FontWeight.ExtraBold, modifier = Modifier.clickable(onClick = onRetry).padding(vertical = 4.dp))
        }
    }
}

enum class NavTab { Home, Bookings, Profile }

/** Floating bottom bar: [home] (+) [bookings, profile]. */
@Composable
fun FloatingNavBar(current: NavTab, onTab: (NavTab) -> Unit, onPlus: () -> Unit, modifier: Modifier = Modifier) {
    @Composable
    fun Item(tab: NavTab, icon: ImageVector, label: String) {
        val on = tab == current
        Box(
            Modifier.size(44.dp).clip(CircleShape).background(if (on) Color.White else Color.Transparent)
                .clickable(onClickLabel = label) { onTab(tab) },
            contentAlignment = Alignment.Center,
        ) { Icon(icon, label, tint = if (on) Navy else Sky) }
    }
    // Box, not Row: the (+) button stays centred although the two sides differ in width.
    Box(modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
        Row(Modifier.align(Alignment.CenterStart).height(60.dp).clip(CircleShape).background(Navy).padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Item(NavTab.Home, Icons.Filled.Home, "Home")
        }
        Box(
            Modifier.size(64.dp).shadow(10.dp, CircleShape, spotColor = Color(0x59FB8500)).clip(CircleShape).background(Sun)
                .clickable(onClickLabel = "Plan a new trip", onClick = onPlus),
            contentAlignment = Alignment.Center,
        ) { Icon(Icons.Filled.Add, "Plan a new trip", tint = Navy, modifier = Modifier.size(28.dp)) }
        Row(Modifier.align(Alignment.CenterEnd).height(60.dp).clip(CircleShape).background(Navy).padding(horizontal = 10.dp), horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
            Item(NavTab.Bookings, Icons.Filled.Bookmark, "My bookings")
            Item(NavTab.Profile, Icons.Filled.Person, "Profile")
        }
    }
}
