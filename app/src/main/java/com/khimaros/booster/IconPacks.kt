package com.khimaros.booster

import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Resources
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.drawable.AdaptiveIconDrawable
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.Drawable
import android.os.Build
import android.util.Log
import android.util.Xml
import org.xmlpull.v1.XmlPullParser
import java.util.Calendar
import kotlin.math.abs

// intent actions icon packs (adw, nova, go, and arcticons) register so launchers can find them
private val PACK_ACTIONS = listOf(
    "org.adw.launcher.THEMES",
    "com.novalauncher.THEME",
    "org.adw.ActivityStarter.THEMES",
    "com.gau.go.launcherex.theme",
)
private const val APPFILTER = "appfilter"
private const val DRAWABLE_LIST = "drawable"
private const val FOLDER_DRAWABLE = "folder"
private const val COMPONENT_PREFIX = "ComponentInfo{"
private const val THEME_SAMPLE_COUNT = 4
private const val THEME_SAMPLE_SIZE = 64
private const val THEME_MIN_ALPHA = 64
private const val THEME_COLOR_TOLERANCE = 28
private const val THEME_UNIFORM_RATIO = 0.85f
private const val TAG = "booster"

data class PackInfo(val pkg: String, val label: String)

// inferred background and foreground colors of a uniform themed or monochrome icon pack
data class PackTheme(val background: Int, val foreground: Int)

fun findIconPacks(ctx: Context): List<PackInfo> {
    val pm = ctx.packageManager
    return PACK_ACTIONS.flatMap { action -> pm.queryIntentActivities(Intent(action), 0) }
        .map { it.activityInfo.applicationInfo }
        .distinctBy { it.packageName }
        .map { PackInfo(it.packageName, pm.getApplicationLabel(it).toString()) }
        .sortedBy { it.label.lowercase() }
}

// normalizes "ComponentInfo{pkg/.Cls}" to the "pkg/pkg.Cls" form used for app keys
fun parseComponent(raw: String): String? {
    val inner = raw.removePrefix(COMPONENT_PREFIX).removeSuffix("}")
    val pkg = inner.substringBefore('/', "").ifEmpty { return null }
    val cls = inner.substringAfter('/', "").ifEmpty { return null }
    return "$pkg/${if (cls.startsWith(".")) pkg + cls else cls}"
}

private fun colorClose(px: Int, r0: Int, g0: Int, b0: Int): Boolean =
    maxOf(abs(Color.red(px) - r0), abs(Color.green(px) - g0), abs(Color.blue(px) - b0)) <= THEME_COLOR_TOLERANCE

private fun colorsClose(a: Int, b: Int): Boolean = when {
    a == Color.TRANSPARENT && b == Color.TRANSPARENT -> true
    a == Color.TRANSPARENT || b == Color.TRANSPARENT -> false
    else -> colorClose(a, Color.red(b), Color.green(b), Color.blue(b))
}

private fun themesClose(a: PackTheme, b: PackTheme): Boolean =
    colorsClose(a.background, b.background) && colorsClose(a.foreground, b.foreground)

private fun hasTransparentCorners(pixels: IntArray, size: Int): Boolean {
    val corners = intArrayOf(0, size - 1, (size - 1) * size, size * size - 1)
    return corners.all { Color.alpha(pixels[it]) < THEME_MIN_ALPHA }
}

// returns the single opaque color if the pixels are monochromatic, Color.TRANSPARENT if empty, or null if multicolor
internal fun uniformColor(pixels: IntArray): Int? {
    var maxAlpha = 0
    for (px in pixels) {
        val a = Color.alpha(px)
        if (a > maxAlpha) maxAlpha = a
    }
    if (maxAlpha < THEME_MIN_ALPHA) return Color.TRANSPARENT
    val peakCutoff = maxOf(THEME_MIN_ALPHA, maxAlpha - 8)
    var rSum = 0L
    var gSum = 0L
    var bSum = 0L
    var peakCount = 0
    for (px in pixels) {
        if (Color.alpha(px) >= peakCutoff) {
            rSum += Color.red(px)
            gSum += Color.green(px)
            bSum += Color.blue(px)
            peakCount++
        }
    }
    val r0 = (rSum / peakCount).toInt()
    val g0 = (gSum / peakCount).toInt()
    val b0 = (bSum / peakCount).toInt()
    val alphaCutoff = maxOf(THEME_MIN_ALPHA, maxAlpha / 2)
    var opaque = 0
    var matching = 0
    for (px in pixels) {
        if (Color.alpha(px) >= alphaCutoff) {
            opaque++
            if (colorClose(px, r0, g0, b0)) matching++
        }
    }
    return if (opaque > 0 && matching.toFloat() / opaque >= THEME_UNIFORM_RATIO) Color.rgb(r0, g0, b0) else null
}

// agrees on one palette only when sampled icons share the same colors; colorful packs return null
internal fun resolvePackTheme(samples: List<PackTheme?>): PackTheme? {
    val valid = samples.filterNotNull()
    if (valid.isEmpty()) return null
    val required = if (samples.size <= 2) samples.size else samples.size - 1
    return valid.firstOrNull { candidate -> valid.count { themesClose(it, candidate) } >= required }
}

private fun renderPixels(drawable: Drawable): IntArray {
    val bmp = Bitmap.createBitmap(THEME_SAMPLE_SIZE, THEME_SAMPLE_SIZE, Bitmap.Config.ARGB_8888)
    drawable.setBounds(0, 0, THEME_SAMPLE_SIZE, THEME_SAMPLE_SIZE)
    drawable.draw(Canvas(bmp))
    return IntArray(THEME_SAMPLE_SIZE * THEME_SAMPLE_SIZE).also {
        bmp.getPixels(it, 0, THEME_SAMPLE_SIZE, 0, 0, THEME_SAMPLE_SIZE, THEME_SAMPLE_SIZE)
        bmp.recycle()
    }
}

private fun sampleUniformColor(drawable: Drawable): Int? {
    if (drawable is ColorDrawable) {
        return if (Color.alpha(drawable.color) >= THEME_MIN_ALPHA) drawable.color or (0xFF shl 24) else Color.TRANSPARENT
    }
    return uniformColor(renderPixels(drawable))
}

private fun extractTheme(drawable: Drawable): PackTheme? {
    if (drawable is AdaptiveIconDrawable) {
        val bg = drawable.background?.let { sampleUniformColor(it) ?: return null } ?: Color.TRANSPARENT
        val fg = drawable.foreground?.let(::sampleUniformColor) ?: return null
        return if (fg == Color.TRANSPARENT) null else PackTheme(bg, fg)
    }
    val pixels = renderPixels(drawable)
    if (!hasTransparentCorners(pixels, THEME_SAMPLE_SIZE)) return null
    val fg = uniformColor(pixels) ?: return null
    return if (fg == Color.TRANSPARENT) null else PackTheme(Color.TRANSPARENT, fg)
}

// one installed icon pack. parsing is lazy and must happen off the main thread.
class IconPack(ctx: Context, val pkg: String) {
    @Volatile
    private var res: Resources = ctx.packageManager.getResourcesForApplication(pkg)

    @Volatile
    private var resTheme: Resources.Theme = buildTheme(res)

    @Volatile
    private var themeCached = false

    @Volatile
    private var cachedTheme: PackTheme? = null

    private fun buildTheme(resources: Resources): Resources.Theme = resources.newTheme().apply {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            applyStyle(android.R.style.Theme_DeviceDefault_DayNight, false)
        }
    }

    // app key -> drawable name, from appfilter.xml. calendar entries resolve to today's date.
    val mapping: Map<String, String> by lazy {
        val day = Calendar.getInstance().get(Calendar.DAY_OF_MONTH)
        buildMap {
            parse(APPFILTER) { p ->
                val key = p.getAttributeValue(null, "component")?.let(::parseComponent) ?: return@parse
                when (p.name) {
                    "item" -> p.getAttributeValue(null, "drawable")?.let { put(key, it) }
                    "calendar" -> p.getAttributeValue(null, "prefix")?.let { put(key, "$it$day") }
                }
            }
        }
    }

    // every icon the pack offers for manual picking, from drawable.xml when present
    val names: List<String> by lazy {
        val listed = buildList { parse(DRAWABLE_LIST) { p -> if (p.name == "item") p.getAttributeValue(null, "drawable")?.let(::add) } }
        if (listed.isNotEmpty()) listed.distinct() else mapping.values.distinct().filter { id(it) != 0 }
    }

    val hasFolder by lazy { id(FOLDER_DRAWABLE) != 0 }

    // palette sampled from a few drawables; null for colorful packs so unmatched apps keep their raw icon
    val theme: PackTheme?
        get() {
            if (!themeCached) {
                synchronized(this) {
                    if (!themeCached) {
                        cachedTheme = samplePackTheme()
                        themeCached = true
                    }
                }
            }
            return cachedTheme
        }

    // refreshes the pack's Resources and Theme after a uiMode change without reparsing appfilter.xml
    @Synchronized
    fun invalidateTheme(ctx: Context) {
        try {
            val fresh = ctx.packageManager.getResourcesForApplication(pkg)
            res = fresh
            resTheme = buildTheme(fresh)
        } catch (e: PackageManager.NameNotFoundException) {
            Log.w(TAG, "icon pack $pkg is gone", e)
        }
        themeCached = false
        cachedTheme = null
    }

    private fun samplePackTheme(): PackTheme? {
        val candidates = buildList {
            if (hasFolder) add(FOLDER_DRAWABLE)
            for (name in mapping.values) {
                if (name !in this) add(name)
                if (size >= THEME_SAMPLE_COUNT) break
            }
            if (isEmpty()) {
                for (name in names) {
                    if (name !in this) add(name)
                    if (size >= THEME_SAMPLE_COUNT) break
                }
            }
        }
        val samples = candidates.mapNotNull(::drawable)
        return if (samples.isEmpty()) null else resolvePackTheme(samples.map(::extractTheme))
    }

    fun match(key: String): String? = mapping[key]?.takeIf { id(it) != 0 }

    fun matchDrawable(key: String): Drawable? = mapping[key]?.let(::drawable)

    fun drawable(name: String): Drawable? = id(name).takeIf { it != 0 }?.let {
        try {
            res.getDrawable(it, resTheme)
        } catch (e: Resources.NotFoundException) {
            Log.w(TAG, "missing drawable $name in $pkg", e)
            null
        }
    }

    fun folder(): Drawable? = if (hasFolder) drawable(FOLDER_DRAWABLE) else null

    @Suppress("DiscouragedApi")
    private fun id(name: String) = res.getIdentifier(name, "drawable", pkg)

    // reads res/xml/<name>.xml, falling back to assets/<name>.xml
    @Suppress("DiscouragedApi")
    private fun parse(name: String, onTag: (XmlPullParser) -> Unit) {
        val xmlId = res.getIdentifier(name, "xml", pkg)
        try {
            if (xmlId != 0) {
                res.getXml(xmlId).use { walk(it, onTag) }
            } else {
                res.assets.open("$name.xml").use { stream ->
                    walk(Xml.newPullParser().apply { setInput(stream, null) }, onTag)
                }
            }
        } catch (e: Exception) {
            Log.i(TAG, "no $name in $pkg: ${e.message}")
        }
    }

    private fun walk(p: XmlPullParser, onTag: (XmlPullParser) -> Unit) {
        while (p.next() != XmlPullParser.END_DOCUMENT) {
            if (p.eventType == XmlPullParser.START_TAG) onTag(p)
        }
    }
}
