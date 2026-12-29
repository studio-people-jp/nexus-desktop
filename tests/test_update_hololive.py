import unittest
from datetime import datetime, timedelta

from scripts.update_hololive import (
    JST,
    is_expired_unarchived_stream,
    merge_stream_status,
    select_video_urls,
)


class IncrementalRefreshTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 24, 12, 0, tzinfo=JST)
        self.checked_at = "2026-12-24T12:00:00+09:00"

    def stream(self, url, start, *, live=False, availability="upcoming"):
        scheduled = self.now + start
        return {
            "url": f"https://www.youtube.com/watch?v={url}",
            "date": scheduled.date().isoformat(),
            "start": scheduled.strftime("%H:%M"),
            "startsAt": scheduled.isoformat(),
            "title": "Test stream",
            "talent": "Test",
            "live": live,
            "availability": availability,
            "status": availability,
            "checkedAt": "2026-12-24T11:55:00+09:00",
        }

    def test_old_archive_less_stream_expires_after_twelve_hours(self):
        stream = self.stream("LLLLLLLLLLL", timedelta(hours=-13))
        stream["title"] = "アーカイブなし 同時視聴会"
        self.assertTrue(is_expired_unarchived_stream(stream, self.now))

    def test_recent_archive_less_stream_is_not_expired(self):
        stream = self.stream("MMMMMMMMMMM", timedelta(hours=-11))
        stream["title"] = "アーカイブなし 同時視聴会"
        self.assertFalse(is_expired_unarchived_stream(stream, self.now))

    def test_archived_stream_is_not_subject_to_archive_less_expiry(self):
        stream = self.stream("NNNNNNNNNNN", timedelta(days=-2))
        stream["title"] = "通常配信"
        self.assertFalse(is_expired_unarchived_stream(stream, self.now))

    def test_live_and_time_window_streams_are_always_selected(self):
        live = self.stream("AAAAAAAAAAA", timedelta(hours=-2), live=True)
        near = self.stream("BBBBBBBBBBB", timedelta(minutes=45))
        far_a = self.stream("CCCCCCCCCCC", timedelta(hours=2))
        far_b = self.stream("DDDDDDDDDDD", timedelta(hours=3))

        selected = select_video_urls([live, near, far_a, far_b], self.now)

        self.assertIn(live["url"], selected)
        self.assertIn(near["url"], selected)
        self.assertEqual(
            1,
            len(selected - {live["url"], near["url"]}),
            "Only one low-priority stream should be selected per time slot.",
        )

    def test_end_pending_is_priority_even_after_scheduled_time(self):
        pending = self.stream(
            "EEEEEEEEEEE",
            timedelta(hours=-3),
            live=True,
            availability="end_pending",
        )
        selected = select_video_urls([pending], self.now)
        self.assertEqual({pending["url"]}, selected)

    def test_first_none_response_marks_end_pending(self):
        previous = self.stream("FFFFFFFFFFF", timedelta(hours=-1), live=True)
        candidate = dict(previous, _holodule_live=False)
        video = {
            "id": "FFFFFFFFFFF",
            "snippet": {"liveBroadcastContent": "none"},
            "liveStreamingDetails": {"actualStartTime": "2026-12-24T02:00:00Z"},
        }

        result = merge_stream_status(
            candidate, previous, video, self.now, self.checked_at
        )

        self.assertIsNotNone(result)
        self.assertTrue(result["live"])
        self.assertEqual("end_pending", result["availability"])
        self.assertEqual(self.checked_at, result["checkedAt"])

    def test_second_none_response_removes_end_pending_stream(self):
        previous = self.stream(
            "GGGGGGGGGGG",
            timedelta(hours=-1),
            live=True,
            availability="end_pending",
        )
        candidate = dict(previous, _holodule_live=False)
        video = {
            "id": "GGGGGGGGGGG",
            "snippet": {"liveBroadcastContent": "none"},
            "liveStreamingDetails": {"actualStartTime": "2026-12-24T02:00:00Z"},
        }

        result = merge_stream_status(
            candidate, previous, video, self.now, self.checked_at
        )

        self.assertIsNone(result)

    def test_pending_stream_that_returns_live_is_restored(self):
        previous = self.stream(
            "HHHHHHHHHHH",
            timedelta(hours=-1),
            live=True,
            availability="end_pending",
        )
        candidate = dict(previous, _holodule_live=False)
        video = {
            "id": "HHHHHHHHHHH",
            "snippet": {"liveBroadcastContent": "live", "title": "Back live"},
            "liveStreamingDetails": {},
        }

        result = merge_stream_status(
            candidate, previous, video, self.now, self.checked_at
        )

        self.assertTrue(result["live"])
        self.assertEqual("live", result["availability"])
        self.assertEqual("Back live", result["title"])

    def test_api_missing_record_preserves_previous_live_state_and_timestamp(self):
        previous = self.stream("IIIIIIIIIII", timedelta(hours=-1), live=True)
        candidate = dict(previous, _holodule_live=False)

        result = merge_stream_status(
            candidate, previous, None, self.now, self.checked_at
        )

        self.assertTrue(result["live"])
        self.assertEqual("live", result["availability"])
        self.assertEqual(previous["checkedAt"], result["checkedAt"])

    def test_authoritative_actual_end_time_removes_stream_immediately(self):
        previous = self.stream("JJJJJJJJJJJ", timedelta(hours=-1), live=True)
        candidate = dict(previous, _holodule_live=False)
        video = {
            "id": "JJJJJJJJJJJ",
            "snippet": {"liveBroadcastContent": "none"},
            "liveStreamingDetails": {"actualEndTime": "2026-12-24T02:00:00Z"},
        }

        self.assertIsNone(
            merge_stream_status(candidate, previous, video, self.now, self.checked_at)
        )

    def test_missing_api_response_does_not_advance_checked_at_for_upcoming(self):
        previous = self.stream("KKKKKKKKKKK", timedelta(hours=2))
        candidate = dict(previous, _holodule_live=False)

        result = merge_stream_status(
            candidate, previous, None, self.now, self.checked_at
        )

        self.assertEqual(previous["checkedAt"], result["checkedAt"])


if __name__ == "__main__":
    unittest.main()
