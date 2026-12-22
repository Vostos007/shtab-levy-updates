"""Model slow Android startup without starting an emulator."""
import unittest
from unittest.mock import patch

import release

HOME = "example.launcher"
APP = release.PACKAGE


def windows(owner, activity=None):
    return (f"mCurrentFocus=Window{{1 u0 {owner}/.Main}}\n"
            f"mFocusedApp=ActivityRecord{{1 u0 {activity or owner}/.Main}}")


class FocusTest(unittest.TestCase):
    def test_setup_transition_and_lost_focus_reset_readiness(self):
        frames = iter(["mCurrentFocus=null", windows("com.google.android.googlesdksetup"),
                       windows(HOME, APP), windows(HOME), windows("overlay"),
                       windows(HOME), windows(HOME)])

        def read(*args):
            if args[0] == "settings":
                return "1"
            if args[0] == "cmd":
                return HOME + "/.Launcher"
            self.assertEqual(args, ("dumpsys", "window"))
            return next(frames)

        with patch.object(release, "shell", read), patch("time.sleep"):
            self.assertEqual(release.wait_for_home(), HOME)
            self.assertIsNone(next(frames, None))

    def test_launch_requires_consecutive_focus(self):
        with patch.object(release, "shell", side_effect=[
                windows(APP), windows(HOME), windows(APP), windows(APP)]) as read, patch("time.sleep"):
            release.wait_for_focus(HOME)
            self.assertEqual(read.call_count, 4)

    def test_blocker_fails_without_exposing_window_title(self):
        with patch.object(release, "shell", return_value=windows("private-title")) as read, \
                patch("time.monotonic", side_effect=[0, 0, 19, 20]), patch("time.sleep"):
            with self.assertRaises(SystemExit) as failure:
                release.wait_for_focus(HOME)
            self.assertIn("'other': 2", str(failure.exception))
            self.assertNotIn("private-title", str(failure.exception))
            self.assertTrue(all(c.args == ("dumpsys", "window") for c in read.call_args_list))

    def test_unsuccessful_capture_cannot_supply_a_tree(self):
        for result in ("INSTRUMENTATION_CODE: -1",
                       "INSTRUMENTATION_RESULT: tree=PHgvPg==\nINSTRUMENTATION_CODE: 0"):
            with patch.object(release, "android_15", return_value=True), \
                    patch.object(release, "shell", return_value=result) as read:
                with self.assertRaisesRegex(SystemExit, "UI capture failed"):
                    release.snapshot()
                read.assert_called_once()

    def test_error_dialog_never_counts_as_the_app(self):
        with patch.object(release, "shell", return_value=windows("Application Error: " + APP)):
            with self.assertRaisesRegex(SystemExit, "system error"):
                release.wait_for_focus(HOME)


if __name__ == "__main__":
    unittest.main()
