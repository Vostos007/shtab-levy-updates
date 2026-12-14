package example.localdates;

import android.app.Activity;
import android.os.Bundle;
import android.webkit.WebView;

public final class Demo extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        WebView view = new WebView(this);
        view.getSettings().setJavaScriptEnabled(true);
        view.getSettings().setAllowFileAccess(false);
        view.getSettings().setBlockNetworkLoads(true);
        view.loadUrl("file:///android_asset/index.html");
        setContentView(view);
    }
}
