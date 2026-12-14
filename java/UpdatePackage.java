package fr.vostos.shtablevy;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.os.Build;

import java.io.File;
import java.io.IOException;
import java.util.Arrays;
import java.util.HashSet;

final class UpdatePackage {
    static File cached(Context context) {
        return new File(context.getCacheDir(), "journal-update.apk");
    }

    @SuppressWarnings("deprecation")
    private static Signature[] signers(PackageInfo info) {
        if (Build.VERSION.SDK_INT >= 28) {
            return info.signingInfo == null ? null : info.signingInfo.getApkContentsSigners();
        }
        return info.signatures;
    }

    @SuppressWarnings("deprecation")
    private static long code(PackageInfo info) {
        return Build.VERSION.SDK_INT >= 28 ? info.getLongVersionCode() : info.versionCode;
    }

    @SuppressWarnings("deprecation")
    static PackageInfo verify(Context context, File apk) throws IOException, PackageManager.NameNotFoundException {
        PackageManager manager = context.getPackageManager();
        int flags = Build.VERSION.SDK_INT >= 28 ? PackageManager.GET_SIGNING_CERTIFICATES : PackageManager.GET_SIGNATURES;
        PackageInfo installed = manager.getPackageInfo(context.getPackageName(), flags);
        PackageInfo update = manager.getPackageArchiveInfo(apk.getAbsolutePath(), flags);
        if (update == null || !installed.packageName.equals(update.packageName) || code(update) <= code(installed)) {
            throw new IOException("Файл не является новой версией приложения.");
        }
        Signature[] expected = signers(installed);
        Signature[] actual = signers(update);
        if (actual == null || expected == null || expected.length == 0 ||
                !new HashSet<>(Arrays.asList(expected)).equals(new HashSet<>(Arrays.asList(actual)))) {
            throw new IOException("Подпись обновления не совпадает с подписью приложения.");
        }
        return update;
    }

    private UpdatePackage() {}
}
