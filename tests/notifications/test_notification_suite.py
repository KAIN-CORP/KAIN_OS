"""
test_notification_suite.py — KAIN_OS Notification & Focus Parity Test Suite
Tests NotificationManager, DND modes, Focus profiles, and QuickReply.
"""

import sys
import unittest
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from services.notifications.kain_notification_manager import (
    NotificationManager, Notification, NotificationAction, Priority, Channel
)
from services.notifications.kain_dnd_engine import (
    DoNotDisturbEngine, DndMode, FocusProfile, FocusProfileConfig, AppException
)


class TestNotificationManager(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.nm = NotificationManager(evidence_dir=self.tmp_dir)

    def test_post_and_get_notification(self):
        n = Notification(
            app_id="messages",
            title="Alice",
            body="Hey, where are you?",
            priority=Priority.HIGH,
            channel=Channel.MESSAGES,
        )
        nid = self.nm.post(n)
        fetched = self.nm.get(nid)
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.title, "Alice")
        self.assertEqual(fetched.body, "Hey, where are you?")

    def test_cancel_notification(self):
        n = Notification(app_id="mail", title="Work Mail", body="Meeting at 2pm")
        nid = self.nm.post(n)
        self.assertTrue(self.nm.cancel(nid))
        self.assertIsNone(self.nm.get(nid))

    def test_actions_and_channels(self):
        act = NotificationAction(name="reply", label="Quick Reply")
        n = Notification(
            app_id="chat",
            title="Group",
            body="New update",
            actions=[act],
            channel=Channel.MESSAGES
        )
        nid = self.nm.post(n)
        fetched = self.nm.get(nid)
        self.assertEqual(len(fetched.actions), 1)
        self.assertEqual(fetched.actions[0].name, "reply")


class TestDoNotDisturbEngine(unittest.TestCase):
    def setUp(self):
        self.dnd = DoNotDisturbEngine()

    def test_dnd_off(self):
        self.dnd.set_mode(DndMode.OFF)
        n = Notification(app_id="game", title="Level Up", body="You won!", priority=Priority.NORMAL)
        self.assertTrue(self.dnd.is_notification_allowed(n))

    def test_dnd_total_silence(self):
        self.dnd.set_mode(DndMode.TOTAL_SILENCE)
        normal_n = Notification(app_id="news", title="Breaking", body="News update", priority=Priority.NORMAL)
        self.assertFalse(self.dnd.is_notification_allowed(normal_n))

        # Critical priority bypasses even DND
        crit_n = Notification(app_id="emergency", title="Warning", body="Severe alert", priority=Priority.CRITICAL)
        self.assertTrue(self.dnd.is_notification_allowed(crit_n))

    def test_focus_profile_work(self):
        self.dnd.activate_focus("WORK")
        work_n = Notification(app_id="slack", title="Team", body="Standup now", priority=Priority.NORMAL)
        self.assertTrue(self.dnd.is_notification_allowed(work_n))

        game_n = Notification(app_id="game", title="Daily Bonus", body="Collect coins", priority=Priority.NORMAL)
        self.assertFalse(self.dnd.is_notification_allowed(game_n))

    def test_focus_profile_sleep(self):
        self.dnd.activate_focus("SLEEP")
        msg_n = Notification(app_id="messages", title="Friend", body="Late ping", priority=Priority.NORMAL)
        self.assertFalse(self.dnd.is_notification_allowed(msg_n))


if __name__ == "__main__":
    unittest.main()
