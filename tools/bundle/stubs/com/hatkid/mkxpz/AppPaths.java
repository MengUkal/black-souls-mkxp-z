package com.hatkid.mkxpz;

import android.content.Context;

import java.io.File;

/**
 * Compile-time stand-in for the runtime's own class, which is already in
 * classes.dex; only the signature matters here (see tools/bundle_apk.py).
 */
public final class AppPaths
{
    private AppPaths() {}

    public static File games(Context ctx)
    {
        throw new UnsupportedOperationException("stub");
    }
}
