package com.example.travelbudgetprediction.ui

import kotlinx.coroutines.flow.MutableStateFlow
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.getValue
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.toRoute
import com.example.travelbudgetprediction.AppContainer
import com.example.travelbudgetprediction.ui.bookings.BookingDetailScreen
import com.example.travelbudgetprediction.ui.bookings.BookingsViewModel
import com.example.travelbudgetprediction.ui.bookings.MyBookingsScreen
import com.example.travelbudgetprediction.ui.components.NavTab
import com.example.travelbudgetprediction.ui.home.HomeScreen
import com.example.travelbudgetprediction.ui.home.HomeViewModel
import com.example.travelbudgetprediction.ui.profile.ProfileScreen
import com.example.travelbudgetprediction.ui.theme.Mist
import com.example.travelbudgetprediction.ui.trip.ConfirmScreen
import com.example.travelbudgetprediction.ui.trip.EstimateScreen
import com.example.travelbudgetprediction.ui.trip.PlanTripScreen
import com.example.travelbudgetprediction.ui.trip.RouteScreen
import com.example.travelbudgetprediction.ui.trip.SuccessScreen
import com.example.travelbudgetprediction.ui.trip.TripViewModel
import kotlinx.serialization.Serializable

@Serializable object HomeRoute
@Serializable object PlanRoute
@Serializable object EstimateRoute
@Serializable object RouteMapRoute
@Serializable object ConfirmRoute
@Serializable object SuccessRoute
@Serializable object BookingsRoute
@Serializable data class BookingRoute(val id: String)
@Serializable object ProfileRoute

@Composable
fun CeylonGoNav(container: AppContainer, openBooking: MutableStateFlow<String?>) {
    val nav = rememberNavController()
    // A tapped notification opens its booking.
    val toOpen by openBooking.collectAsStateWithLifecycle()
    LaunchedEffect(toOpen) {
        toOpen?.let { id ->
            nav.navigate(BookingRoute(id)) { popUpTo(HomeRoute); launchSingleTop = true }
            openBooking.value = null
        }
    }
    // Activity-scoped so the trip carries across Plan -> Estimate -> Route -> Confirm.
    val trip: TripViewModel = viewModel { TripViewModel(container) }
    val bookings: BookingsViewModel = viewModel { BookingsViewModel(container) }
    val home: HomeViewModel = viewModel { HomeViewModel(container) }

    fun tab(t: NavTab) {
        val route: Any = when (t) {
            NavTab.Home -> HomeRoute
            NavTab.Bookings -> BookingsRoute
            NavTab.Profile -> ProfileRoute
        }
        nav.navigate(route) {
            popUpTo(HomeRoute) { saveState = true }
            launchSingleTop = true
            restoreState = true
        }
    }
    fun plan() { trip.startNewTrip(); nav.navigate(PlanRoute) { launchSingleTop = true } }

    Box(Modifier.fillMaxSize().background(Mist)) {
        NavHost(nav, startDestination = HomeRoute) {
            composable<HomeRoute> {
                HomeScreen(home, onPlan = ::plan, onBooking = { nav.navigate(BookingRoute(it)) }, onTab = ::tab)
            }
            composable<PlanRoute> { PlanTripScreen(trip, onBack = nav::popBackStack, onPredict = { nav.navigate(EstimateRoute) }) }
            composable<EstimateRoute> {
                EstimateScreen(trip, onBack = nav::popBackStack, onRoute = { nav.navigate(RouteMapRoute) }, onBook = { nav.navigate(ConfirmRoute) })
            }
            composable<RouteMapRoute> { RouteScreen(trip, onBack = nav::popBackStack, onContinue = { nav.navigate(ConfirmRoute) }) }
            composable<ConfirmRoute> {
                ConfirmScreen(
                    trip, onBack = nav::popBackStack,
                    onEditTrip = { nav.popBackStack(PlanRoute, inclusive = false) },
                    onBooked = { nav.navigate(SuccessRoute) { popUpTo(HomeRoute) } },
                )
            }
            composable<SuccessRoute> {
                SuccessScreen(
                    trip,
                    onView = { id -> nav.navigate(BookingRoute(id)) { popUpTo(HomeRoute) } },
                    onHome = { nav.popBackStack(HomeRoute, inclusive = false); home.refresh() },
                )
            }
            composable<BookingsRoute> {
                MyBookingsScreen(
                    bookings, onOpen = { nav.navigate(BookingRoute(it)) }, onPlan = ::plan,
                    onReopenQuote = { q -> trip.startNewTrip(); trip.load(q); nav.navigate(EstimateRoute) },
                    onProfile = { tab(NavTab.Profile) }, onTab = ::tab,
                )
            }
            composable<BookingRoute> { entry ->
                BookingDetailScreen(bookings, entry.toRoute<BookingRoute>().id, onBack = { backOrHome(nav) })
            }
            composable<ProfileRoute> { ProfileScreen(container, ::plan, ::tab) }
        }
    }
}

private fun backOrHome(nav: NavHostController) {
    if (!nav.popBackStack()) nav.navigate(HomeRoute)
}
