package com.khimaros.booster

import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.content.res.Resources
import android.graphics.BlendMode
import android.graphics.BlendModeColorFilter
import android.graphics.drawable.AdaptiveIconDrawable
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.Drawable
import android.graphics.drawable.DrawableWrapper
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.util.LruCache
import java.util.concurrent.Executors

private const val MAX_CACHED = 512
private const val WORKERS = 2
private const val TAG = "booster"

// keeps an SRC_IN monochrome tint intact across ConstantState.newDrawable() cache hits
@SuppressLint("NewApi")
private class TintedDrawable(drawable: Drawable, private val color: Int) : DrawableWrapper(drawable) {
    init {
        colorFilter = BlendModeColorFilter(color, BlendMode.SRC_IN)
    }

    override fun getConstantState(): ConstantState? =
        drawable?.constantState?.let { State(it, color) }

    private class State(private val wrapped: ConstantState, private val color: Int) : ConstantState() {
        override fun newDrawable(): Drawable = TintedDrawable(wrapped.newDrawable().mutate(), color)
        override fun newDrawable(res: Resources?): Drawable = TintedDrawable(wrapped.newDrawable(res).mutate(), color)
        override fun newDrawable(res: Resources?, theme: Resources.Theme?): Drawable =
            TintedDrawable(wrapped.newDrawable(res, theme).mutate(), color)
        override fun getChangingConfigurations(): Int = wrapped.changingConfigurations
    }
}

// tints an android 13+ adaptive icon's monochrome layer into the active pack's palette
private fun themedMonochrome(raw: Drawable, theme: PackTheme): Drawable? {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return null
    val adaptive = raw as? AdaptiveIconDrawable ?: return null
    val mono = adaptive.monochrome ?: return null
    val copy = mono.constantState?.newDrawable()?.mutate() ?: mono.mutate()
    return AdaptiveIconDrawable(ColorDrawable(theme.background), TintedDrawable(copy, theme.foreground))
}

// resolves icons off the main thread: user override, then the global pack's match,
// then a themed android 13+ monochrome layer when the pack is uniform, then the app's own icon.
class Icons(private val ctx: Context) {
    private val cache = LruCache<String, Drawable.ConstantState>(MAX_CACHED)
    private val packs = HashMap<String, IconPack?>()
    private val executor = Executors.newFixedThreadPool(WORKERS)
    private val main = Handler(Looper.getMainLooper())
    private val density = ctx.resources.displayMetrics.densityDpi

    @Volatile
    var globalPack: String? = null
        set(value) {
            if (field != value) cache.evictAll()
            field = value
        }

    @Volatile
    var installed: List<String> = emptyList()

    @Synchronized
    fun pack(pkg: String): IconPack? = packs.getOrPut(pkg) {
        try {
            IconPack(ctx, pkg)
        } catch (e: PackageManager.NameNotFoundException) {
            Log.w(TAG, "icon pack $pkg is gone", e)
            null
        }
    }

    fun invalidate() = cache.evictAll()

    // clears cached drawables and pack themes after a dark/light uiMode switch
    @Synchronized
    fun onConfigChanged() {
        packs.values.forEach { it?.invalidateTheme(ctx) }
        cache.evictAll()
    }

    fun shutdown() = executor.shutdown()

    // parses the active pack's appfilter and samples its palette in parallel with app discovery during cold start
    fun warmUp(pkg: String) {
        if (!executor.isShutdown) {
            executor.execute {
                pack(pkg)?.let {
                    it.mapping
                    it.theme
                }
            }
        }
    }

    @Synchronized
    fun forgetPack(pkg: String) {
        packs.remove(pkg)
        cache.evictAll()
    }

    private fun global(): IconPack? = globalPack?.let(::pack)

    private fun nightMode() = ctx.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK

    fun base(app: AppInfo): Drawable {
        val pack = global()
        pack?.matchDrawable(app.key)?.let { return it }
        val raw = app.info?.getIcon(density) ?: shortcutIcon(ctx, app.shortcut!!, density)
        return pack?.theme?.let { themedMonochrome(raw, it) } ?: raw
    }

    // a chosen icon outlives its pack, so changing or losing a pack keeps the choice. the name is tried in the
    // selected pack, the pack it came from and any other installed one, then against the apps themselves.
    fun ref(ref: IconRef, apps: Map<String, AppInfo>): Drawable? {
        if (ref.pack == null) return apps[ref.name]?.let(::base)
        val order = (listOfNotNull(globalPack, ref.pack) + installed).distinct().filter { it in installed }
        return order.firstNotNullOfOrNull { pack(it)?.drawable(ref.name) } ?: matchingApp(apps.values, ref.name)?.let(::base)
    }

    fun app(app: AppInfo, override: IconRef?, apps: Map<String, AppInfo>): Drawable =
        override?.let { ref(it, apps) } ?: base(app)

    fun folder(icon: IconRef?, apps: Map<String, AppInfo>): Drawable = icon?.let { ref(it, apps) } ?: folderDefault()

    fun folderDefault(): Drawable = global()?.folder() ?: ctx.getDrawable(R.drawable.ic_folder)!!

    // the cache key must identify everything the resolver depends on
    fun load(cacheKey: String, resolve: () -> Drawable?, deliver: (Drawable?) -> Unit) {
        val key = "$globalPack|${nightMode()}|$cacheKey"
        cache.get(key)?.let {
            deliver(it.newDrawable())
            return
        }
        if (executor.isShutdown) return
        executor.execute {
            val drawable = try {
                resolve()
            } catch (e: Exception) {
                Log.w(TAG, "icon $cacheKey failed", e)
                null
            }
            val state = drawable?.constantState
            if (state != null) cache.put(key, state)
            main.post { deliver(state?.newDrawable() ?: drawable) }
        }
    }
}
