import unittest

from sync import SyncError, TITLE, checked_tracks, classify, difference


class SyncTests(unittest.TestCase):
    def test_paid_and_preview_only_tracks_are_excluded(self):
        for fee, privilege, playable, free in [
            (1, 1, 320000, 0), (4, 4, 320000, 320000), (0, 1, 320000, 320000),
            (8, 8, 0, 320000), (0, 0, 320000, 0),
        ]:
            with self.subTest(fee=fee, privilege=privilege, playable=playable, free=free):
                rights = dict(fee=privilege, st=0, pl=playable, fl=free)
                self.assertNotEqual(classify(fee, rights), "免费")

    def test_free_standard_quality_with_paid_higher_quality(self):
        self.assertEqual(classify(8, dict(fee=8, st=0, pl=320000, fl=320000)), "免费")
        quality = [{"chargeType": 0, "rate": 128000}, {"chargeType": 1, "rate": 999000}]
        rights = dict(fee=0, st=0, pl=320000, fl=0, chargeInfoList=quality)
        self.assertEqual(classify(0, rights), "免费")
        self.assertNotEqual(classify(0, dict(rights, st=-200)), "免费")

    def test_cloud_entries_not_in_displayed_total(self):
        item = dict(id=11, userId=7, specialType=0, privacy=10, name=TITLE, trackCount=1,
                    trackIds=[{"id": 8, "t": 0}, {"id": 3, "t": 1}, {"id": 5, "t": 2}])
        self.assertEqual(checked_tracks(item, 7, 11, source=False), [8, 3, 5])
        with self.assertRaises(SyncError):
            checked_tracks(dict(item, trackCount=4), 7, 11, source=False)

    def test_never_treat_likes_or_someone_elses_list_as_target(self):
        item = dict(id=11, userId=7, specialType=0, privacy=10, name=TITLE, trackCount=0, trackIds=[])
        for change in (dict(specialType=5), dict(userId=8), dict(privacy=0), dict(name="其他歌单")):
            with self.subTest(change=change), self.assertRaises(SyncError):
                checked_tracks(dict(item, **change), 7, 11, source=False)

    def test_incremental_changes_preserve_like_order(self):
        self.assertEqual(difference([5, 2, 4], [2, 8]), ([5, 4], [8]))
        self.assertEqual(difference([5, 2], [2, 5]), ([], []))
