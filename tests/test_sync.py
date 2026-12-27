from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, "-c", "user.name=Test",
                                    "-c", "user.email=test@example.org", *args])


class SyncTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        source = Path(tmp.name) / "source"
        self.project = Path(tmp.name) / "game project"
        self.script = source / "scripts/sync-skills.py"
        self.script.parent.mkdir(parents=True)
        shutil.copy(Path(__file__).resolve().parents[1] / "scripts" / self.script.name, self.script)
        for root, prefix in [(source, source), (self.project, self.project / ".agents")]:
            folder = prefix / "skills/game"
            folder.mkdir(parents=True)
            git(root, "init", "-q")
            (folder / "guide").write_text("old\na\nb\nc\nend\n")
            git(root, "add", ".")
            git(root, "commit", "-qm", "base")
        self.guide = folder / "guide"
        (source / "skills/game/guide").write_text("new\na\nb\nc\nend\n")
        (source / "skills/game/new").write_text("added")
        git(source, "add", ".")
        git(source, "commit", "-qm", "update")

    def sync(self, *args):
        return subprocess.run([sys.executable, self.script, self.project, *args],
                              capture_output=True).returncode

    def test_preserves_unstaged_customization_and_stages_only_shared_content(self):
        self.guide.write_text("old\na\nb\nc\nlocal\n")
        self.assertEqual(self.sync(), 1)
        self.assertEqual(self.sync("--stage-from", "HEAD^"), 2)
        self.assertEqual(self.guide.read_text(), "new\na\nb\nc\nlocal\n")
        self.assertEqual(git(self.project, "show", ":.agents/skills/game/guide"),
                         b"new\na\nb\nc\nend\n")
        self.assertEqual(self.guide.with_name("new").read_text(), "added")

    def test_conflict_keeps_whole_install_intact(self):
        self.guide.write_text("different\n")
        self.assertEqual(self.sync("--stage-from", "HEAD^"), 1)
        self.assertEqual(self.guide.read_text(), "different\n")
        self.assertFalse(self.guide.with_name("new").exists())
        self.assertEqual(git(self.project, "diff", "--cached"), b"")

    def test_clean_update_and_recheck(self):
        self.assertEqual(self.sync("--stage-from", "HEAD^"), 0)
        self.assertEqual(self.sync(), 0)
