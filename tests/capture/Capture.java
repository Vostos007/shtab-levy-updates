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
            ui.waitForIdle(1000, 10000);
            // The first accessibility connection can precede WebView's child tree.
            long deadline = android.os.SystemClock.uptimeMillis() + 3000;
            AccessibilityNodeInfo root = ui.getRootInActiveWindow();
            while (root != null && pendingWebView(root) && android.os.SystemClock.uptimeMillis() < deadline) {
                android.os.SystemClock.sleep(100);
                ui.clearCache();
                root = ui.getRootInActiveWindow();
            }
            if (root == null) throw new IOException();
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            XmlSerializer xml = Xml.newSerializer();
            xml.setOutput(bytes, "UTF-8");
            xml.startTag(null, "hierarchy");
            xml.attribute(null, "rotation", Integer.toString(getContext().getSystemService(
                    android.hardware.display.DisplayManager.class).getDisplay(0).getRotation()));
            visit(xml, root);
            xml.endTag(null, "hierarchy");
            xml.flush();
            result.putString("tree", Base64.encodeToString(bytes.toByteArray(), Base64.NO_WRAP));
            finish(android.app.Activity.RESULT_OK, result);
        } catch (Exception e) {
            result.putString("failure", e.getClass().getSimpleName());
            finish(android.app.Activity.RESULT_CANCELED, result);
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

    private static void visit(XmlSerializer xml, AccessibilityNodeInfo node) throws IOException {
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
            if (child == null) throw new IOException();
            if (child.isVisibleToUser()) visit(xml, child);
        }
        xml.endTag(null, "node");
    }
}
