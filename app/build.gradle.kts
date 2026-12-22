import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// a release is signed only when a keystore is provided, as the tag workflow does
val keystore: String? = System.getenv("BOOSTER_KEYSTORE")

android {
    namespace = "com.khimaros.booster"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.khimaros.booster"
        minSdk = 26
        targetSdk = 35
        versionCode = 8000000
        versionName = "0.8.0"
    }

    signingConfigs {
        if (keystore != null) {
            create("release") {
                storeFile = file(keystore)
                storePassword = System.getenv("BOOSTER_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("BOOSTER_KEY_ALIAS")
                keyPassword = System.getenv("BOOSTER_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
            if (keystore != null) signingConfig = signingConfigs.getByName("release")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    lint {
        abortOnError = true
        warningsAsErrors = true
        checkReleaseBuilds = false
        // ascii only: "..." rather than the ellipsis character
        disable += "TypographyEllipsis"
        // target sdk follows the api level the end-to-end emulator runs
        disable += "OldTargetApi"
    }

    dependenciesInfo {
        includeInApk = false
        includeInBundle = false
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}
