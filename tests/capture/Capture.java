package example.capture;

import android.accessibilityservice.AccessibilityServiceInfo;
import android.app.Instrumentation;
import android.app.UiAutomation;
import android.graphics.Rect;
import android.os.Bundle;
import android.util.Base64;
import android.util.Xml;
import android.view.accessibility.AccessibilityNodeInfo;
import org.xmlpull.v1.XmlSerializer;
import java.io.ByteArrayOutputStream;
import java.io.IOException;

/** Read the active window on an isolated Android 15 emulator, without a shell dump process. */
public final class Capture extends Instrumentation {
    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        start();
    }

    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            UiAutomation ui = getUiAutomation();
            AccessibilityServiceInfo info = ui.getServiceInfo();
            info.flags |= AccessibilityServiceInfo.FLAG_INCLUDE_NOT_IMPORTANT_VIEWS;
            ui.setServiceInfo(info);
            // Request virtual children before measuring idle. A cold WebView may
            // only start publishing its accessibility tree on the first query.
            AccessibilityNodeInfo initial = ui.getRootInActiveWindow();
            if (initial != null) requestWebView(initial);
            ui.waitForIdle(1000, 10000);
            // The first accessibility connection can precede WebView's child tree.
            long deadline = android.os.SystemClock.uptimeMillis() + 3000;
            ByteArrayOutputStream bytes;
            while (true) {
                ui.clearCache();
                AccessibilityNodeInfo root = ui.getRootInActiveWindow();
                bytes = root == null ? null : serialize(root);
                if (bytes != null) break;
                if (android.os.SystemClock.uptimeMillis() >= deadline) {
                    result.putString("failure", root == null ? "NoWindow" : "IncompleteTree");
                    finish(android.app.Activity.RESULT_CANCELED, result);
                    return;
                }
                android.os.SystemClock.sleep(100);
            }
            result.putString("tree", Base64.encodeToString(bytes.toByteArray(), Base64.NO_WRAP));
            finish(android.app.Activity.RESULT_OK, result);
        } catch (Exception e) {
            result.putString("failure", e.getClass().getSimpleName());
            finish(android.app.Activity.RESULT_CANCELED, result);
        }
    }

    // A window can change between getChildCount and getChild. Never use partial XML.
    private ByteArrayOutputStream serialize(AccessibilityNodeInfo root) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        XmlSerializer xml = Xml.newSerializer();
        xml.setOutput(bytes, "UTF-8");
        xml.startTag(null, "hierarchy");
        xml.attribute(null, "rotation", Integer.toString(getContext().getSystemService(
                android.hardware.display.DisplayManager.class).getDisplay(0).getRotation()));
        if (!visit(xml, root)) return null;
        xml.endTag(null, "hierarchy");
        xml.flush();
        return bytes;
    }

    private static void requestWebView(AccessibilityNodeInfo node) {
        if ("android.webkit.WebView".equals(node.getClassName())) {
            node.refresh();
            return;
        }
        for (int i = 0; i < node.getChildCount(); i++) {
            AccessibilityNodeInfo child = node.getChild(i);
            if (child != null) requestWebView(child);
        }
    }

    private static boolean pendingWebView(AccessibilityNodeInfo node) {
        if ("android.webkit.WebView".equals(node.getClassName())) return node.getChildCount() == 0;
        for (int i = 0; i < node.getChildCount(); i++) {
            AccessibilityNodeInfo child = node.getChild(i);
            if (child != null && pendingWebView(child)) return true;
        }
        return false;
    }

    private static boolean visit(XmlSerializer xml, AccessibilityNodeInfo node) throws IOException {
        if ("android.webkit.WebView".equals(node.getClassName()) && node.getChildCount() == 0) return false;
        Rect bounds = new Rect();
        node.getBoundsInScreen(bounds);
        xml.startTag(null, "node");
        xml.attribute(null, "package", String.valueOf(node.getPackageName()));
        xml.attribute(null, "class", String.valueOf(node.getClassName()));
        xml.attribute(null, "text", node.getText() == null ? "" : node.getText().toString());
        xml.attribute(null, "enabled", Boolean.toString(node.isEnabled()));
        xml.attribute(null, "clickable", Boolean.toString(node.isClickable()));
        xml.attribute(null, "bounds", bounds.toShortString());
        for (int i = 0; i < node.getChildCount(); i++) {
            AccessibilityNodeInfo child = node.getChild(i);
            if (child == null) return false;
            if (child.isVisibleToUser()) {
                if (!visit(xml, child)) return false;
            } else if (pendingWebView(child)) return false;
        }
        xml.endTag(null, "node");
        return true;
    }
}
