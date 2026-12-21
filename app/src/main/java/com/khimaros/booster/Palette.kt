package com.khimaros.booster

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Color
import android.os.Build

// colors for every surface. android 12+ uses the wallpaper derived system palette;
// older versions get the fixed fallback below. the background itself is always black.
// the system color ids are only resolved when `dynamic` is true.
@SuppressLint("InlinedApi")
class Palette(ctx: Context) {
    private val dynamic = Build.VERSION.SDK_INT >= Build.VERSION_CODES.S

    val accent = pick(ctx, android.R.color.system_accent1_200, BRAND_ACCENT)
    val onAccent = pick(ctx, android.R.color.system_accent1_800, BRAND_BG)
    val surface = pick(ctx, android.R.color.system_neutral1_900, BRAND_SURFACE)
    val surfaceHi = pick(ctx, android.R.color.system_neutral1_800, BRAND_BORDER)
    val ring = Color.argb(RING_ALPHA, Color.red(accent), Color.green(accent), Color.blue(accent))
    val fg = BRAND_FG
    val dim = BRAND_DIM
    val field = 0x14ffffff
    val scrim = 0x99000000.toInt()
    val danger = BRAND_DANGER
    val isDynamic get() = dynamic

    private fun pick(ctx: Context, systemColor: Int, fallback: Int) =
        if (dynamic) ctx.getColor(systemColor) else fallback

    companion object {
        private const val RING_ALPHA = 0x33
        private const val BRAND_BG = 0xff09090b.toInt()
        private const val BRAND_SURFACE = 0xff121215.toInt()
        private const val BRAND_BORDER = 0xff232329.toInt()
        private const val BRAND_ACCENT = 0xffececee.toInt()
        private const val BRAND_FG = 0xffececee.toInt()
        private const val BRAND_DIM = 0xff8b8b92.toInt()
        private const val BRAND_DANGER = 0xfff87171.toInt()
    }
}
