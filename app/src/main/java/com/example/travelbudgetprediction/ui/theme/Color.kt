package com.example.travelbudgetprediction.ui.theme

import androidx.compose.ui.graphics.Color

// CeylonGo prototype palette
val Navy = Color(0xFF023047)
val Teal = Color(0xFF219EBC)
val Sky = Color(0xFF8ECAE6)
val Sun = Color(0xFFFFB703)
val Orange = Color(0xFFFB8500)
val Mist = Color(0xFFF3F7F9)        // screen background
val Muted = Color(0xFF4A6575)       // secondary text
val Line = Color(0xFFDCE8EE)        // borders
val Divider = Color(0xFFEDF2F5)
val IceBlue = Color(0xFFE3F3FA)
val DeepTeal = Color(0xFF0E5A70)
val Cream = Color(0xFFFFF1CC)
val Brown = Color(0xFF5A4300)
val Danger = Color(0xFFB85000)

fun seasonColors(season: String): Pair<Color, Color> = when (season) {
    "Peak" -> Navy to Color.White
    "Shoulder" -> Sun to Navy
    else -> Sky to Navy // Off-peak
}
