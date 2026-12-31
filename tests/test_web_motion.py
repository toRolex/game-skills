import json
import os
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
        self.env = dict(os.environ, PATH=str(self.root) + os.pathsep + os.environ['PATH'])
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
                                capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout

    def fake_h3(self, mode="ok"):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=128x72",
                        "-frames:v", "12", "-c:v", "mpeg4", self.root / "clip.mp4"], check=True)
        self.env["FAKE_MODE"] = mode
        self.h3 = ["--first", self.frames[0], "--prompt", "握住门把手\n固定机位",
                   "--notes", "private-rig.blend"]
        tool = self.root / "h3-motion"
        tool.write_text("""#!/usr/bin/env python3
import json, os, shutil, sys
from pathlib import Path
root = Path(__file__).parent
args = sys.argv[1:]
out = Path(args[args.index("--output")+1])
with (root / "calls").open("a") as log:
    prompt = "" if "--resume" in args else sys.stdin.read()
    print(json.dumps([args, prompt]), file=log)
if "--resume" not in args and os.environ["FAKE_MODE"] == "interrupt":
    sys.exit(1)
shutil.copyfile(root / "clip.mp4", out)
if os.environ["FAKE_MODE"] == "after_download":
    sys.exit(1)
""", encoding="utf-8")
        tool.chmod(0o700)

    def calls(self):
        return [json.loads(line) for line in (self.root / "calls").read_text().splitlines()]

    def test_h3_inputs_local_notes_and_archive(self):
        self.fake_h3()
        self.command("h3", *self.h3, "--last", self.frames[1], "--seed", "0")
        self.command("h3", *self.h3, success=False)
        self.command("resume")
        self.assertEqual(self.calls(), [[["--first", str(self.job / "first.png"),
                                        "--last", str(self.job / "last.png"), "--seconds", "5",
                                        "--preset", "balanced", "--seed", "0",
                                        "--output", str(self.job / "take.mp4")], self.h3[3]]])
        for name, source in zip(("first.png", "last.png"), self.frames):
            self.assertEqual((self.job / name).read_bytes(), source.read_bytes())
        self.assertFalse((self.job / "send").exists())
        self.assertFalse(list(self.job.glob("*.zip")))
        self.assertEqual((self.job / "resume.txt").read_text().strip(), self.h3[5])
        take = self.job / "takes/take-01"
        self.assertEqual((take / "source.mp4").read_bytes(), (self.root / "clip.mp4").read_bytes())
        self.assertEqual(json.loads((take / "probe.json").read_text())["streams"][0]["nb_read_frames"], "12")
        self.assertFalse((self.job / "takes/take-02").exists())

    def test_h3_resume_without_new_submission(self):
        self.fake_h3("interrupt")
        self.command("h3", *self.h3, "--preset", "fast", "--seconds", "4", success=False)
        self.command("h3", *self.h3, success=False)
        self.command("resume")
        self.command("resume")
        submit, resume = self.calls()
        self.assertNotIn("--last", submit[0])
        self.assertIn("fast", submit[0])
        self.assertIn("4", submit[0])
        self.assertEqual(resume, [["--resume", "--output", str(self.job / "take.mp4")], ""])
        self.assertTrue((self.job / "takes/take-01/source.mp4").is_file())

    def test_h3_resume_local_download_offline(self):
        self.fake_h3("after_download")
        self.command("h3", *self.h3, success=False)
        self.command("resume")
        self.assertEqual(len(self.calls()), 1)
        self.assertTrue((self.job / "takes/take-01/probe.json").is_file())

    def test_invalid_h3_or_missing_tool_leaves_web_handoff_available(self):
        self.fake_h3()
        for flags in (["--seconds", "3"], ["--seconds", "16"], ["--last", self.root / "missing"]):
            self.command("h3", *self.h3, *flags, success=False)
            self.assertFalse(self.job.exists())
        self.env["PATH"] = str(self.root / "empty")
        self.command("h3", *self.h3, success=False)
        self.command("pack", *self.inputs)
        self.command("resume", success=False)
        self.assertFalse((self.root / "calls").exists())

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
