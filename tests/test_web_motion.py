import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from zipfile import ZipFile


SCRIPT = Path(__file__).resolve().parents[1] / "skills/game-character/scripts/web_motion.py"


class WebMotionTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, HOME=str(self.root))
        self.env.pop("VIDEO_API_CONFIG", None)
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

    def command(self, mode, *args, success=True, options=None):
        target = [] if mode == "models" else [self.job]
        result = subprocess.run([sys.executable, "-I", SCRIPT, mode, *target, *args],
                                input=options, capture_output=True, text=True, env=self.env)
        self.stderr = result.stderr
        self.assertNotIn("test-credential", result.stdout + result.stderr)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout

    def service(self, model="demo"):
        clip = self.root / "clip.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=128x72",
                        "-frames:v", "12", "-c:v", "mpeg4", clip], check=True)
        self.calls = []
        self.errors = {}
        test = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def handle_api(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
                test.calls.append((self.command, self.path, body, self.headers.get("Idempotency-Key")))
                code = test.errors.get(self.path, 200)
                if self.headers.get("Authorization") != "Bearer test-credential":
                    code = 401
                if code == "disconnect":
                    return
                self.send_response(code)
                if code == 307:
                    self.send_header("Location", test.redirect)
                data = {
                    "/v1/models": b'{"data":[{"id":"discovered","capabilities":{"frames":true}}]}',
                    "/v1/videos": b'{"id":"job_1"}',
                    "/v1/videos/job_1": b'{"id":"job_1","status":"completed"}',
                    "/v1/videos/job_1/content": clip.read_bytes(),
                }.get(self.path, b"")
                if code >= 300:
                    data = getattr(test, "error_body", b"test-credential")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_POST = do_GET = do_DELETE = handle_api

        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.redirect = f"http://localhost:{server.server_port}/redirected"
        self.cfg = self.root / ".config/game-skills/video.json"
        self.cfg.parent.mkdir(parents=True)
        self.key = self.root / "key"
        self.key.write_text("test-credential")
        self.cfg.write_text(json.dumps(dict(base_url=f"http://127.0.0.1:{server.server_port}/v1",
                                            api_key_file=str(self.key), model=model)))
        for path in (self.key, self.cfg):
            path.chmod(0o600)

    def test_render_pair_and_options(self):
        self.service()
        options = dict(preset="future", audio=False, negative_prompt="cut", cfg=0.7, extra={"x": 1})
        self.command("generate", "--first", self.frames[0], "--last", self.frames[1], "--seconds", "1.25",
                     "--notes", "private-rig.blend", "--prompt", "握住把手", "--options", "-", options=json.dumps(options))
        self.command("resume")
        self.assertEqual([(m, p) for m, p, _, _ in self.calls], [
            ("POST", "/v1/videos"), ("GET", "/v1/videos/job_1"), ("GET", "/v1/videos/job_1/content"),
            ("DELETE", "/v1/videos/job_1")])
        _, _, data, token = self.calls[0]
        self.assertTrue(token)
        self.assertEqual(token, (self.job / "idempotency-key").read_text())
        for name, source in zip(("first", "last"), self.frames):
            self.assertEqual((self.job / (name + ".png")).read_bytes(), source.read_bytes())
            self.assertEqual(data.pop(name + "_frame"), "data:image/png;base64," +
                             base64.b64encode(source.read_bytes()).decode())
        self.assertEqual(data, dict(options, model="demo", prompt="握住把手", seconds=1.25, size="128x72"))
        self.assertFalse(list(self.job.glob("*.zip")))
        self.assertEqual((self.job / "resume.txt").read_text().strip(), "private-rig.blend")
        take = self.job / "takes/take-01"
        self.assertEqual((take / "source.mp4").read_bytes(), (self.root / "clip.mp4").read_bytes())
        self.assertEqual(json.loads((take / "probe.json").read_text())["streams"][0]["nb_read_frames"], "12")
        self.assertFalse((self.job / "takes/take-02").exists())

    def test_text_to_video_and_discovery(self):
        self.service(model=None)
        self.assertTrue(json.loads(self.command("models"))[0]["capabilities"]["frames"])
        opts = self.root / "motion.json"
        opts.write_text('{"prompt":"rain","seed":0}')
        self.command("generate", "--options", opts, "--frames", "31")
        post = next(body for method, _, body, _ in self.calls if method == "POST")
        self.assertEqual(post, dict(prompt="rain", model="discovered", frames=31, seed=0))

    def test_jpeg_webp_and_explicit_size(self):
        self.service()
        for fmt in ("jpeg", "webp"):
            image = self.root / ("render." + fmt)
            subprocess.run(["ffmpeg", "-v", "error", "-i", self.frames[0], image], check=True)
            self.job = self.root / fmt
            self.command("generate", "--first", image, "--size", "800x450", "--prompt", "turn",
                         "--model", "other")
            post = self.calls[-4][2]
            self.assertEqual(post["size"], "800x450")
            self.assertEqual(post["model"], "other")
            self.assertTrue(post["first_frame"].startswith(f"data:image/{fmt};base64,"))
            self.assertNotIn("last_frame", post)

    def test_resume_after_disconnect_does_not_submit(self):
        self.service()
        self.errors["/v1/videos/job_1/content"] = "disconnect"
        self.command("generate", "--prompt", "move", success=False)
        self.assertFalse((self.job / "takes").exists())
        self.assertNotIn("DELETE", [c[0] for c in self.calls])
        self.errors.clear()
        self.command("resume")
        self.command("resume")
        self.assertEqual(sum(c[0] == "POST" for c in self.calls), 1)
        self.assertTrue((self.job / "takes/take-01/source.mp4").is_file())

    def test_unknown_submission_never_reposts(self):
        self.service()
        self.errors["/v1/videos"] = "disconnect"
        self.command("generate", "--prompt", "move", success=False)
        self.command("generate", "--prompt", "move", success=False)
        self.command("resume", success=False)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0][3], (self.job / "idempotency-key").read_text())

    def test_reference_order_and_keep_after_resume(self):
        self.service()
        self.errors["/v1/videos/job_1/content"] = "disconnect"
        self.command("generate", "--ref", self.frames[1], "--ref", self.frames[0], "--keep-remote",
                     "--prompt", "study", "--options", "-", options='{"pins":[null,20]}', success=False)
        post = self.calls[0][2]
        self.assertEqual(post["pins"], [None, 20])
        self.assertNotIn("data:image", (self.job / "options.json").read_text())
        for i, image in enumerate(reversed(self.frames)):
            self.assertEqual(base64.b64decode(post["reference_images"][i].split(",")[1]), image.read_bytes())
            self.assertEqual((self.job / f"ref-{i+1:04d}.png").read_bytes(), image.read_bytes())
        self.errors.clear()
        self.assertIn("extend_from", self.command("resume"))
        self.assertNotIn("DELETE", [c[0] for c in self.calls])

    def test_explicit_replay_checks_endpoint_and_archive(self):
        self.service()
        self.errors["/v1/videos"] = "disconnect"
        self.command("generate", "--prompt", "study", "--ref", self.frames[0], "--last", self.frames[1],
                     "--options", "-", options='{"seed":0}', success=False)
        self.errors.clear()
        for file in ("idempotency-key", "prompt.txt", "ref-0001.png", "last.png", "options.json"):
            path = self.job / file
            saved = path.read_bytes()
            path.write_bytes(saved.replace(b'"seed": 0', b'"seed": 1') if file == "options.json" else saved + b"x")
            self.command("resume", "--replay", success=False)
            path.write_bytes(saved)
        config = self.cfg.read_text()
        self.cfg.write_text(config.replace("/v1", "/other"))
        self.command("resume", "--replay", success=False)
        self.cfg.write_text(config)
        self.assertEqual(len(self.calls), 1)
        self.frames[0].unlink()
        self.command("resume", "--replay")
        self.command("resume", "--replay")
        self.assertEqual([c for c in self.calls if c[0] == "POST"], [self.calls[0]] * 2)
        self.assertNotIn("first_frame", self.calls[0][2])
        self.assertIn("last_frame", self.calls[0][2])

    def test_video_api_config_override(self):
        self.service()
        alt = self.cfg.rename(self.root / "alt.json")
        self.env["VIDEO_API_CONFIG"] = str(alt)
        self.command("models")
        self.command("generate", "--prompt", "test", "--options", "-",
                     options='{"VIDEO_API_CONFIG": "/other"}', success=False)
        self.cfg.symlink_to(alt)
        self.env["VIDEO_API_CONFIG"] = str(self.cfg)
        self.command("models", success=False)
        self.env["VIDEO_API_CONFIG"] = "alt.json"
        self.command("models", success=False)
        self.env["VIDEO_API_CONFIG"] = str(alt)
        alt.chmod(0o644)
        self.command("models", success=False)
        self.assertEqual(len(self.calls), 1)

    def test_bounded_api_diagnostics(self):
        self.service()
        self.errors["/v1/videos"] = 400
        for i, detail in enumerate(("invalid duration\n\x1b", "Bearer test-credential", "body: private prompt",
                                    "data:image/png;base64,xyz", "x" * 5000)):
            self.job = self.root / str(i)
            self.error_body = json.dumps({"error": {"message": detail}}).encode()
            self.command("generate", "--prompt", "private prompt", success=False)
            self.assertIn("HTTP 400", self.stderr)
            self.assertNotIn("\x1b", self.stderr)
            if i == 0:
                self.assertIn("invalid duration", self.stderr)
            else:
                self.assertNotIn(detail[:15], self.stderr)

    def test_no_redirect_and_private_config_only(self):
        self.service()
        for file in (self.key, self.cfg):
            file.chmod(0o644)
            self.command("models", success=False)
            file.chmod(0o600)
        self.assertFalse(self.calls)
        self.command("generate", "--prompt", "move", "--options", "-", options=json.dumps(
            {"base_url": self.redirect, "api_key_file": "not-a-key"}), success=False)
        self.assertFalse(self.calls)
        self.errors["/v1/videos"] = 307
        self.command("generate", "--prompt", "move", success=False)
        self.assertEqual([c[1] for c in self.calls], ["/v1/videos"])

    def test_ambiguous_legacy_ids_stop_before_network_access(self):
        self.service()
        self.job.mkdir()
        (self.job / "resume.txt").write_text("old notes")
        (self.job / "take.mp4.one-job").write_text("job_1")
        (self.job / "take.mp4.two-job").write_text("job_2")
        for flags in ([], ["--replay"]):
            self.command("resume", *flags, success=False)
            self.assertEqual(self.calls, [])
            self.assertFalse((self.job / "takes").exists())

    def test_old_pending_job_only_retrieves_and_never_submits(self):
        self.service()
        self.job.mkdir()
        (self.job / "resume.txt").write_text("old notes")
        (self.job / "take.mp4.old-job").write_text("job_1")
        self.command("resume")
        self.assertEqual([(method, path) for method, path, _, _ in self.calls], [
            ("GET", "/v1/videos/job_1"), ("GET", "/v1/videos/job_1/content"), ("DELETE", "/v1/videos/job_1")])
        self.assertTrue((self.job / "takes/take-01/source.mp4").is_file())

    def test_legacy_download_without_config(self):
        self.job.mkdir()
        (self.job / "resume.txt").write_text("old notes")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=128x72",
                        "-frames:v", "12", "-c:v", "mpeg4", self.job / "take.mp4"], check=True)
        self.command("resume")
        self.command("resume")
        self.assertTrue((self.job / "takes/take-01/probe.json").is_file())

    def test_missing_config_allows_web_handoff(self):
        self.command("generate", "--prompt", "move", success=False)
        self.command("pack", *self.inputs)
        self.command("resume", success=False)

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
