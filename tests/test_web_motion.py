import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile


SCRIPT = Path(__file__).resolve().parents[1] / "skills/game-character/scripts/web_motion.py"


class WebMotionTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.job = self.root / "reach-v1"
        self.frames = []
        for color in ("red", "blue"):
            path = self.root / color / "frame.png"
            path.parent.mkdir()
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            f"color={color}:size=128x72", "-frames:v", "1", str(path)], check=True)
            self.frames.append(path)
        self.inputs = ["--upload", "首帧", self.frames[0], "--upload", "尾帧", self.frames[1],
                       "--settings", "首尾帧 16:9", "--prompt", "右手接触把手\n固定机位",
                       "--negative", "切镜", "--resume", "private-rig.blend"]

    def command(self, mode, *args, success=True):
        result = subprocess.run([sys.executable, SCRIPT, mode, self.job, *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout

    def test_upload_order_and_privacy(self):
        self.command("pack", *self.inputs)
        self.command("pack", *self.inputs, success=False)
        with ZipFile(self.job / "reach-v1.zip") as bundle:
            self.assertEqual(bundle.namelist(), ["01-frame.png", "02-frame.png", "settings.txt"])
            for i, path in enumerate(self.frames, 1):
                self.assertEqual(bundle.read(f"0{i}-frame.png"), path.read_bytes())
            card = bundle.read("settings.txt").decode()
            for value in ("首帧 ← 01-frame.png", "尾帧 ← 02-frame.png", "首尾帧 16:9", "右手接触把手\n固定机位", "切镜"):
                self.assertIn(value, card)
            self.assertNotIn("private-rig", card)

    def test_text_only(self):
        self.command("pack", "--settings", "文生视频", "--prompt", "雨滴落下", "--resume", "vfx")
        with ZipFile(self.job / "reach-v1.zip") as bundle:
            self.assertEqual(bundle.namelist(), ["settings.txt"])
            self.assertIn("雨滴落下", bundle.read("settings.txt").decode())

    def test_missing_upload_allows_retry(self):
        self.command("pack", *self.inputs, "--upload", "道具", self.root / "missing", success=False)
        self.command("pack", *self.inputs)

    def test_resume_and_keep_multiple_originals(self):
        self.command("pack", *self.inputs)
        self.command("receive", self.frames[0], success=False)
        for i, path in enumerate(self.frames, 1):
            clip = path.with_name("网页下载 1.mp4")
            subprocess.run(["ffmpeg", "-v", "error", "-loop", "1", "-i", str(path),
                            "-frames:v", "12", "-c:v", "mpeg4", str(clip)], check=True)
            message = self.command("receive", clip)
            self.assertIn("private-rig.blend", message)
            take = self.job / "takes" / f"take-{i:02d}"
            info = json.loads((take / "probe.json").read_text())["streams"][0]
            self.assertEqual((info["width"], info["height"], info["nb_read_frames"]), (128, 72, "12"))
        for i, path in enumerate(self.frames, 1):
            original = path.with_name("网页下载 1.mp4")
            self.assertEqual((self.job / "takes" / f"take-{i:02d}" / "source.mp4").read_bytes(),
                             original.read_bytes())


if __name__ == "__main__":
    unittest.main()
