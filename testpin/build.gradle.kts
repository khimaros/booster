// an app that requests a pinned shortcut, used as an end-to-end test fixture
plugins {
    id("com.android.application")
}

android {
    namespace = "com.khimaros.booster.testpin"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.khimaros.booster.testpin"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "1"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    dependenciesInfo {
        includeInApk = false
        includeInBundle = false
    }
}
