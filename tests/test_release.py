import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from mia_release import Release, check_release, install_release, installed_version, version_key

SHA="a"*40
TREE="b"*40

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        (self.root/"MIA-VERSION.txt").write_text("0.7.0\n")
        self.addCleanup(self.tmp.cleanup)

    def feed(self, tag, draft=False, prerelease=False):
        calls=[]
        def fetch(url,limit):
            calls.append(url)
            if url.endswith("/releases/latest"):
                return json.dumps({"tag_name":tag,"draft":draft,"prerelease":prerelease}).encode()
            return json.dumps({"sha":SHA,"commit":{"tree":{"sha":TREE}}}).encode()
        return fetch,calls

    def test_jump_directly_from_seven_to_nine(self):
        fetch,calls=self.feed("v0.9.0")
        release=check_release(self.root,fetch)
        self.assertEqual(release,Release("0.9.0",SHA,TREE))
        self.assertTrue(calls[-1].endswith("/commits/v0.9.0"))
        with patch("mia_maintenance.stage_update",return_value=(self.root,None,True)) as update:
            self.assertTrue(install_release(self.root,release))
            update.assert_called_once_with(self.root,target_sha=SHA,expected_version="0.9.0",expected_tree=TREE)

    def test_ignore_older_same_or_nonstable(self):
        for tag,draft,prerelease in [("v0.6.0",False,False),("v0.7.0",False,False),("v0.9.0",True,False),("v0.9.0",False,True)]:
            fetch,calls=self.feed(tag,draft,prerelease)
            self.assertIsNone(check_release(self.root,fetch))
            self.assertEqual(len(calls),1)

    def test_no_published_release(self):
        def fetch(url,limit):
            raise HTTPError(url,404,"Not found",{},None)
        self.assertIsNone(check_release(self.root,fetch))

    def test_offline_does_not_change_version(self):
        def fetch(url,limit):
            raise URLError("offline")
        with self.assertRaises(URLError):
            check_release(self.root,fetch)
        self.assertEqual(installed_version(self.root),"0.7.0")

    def test_invalid_tag_and_sha_rejected(self):
        fetch,_=self.feed("v0.9.0/../../")
        with self.assertRaises(ValueError):
            check_release(self.root,fetch)
        with self.assertRaises(ValueError):
            Release("0.9.0","invalid")

    def test_development_to_stable(self):
        self.assertLess(version_key("0.7.0-dev"),version_key("0.7.0"))

    def test_stale_approval_never_downgrades(self):
        with patch("mia_maintenance.stage_update") as update:
            self.assertFalse(install_release(self.root,Release("0.6.0",SHA)))
            update.assert_not_called()

    def test_preview_channel_selects_highest_published_compatible_version(self):
        (self.root/"MIA-VERSION.txt").write_text("0.8.3-dev\n")
        items = [
            {"tag_name":"v0.9.0-dev","draft":True,"prerelease":True},
            {"tag_name":"v0.8.4-dev","draft":False,"prerelease":True},
            {"tag_name":"v0.8.3","draft":False,"prerelease":False},
            {"tag_name":"v0.8.9","draft":False,"prerelease":True},
            {"tag_name":"v0.8.8-dev","draft":False,"prerelease":False},
        ]
        calls=[]
        def fetch(url, limit):
            calls.append(url)
            if "/releases?" in url:
                return json.dumps(items).encode()
            return json.dumps({"sha":SHA,"commit":{"tree":{"sha":TREE}}}).encode()
        self.assertEqual(check_release(self.root,fetch), Release("0.8.4-dev",SHA,TREE))
        self.assertTrue(calls[-1].endswith("/commits/v0.8.4-dev"))
        items.append({"tag_name":"v0.8.4","draft":False,"prerelease":False})
        self.assertEqual(check_release(self.root,fetch), Release("0.8.4",SHA,TREE))
        with patch("mia_maintenance.stage_update",return_value=(self.root,None,True)) as update:
            self.assertTrue(install_release(self.root,Release("0.8.4-dev",SHA,TREE)))
            update.assert_called_once_with(self.root,target_sha=SHA,expected_version="0.8.4-dev",expected_tree=TREE)

    def test_stable_installation_cannot_silently_install_preview(self):
        with patch("mia_maintenance.stage_update") as update:
            with self.assertRaisesRegex(ValueError,"explicit preview enrollment"):
                install_release(self.root,Release("0.8.4-dev",SHA,TREE))
            update.assert_not_called()

    def test_incomplete_approval_never_installs(self):
        with patch("mia_maintenance.stage_update") as update:
            with self.assertRaisesRegex(ValueError,"approved Git tree"):
                install_release(self.root,Release("0.9.0",SHA))
            update.assert_not_called()
