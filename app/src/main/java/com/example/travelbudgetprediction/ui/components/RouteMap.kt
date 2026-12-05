package com.example.travelbudgetprediction.ui.components

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.DashPathEffect
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.drawable.BitmapDrawable
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.material3.Text
import androidx.compose.material3.MaterialTheme
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import com.example.travelbudgetprediction.data.Place
import com.example.travelbudgetprediction.data.RouteResult
import com.example.travelbudgetprediction.ui.theme.Navy
import com.example.travelbudgetprediction.ui.theme.Orange
import com.example.travelbudgetprediction.ui.theme.Sky
import com.example.travelbudgetprediction.ui.theme.Sun
import com.example.travelbudgetprediction.ui.theme.Teal
import org.osmdroid.tileprovider.MapTileProviderBasic
import org.osmdroid.tileprovider.tilesource.OnlineTileSourceBase
import org.osmdroid.util.MapTileIndex
import org.osmdroid.util.BoundingBox
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.CustomZoomButtonsController
import org.osmdroid.views.MapView
import org.osmdroid.views.overlay.CopyrightOverlay
import org.osmdroid.views.overlay.Marker
import org.osmdroid.views.overlay.Polyline
import org.osmdroid.views.overlay.TilesOverlay

data class MapStop(val name: String, val lat: Double, val lng: Double)

/** Stops and the road lines between them, ready for [RouteMap]. */
data class MapRoute(val stops: List<MapStop> = emptyList(), val roads: List<List<GeoPoint>> = emptyList())

/**
 * Builds the map for a list of stop names. Uses the road route when it belongs to these
 * stops (its legs carry the real road shape); otherwise straight lines between known places.
 */
fun mapRoute(names: List<String>, route: RouteResult?, lookup: (String) -> Place?): MapRoute {
    val legs = route?.legs.orEmpty()
    val matches = names.size >= 2 && legs.size == names.size - 1 &&
        legs.indices.all { legs[it].start == names[it] && legs[it].end == names[it + 1] } &&
        legs.all { it.path.isNotEmpty() }
    if (matches) {
        val stops = names.mapIndexed { i, n ->
            val pt = if (i < legs.size) legs[i].path.first() else legs.last().path.last()
            MapStop(n, pt[0], pt[1])
        }
        val roads = if (route!!.onRoads) legs.map { l -> l.path.map { GeoPoint(it[0], it[1]) } } else emptyList()
        return MapRoute(stops, roads)
    }
    return MapRoute(names.mapNotNull { n -> lookup(n)?.let { MapStop(it.name, it.lat, it.lng) } })
}

/**
 * Esri World Imagery (satellite, like the prototype) with Esri place labels on top.
 * No API key is needed for development use. openstreetmap.org and CARTO tiles refuse
 * requests from apps without a key. For production, use an ArcGIS key or Google Maps.
 */
private class EsriTiles(name: String, service: String, ext: String) : OnlineTileSourceBase(
    name, 0, 19, 256, ext,
    arrayOf("https://server.arcgisonline.com/ArcGIS/rest/services/$service/MapServer/tile/"),
    "Imagery © Esri, Maxar, Earthstar Geographics",
) {
    // Esri orders tiles as zoom/row/column, i.e. z/y/x.
    override fun getTileURLString(index: Long): String =
        "$baseUrl${MapTileIndex.getZoom(index)}/${MapTileIndex.getY(index)}/${MapTileIndex.getX(index)}"
}

private val SATELLITE = EsriTiles("EsriWorldImagery", "World_Imagery", ".jpg")
private val LABELS = EsriTiles("EsriPlaces", "Reference/World_Boundaries_and_Places", ".png")

/**
 * Trip map: numbered stops (pickup blue, drop-off orange, others yellow) joined by the
 * real road route, or by dashed straight lines while the road route is not known. [interactive] = false makes it a static preview inside scrolling screens.
 */
@SuppressLint("ClickableViewAccessibility")
@Composable
fun RouteMap(route: MapRoute, modifier: Modifier = Modifier, interactive: Boolean = true) {
    val stops = route.stops
    val context = LocalContext.current
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    val labels = remember {
        TilesOverlay(MapTileProviderBasic(context, LABELS), context).apply {
            loadingBackgroundColor = android.graphics.Color.TRANSPARENT
            loadingLineColor = android.graphics.Color.TRANSPARENT
        }
    }
    val map = remember {
        MapView(context).apply {
            setTileSource(SATELLITE)
            overlayManager.tilesOverlay.loadingBackgroundColor = Navy.toArgb()
            overlayManager.tilesOverlay.loadingLineColor = Navy.toArgb()
            setMultiTouchControls(interactive)
            zoomController.setVisibility(CustomZoomButtonsController.Visibility.NEVER)
            minZoomLevel = 6.0
            maxZoomLevel = 18.0
            isTilesScaledToDpi = true
            if (!interactive) setOnTouchListener { _, _ -> true }
            controller.setZoom(7.2)
            controller.setCenter(GeoPoint(7.75, 80.75)) // Sri Lanka
        }
    }
    DisposableEffect(lifecycle) {
        val obs = LifecycleEventObserver { _, e ->
            when (e) {
                Lifecycle.Event.ON_RESUME -> map.onResume()
                Lifecycle.Event.ON_PAUSE -> map.onPause()
                else -> Unit
            }
        }
        lifecycle.addObserver(obs)
        map.onResume()
        onDispose { lifecycle.removeObserver(obs); map.onPause(); map.onDetach() }
    }

    Box(modifier.background(Navy)) {
        AndroidView(factory = { map }, update = { m -> drawRoute(m, route, labels) })
        if (stops.size < 2) {
            Text(
                "Add a pickup and a drop-off to see the route",
                color = Sky, style = MaterialTheme.typography.bodySmall,
                modifier = Modifier.align(Alignment.Center),
            )
        }
    }
}

private fun drawRoute(map: MapView, route: MapRoute, labels: TilesOverlay) {
    val stops = route.stops
    map.overlays.clear()
    map.overlays += labels
    map.overlays += CopyrightOverlay(map.context).apply { setTextSize(9); setTextColor(android.graphics.Color.WHITE) }
    if (stops.isEmpty()) { map.invalidate(); return }
    val pts = stops.map { GeoPoint(it.lat, it.lng) }
    if (route.roads.isNotEmpty()) {
        // Real roads: a dark casing under a bright line, like a navigation app.
        for ((width, color) in listOf(13f to Navy.toArgb(), 7f to Sun.toArgb())) {
            route.roads.forEach { road ->
                map.overlays += Polyline(map).apply {
                    setPoints(road)
                    outlinePaint.apply {
                        this.color = color; strokeWidth = width; isAntiAlias = true
                        strokeCap = Paint.Cap.ROUND; strokeJoin = Paint.Join.ROUND
                    }
                    infoWindow = null
                }
            }
        }
    } else if (pts.size > 1) {
        // No road shape yet (or offline): dashed straight lines.
        map.overlays += Polyline(map).apply {
            setPoints(pts)
            outlinePaint.apply {
                color = Sun.toArgb(); strokeWidth = 9f; isAntiAlias = true
                strokeCap = Paint.Cap.ROUND
                pathEffect = DashPathEffect(floatArrayOf(28f, 18f), 0f)
            }
            infoWindow = null
        }
    }
    // A round trip ends where it starts: draw that place once, as the pickup.
    stops.forEachIndexed { i, s ->
        val last = i == stops.lastIndex
        if (last && i > 0 && s.lat == stops[0].lat && s.lng == stops[0].lng) return@forEachIndexed
        val color = when { i == 0 -> Teal; last -> Orange; else -> Sun }
        map.overlays += Marker(map).apply {
            position = pts[i]
            title = s.name
            icon = numberIcon(map.context, i + 1, color.toArgb())
            setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_CENTER)
        }
    }
    val fit = {
        if (pts.distinct().size == 1) { // one place (e.g. a round trip with no stops yet)
            map.controller.setZoom(11.0); map.controller.setCenter(pts[0])
        } else {
            val box = BoundingBox.fromGeoPointsSafe(pts + route.roads.flatten())
            map.zoomToBoundingBox(box.increaseByScale(1.5f), false, 48)
        }
    }
    if (map.width > 0 && map.height > 0) fit() else map.addOnFirstLayoutListener { _, _, _, _, _ -> fit() }
    map.invalidate()
}

private fun numberIcon(ctx: Context, n: Int, color: Int): BitmapDrawable {
    val d = ctx.resources.displayMetrics.density
    val size = (30 * d).toInt()
    val bmp = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
    val c = Canvas(bmp)
    val p = Paint(Paint.ANTI_ALIAS_FLAG)
    p.color = android.graphics.Color.WHITE
    c.drawCircle(size / 2f, size / 2f, size / 2f, p)
    p.color = color
    c.drawCircle(size / 2f, size / 2f, size / 2f - 3 * d, p)
    p.color = Navy.toArgb()
    p.textSize = 13 * d
    p.typeface = Typeface.DEFAULT_BOLD
    p.textAlign = Paint.Align.CENTER
    c.drawText(n.toString(), size / 2f, size / 2f - (p.descent() + p.ascent()) / 2, p)
    return BitmapDrawable(ctx.resources, bmp)
}
