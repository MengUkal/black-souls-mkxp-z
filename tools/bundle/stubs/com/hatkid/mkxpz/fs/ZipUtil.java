package com.hatkid.mkxpz.fs;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;

/**
 * Compile-time stand-in for the runtime's own class, which is already in
 * classes.dex; only the signatures matter here (see tools/bundle_apk.py).
 */
public final class ZipUtil
{
    private ZipUtil() {}

    public interface InputStreamFactory
    {
        InputStream open() throws IOException;
    }

    public interface Listener
    {
        void onEntry(String name, long bytesDone);
        boolean isCancelled();
    }

    public static void extract(InputStreamFactory source, File destDir, Listener l) throws IOException
    {
        throw new UnsupportedOperationException("stub");
    }
}
