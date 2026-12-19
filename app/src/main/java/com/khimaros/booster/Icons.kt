package com.khimaros.booster

import android.content.Context
import android.content.pm.PackageManager
import android.graphics.drawable.Drawable
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.util.LruCache
import java.util.concurrent.Executors

private const val MAX_CACHED = 512
private const val WORKERS = 2
private const val TAG = "booster"

// resolves icons off the main thread: user override, then the global pack's match, then the app's own icon.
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

    fun shutdown() = executor.shutdown()

    // parses the active pack's appfilter in parallel with app discovery during cold start
    fun warmUp(pkg: String) {
        if (!executor.isShutdown) executor.execute { pack(pkg)?.mapping }
    }

    @Synchronized
    fun forgetPack(pkg: String) {
        packs.remove(pkg)
        cache.evictAll()
    }

    private fun global(): IconPack? = globalPack?.let(::pack)

    fun base(app: AppInfo): Drawable =
        global()?.matchDrawable(app.key)
            ?: app.info?.getIcon(density)
            ?: shortcutIcon(ctx, app.shortcut!!, density)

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
        val key = "$globalPack|$cacheKey"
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
