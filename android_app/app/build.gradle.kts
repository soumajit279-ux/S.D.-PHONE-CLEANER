plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "com.sd.phonecleaner"
    compileSdk = 35

    signingConfigs {
        create("sdshared") {
            storeFile = file("sd_release.p12")
            storePassword = System.getenv("SD_STORE_PW") ?: "sdcleaner123"
            keyAlias = "sdcleaner"
            keyPassword = System.getenv("SD_KEY_PW") ?: "sdcleaner123"
            storeType = "PKCS12"
            enableV1Signing = true
            enableV2Signing = true
        }
    }

    defaultConfig {
        applicationId = "com.sd.phonecleaner"
        minSdk = 24
        targetSdk = 35
        versionCode = 27
        versionName = "4.3.18"
        val ciBuild = (project.findProperty("ciBuildNumber") as String?)?.toIntOrNull() ?: 1
        buildConfigField("int", "CI_BUILD_NUMBER", "$ciBuild")
    }

    buildTypes {
        debug {
            signingConfig = signingConfigs.getByName("sdshared")
        }
        release {
            signingConfig = signingConfigs.getByName("sdshared")
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2024.10.01"))
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.documentfile:documentfile:1.0.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
}
