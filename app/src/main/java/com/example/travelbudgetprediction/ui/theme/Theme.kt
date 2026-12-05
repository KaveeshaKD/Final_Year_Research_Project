package com.example.travelbudgetprediction.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val CeylonGoColors = lightColorScheme(
    primary = Navy,
    onPrimary = Color.White,
    secondary = Teal,
    onSecondary = Color.White,
    tertiary = Sun,
    onTertiary = Navy,
    background = Mist,
    onBackground = Navy,
    surface = Color.White,
    onSurface = Navy,
    surfaceVariant = Mist,
    onSurfaceVariant = Muted,
    outline = Line,
    outlineVariant = Divider,
    error = Danger,
)

/** The app always uses the light CeylonGo look from the prototype. */
@Composable
fun TravelBudgetPredictionTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = CeylonGoColors, typography = Typography, content = content)
}
