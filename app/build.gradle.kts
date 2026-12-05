plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

// Instant push notifications (Firebase Cloud Messaging) switch on when the Firebase config file
// app/google-services.json is present (Firebase console > Project settings > Your apps > Android).
// Without it the app still shows notifications by checking the server (see notify/UpdatesWorker.kt).
if (file("google-services.json").exists()) apply(plugin = libs.plugins.google.services.get().pluginId)

// Backend address. The default works with the emulator or a USB phone after running
//     adb reverse tcp:8000 tcp:8000
// which forwards the phone's port 8000 to the laptop running the FastAPI backend.
// Alternatives: http://10.0.2.2:8000/ (emulator only) or http://<laptop-LAN-IP>:8000/ (phone on the same Wi-Fi).
// Set API_BASE_URL in gradle.properties, or change it at run time in the app's Profile screen.
val apiBaseUrl = (project.findProperty("API_BASE_URL") as String?) ?: "http://127.0.0.1:8000/"

android {
    namespace = "com.example.travelbudgetprediction"
    compileSdk {
        version = release(37)
    }

    defaultConfig {
        applicationId = "com.example.travelbudgetprediction"
        minSdk = 26
        targetSdk = 37
        versionCode = 1
        versionName = "1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        buildConfigField("String", "API_BASE_URL", "\"$apiBaseUrl\"")
    }

    buildTypes {
        release {
            optimization {
                enable = true
                packageScope = setOf("androidx.**", "kotlin.**", "kotlinx.**")
            }
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.extended)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization)
    implementation(libs.okhttp)
    implementation(libs.okhttp.logging)
    implementation(libs.osmdroid)
    implementation(libs.androidx.work.runtime.ktx)
    implementation(libs.androidx.lifecycle.process)
    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)
    testImplementation(libs.junit)
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(libs.androidx.junit)
    debugImplementation(libs.androidx.compose.ui.test.manifest)
    debugImplementation(libs.androidx.compose.ui.tooling)
}
