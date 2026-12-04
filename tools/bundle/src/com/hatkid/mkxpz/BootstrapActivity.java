package com.hatkid.mkxpz;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.widget.TextView;

import com.hatkid.mkxpz.fs.ZipUtil;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;

/**
 * Desktop entry of the all-in-one APK (tools/bundle_apk.py adds it).
 *
 * The game ships inside the APK as assets/game.zip: one top-level folder, the
 * same zip the small APK asks the user to extract by hand.  The first start
 * unpacks it into the app's private storage, files/games/GAME_DIR, which
 * needs no storage permission at all; every start then hands that folder to
 * MainActivity through its "mkxpz.game_path" extra.
 *
 * An empty stamp folder next to the game, named after the zip's fingerprint
 * (assets/game.version), tells a complete unpack from an interrupted one: no
 * stamp for the current fingerprint means unpack again, over whatever is
 * there.  The saves live in the game folder and are not in the zip, so
 * unpacking again leaves them alone.
 *
 * Unpacking reuses the runtime's own ZipUtil.extract (zip-slip protection
 * included), the code path behind the launcher's "import ZIP".  Without a
 * bundled game this activity just starts MainActivity the plain way.
 */
public class BootstrapActivity extends Activity
{
    private static final String TAG = "mkxp-z[Bootstrap]";

    private static final String ZIP_ASSET = "game.zip";
    private static final String VERSION_ASSET = "game.version";
    private static final String GAME_DIR = "BLACK SOULS";
    private static final String STAMP_PREFIX = GAME_DIR + ".installed.";
    private static final String GAME_TITLE = "BLACK SOULS";
    private static final String GAME_ID = "black-souls";

    // Extras of com.hatkid.mkxpz.MainActivity (EXTRA_GAME_PATH / _TITLE / _ID)
    private static final String EXTRA_GAME_PATH = "mkxpz.game_path";
    private static final String EXTRA_GAME_TITLE = "mkxpz.game_title";
    private static final String EXTRA_GAME_ID = "mkxpz.game_id";

    private TextView mStatus;

    @Override
    protected void onCreate(Bundle savedInstanceState)
    {
        super.onCreate(savedInstanceState);

        String version = assetText(VERSION_ASSET);
        if (version == null) {
            startGame(null); // nothing bundled: the runtime's default folder
            return;
        }
        File games = AppPaths.games(this);
        File dir = new File(games, GAME_DIR);
        if (new File(games, STAMP_PREFIX + version).isDirectory() && new File(dir, "Game.ini").isFile()) {
            startGame(dir);
            return;
        }
        showStatus("首次启动：正在准备释放游戏文件，请稍候…");
        new Thread(new Unpack(games, dir, version)).start();
    }

    /** Text of a small bundled asset, or null when the APK does not have it. */
    private String assetText(String name)
    {
        try (InputStream in = getAssets().open(name)) {
            ByteArrayOutputStream buf = new ByteArrayOutputStream();
            byte[] b = new byte[512];
            int n;
            while ((n = in.read(b)) > 0)
                buf.write(b, 0, n);
            return buf.toString("UTF-8").trim();
        } catch (IOException e) {
            return null;
        }
    }

    private void showStatus(String text)
    {
        if (mStatus == null) {
            mStatus = new TextView(this);
            mStatus.setBackgroundColor(Color.BLACK);
            mStatus.setTextColor(Color.WHITE);
            mStatus.setGravity(Gravity.CENTER);
            mStatus.setTextSize(20);
            mStatus.setPadding(64, 64, 64, 64);
            setContentView(mStatus);
        }
        mStatus.setText(text);
    }

    private void startGame(File dir)
    {
        Intent i = new Intent();
        i.setClassName(getPackageName(), "com.hatkid.mkxpz.MainActivity");
        if (dir != null) {
            i.putExtra(EXTRA_GAME_PATH, dir.getAbsolutePath());
            i.putExtra(EXTRA_GAME_TITLE, GAME_TITLE);
            i.putExtra(EXTRA_GAME_ID, GAME_ID);
        }
        startActivity(i);
        finish();
    }

    /** Unpacks assets/game.zip into the game folder on a worker thread. */
    private final class Unpack implements Runnable, ZipUtil.InputStreamFactory, ZipUtil.Listener {
        private final File mGames;
        private final File mDir;
        private final File mStamp;
        private int mFiles;
        private long mBytes;

        Unpack(File games, File dir, String version)
        {
            mGames = games;
            mDir = dir;
            mStamp = new File(games, STAMP_PREFIX + version);
        }

        @Override
        public InputStream open() throws IOException
        {
            return getAssets().open(ZIP_ASSET);
        }

        @Override
        public void onEntry(String name, long bytesDone)
        {
            mFiles++;
            mBytes = bytesDone;
            mStatus.post(mRefresh); // the text view belongs to the UI thread
        }

        @Override
        public boolean isCancelled()
        {
            return false;
        }

        @Override
        public void run()
        {
            try {
                dropStaleStamps();
                ZipUtil.extract(this, mDir, this);
                if (!mStamp.mkdirs())
                    throw new IOException("cannot create " + mStamp);
                Log.i(TAG, "game unpacked into " + mDir + ": " + mFiles + " files");
                mStatus.post(new Runnable() {
                    @Override
                    public void run()
                    {
                        startGame(mDir);
                    }
                });
            } catch (final Exception e) {
                Log.e(TAG, "cannot unpack the game", e);
                mStatus.post(new Runnable() {
                    @Override
                    public void run()
                    {
                        showStatus("释放游戏文件失败：\n" + e
                                + "\n\n请确认手机剩余空间不少于 1 GB，然后重新打开本应用。");
                    }
                });
            }
        }

        private final Runnable mRefresh = new Runnable() {
            @Override
            public void run()
            {
                showStatus("首次启动：正在释放游戏文件，请勿关闭\n\n已释放 " + mFiles + " 个文件，"
                        + (mBytes >> 20) + " MB");
            }
        };

        /** Stamps of earlier fingerprints: those unpacks are outdated now. */
        private void dropStaleStamps()
        {
            File[] all = mGames.listFiles();
            if (all == null)
                return;
            for (File f : all) {
                if (f.getName().startsWith(STAMP_PREFIX) && !f.equals(mStamp))
                    f.delete();
            }
        }
    }
}
