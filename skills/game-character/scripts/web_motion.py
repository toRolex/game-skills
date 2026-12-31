#!/usr/bin/env python3
"""Generate motion references or bundle web inputs, then archive the original takes."""

import argparse
import base64
from contextlib import closing, contextmanager
import http.client
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from urllib.parse import quote, urlsplit
from uuid import uuid4
from zipfile import ZipFile


@contextmanager
def fresh_job(args):
    if args.job.exists():
        raise ValueError("Use a fresh action/version directory")
    args.job.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.job.parent) as tmp:
        root = Path(tmp)
        (root / "resume.txt").write_text(args.resume + "\n", encoding="utf-8")
        yield root
        root.rename(args.job)


def pack(args):
    with fresh_job(args) as root:
        upload = root / "send"
        upload.mkdir()
        slots = []
        for index, (slot, source) in enumerate(args.upload, 1):
            path = Path(source)
            if not path.is_file() or not path.stat().st_size:
                raise ValueError(f"Missing or empty input: {path}")
            name = f"{index:02d}-{path.name}"
            shutil.copyfile(path, upload / name)
            slots.append(f"{slot} ← {name}")
        card = [args.job.name, *slots, "", args.settings, "", "提示词", args.prompt]
        if args.negative:
            card.extend(["", "负面提示词", args.negative])
        card.extend(["", "生成后请将下载的原视频直接发回对话，无需改名或转码。"])
        (upload / "settings.txt").write_text("\n".join(card) + "\n", encoding="utf-8")
        with ZipFile(root / f"{args.job.name}.zip", "x") as bundle:
            for path in sorted(upload.iterdir()):
                bundle.write(path, path.name)
    print(args.job / "send" / "settings.txt")


def private_text(path):
    if not path.is_absolute():
        raise ValueError("Use an absolute path for the video configuration and key")
    with path.open("r", encoding="utf-8") as stream:
        info = os.fstat(stream.fileno())
        if path.is_symlink() or not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Video configuration and key must be private files owned by you (0600)")
        return stream.read().strip()


class VideoAPI:
    def __init__(self):
        config = json.loads(private_text(Path.home() / ".config/game-skills/video.json"))
        self.base = urlsplit(config["base_url"])
        self.model = config.get("model")
        self.connection = http.client.HTTPSConnection
        if self.base.scheme == "http" and self.base.hostname in ("localhost", "127.0.0.1", "::1"):
            self.connection = http.client.HTTPConnection
        elif self.base.scheme != "https":
            raise ValueError("Use HTTPS or a loopback video service")
        if not self.base.hostname or self.base.username is not None or self.base.query or self.base.fragment:
            raise ValueError("Invalid video base URL")
        self.key = private_text(Path(config["api_key_file"]))
        if not self.key or not self.key.isascii() or not self.key.isprintable():
            raise ValueError("Invalid video API key")

    def request(self, method, route, payload=None, *, token=None, output=None):
        # Only the private user config chooses the origin. http.client never follows redirects.
        headers = {"Authorization": "Bearer " + self.key}
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            headers["Idempotency-Key"] = token
            body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
        with closing(self.connection(self.base.hostname, self.base.port, timeout=120)) as conn:
            conn.request(method, self.base.path.rstrip("/") + route, body, headers)
            with conn.getresponse() as response:
                if not 200 <= response.status < 300:
                    raise ValueError(f"Video API {method} returned HTTP {response.status}")
                if output is not None:
                    shutil.copyfileobj(response, output)
                    if response.length:
                        raise ValueError("Incomplete video download. Resume this job.")
                elif method != "DELETE":
                    return json.load(response)

    def models(self):
        return self.request("GET", "/models")["data"]


def add_frame(root, path, slot, body):
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,width,height", "-of", "json", str(path.resolve())])
    stream = json.loads(probe)["streams"][0]
    fmt = {"png": "png", "mjpeg": "jpeg", "webp": "webp"}.get(stream["codec_name"])
    if not fmt:
        raise ValueError("Use PNG, JPEG or WebP renders")
    raw = path.read_bytes()
    (root / f"{slot}.{fmt}").write_bytes(raw)
    if slot == "first":
        body.setdefault("size", f"{stream['width']}x{stream['height']}")
    return f"data:image/{fmt};base64," + base64.b64encode(raw).decode("ascii")


def generate(args):
    body = json.load(args.options) if args.options else {}
    if not isinstance(body, dict):
        raise ValueError("Expected a JSON object for video options")
    if {"base_url", "api_key_file", "api_key", "authorization", "headers"} & body.keys():
        raise ValueError("Keep connection settings and credentials out of generation options")
    for name in ("model", "prompt", "size", "seconds", "frames"):
        value = getattr(args, name)
        if value is not None:
            body[name] = value
    if not body.get("prompt", "").strip():
        raise ValueError("Provide a prompt via --prompt or --options")
    if args.last and not (args.first or body.get("first_frame")):
        raise ValueError("A last frame requires a first frame")
    if not shutil.which("ffprobe"):
        raise ValueError("ffprobe is required to verify the downloaded clip")
    api = VideoAPI()
    if not body.get("model"):
        body["model"] = api.model or next(m["id"] for m in api.models() if m.get("ready", True))
    token = uuid4().hex
    with fresh_job(args) as root:
        (root / "prompt.txt").write_text(body["prompt"], encoding="utf-8")
        frames = {slot + "_frame": add_frame(root, path, slot, body)
                  for slot, path in (("first", args.first), ("last", args.last)) if path}
        (root / "options.json").write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
        body.update(frames)
        (root / "idempotency-key").write_text(token)
    # An interruption after POST must never turn resume into a new submission.
    video_id = api.request("POST", "/videos", body, token=token)["id"]
    (args.job / "video-id").write_text(video_id)
    resume(args.job, api)


def resume(job, api=None):
    if (job / "send/settings.txt").exists():
        raise ValueError("Use receive for returned web clips")
    print((job / "resume.txt").read_text(encoding="utf-8"))
    archived = job / "takes/take-01/source.mp4"
    if archived.is_file():
        print(archived)
        return
    if (job / "take.mp4").is_file():
        return receive(job, job / "take.mp4")
    identity = job / "video-id"
    if not identity.exists():
        # Older clients left the task ID in a sidecar next to the intended output.
        identity = next(job.glob("take.mp4.*-job"), identity)
    video_id = identity.read_text().strip() if identity.is_file() and not identity.is_symlink() else ""
    if video_id in ("", ".", ".."):
        raise ValueError("Submission uncertain. Check the original request before resubmitting.")
    api = api or VideoAPI()
    route = "/videos/" + quote(video_id, safe="")
    while True:
        info = api.request("GET", route)
        if info.get("id") != video_id:
            raise ValueError("Video job mismatch")
        if info["status"] == "completed":
            break
        if info["status"] not in ("queued", "in_progress", "pending", "processing", "running"):
            raise ValueError("Video did not complete. Check the original job.")
        time.sleep(3)
    with TemporaryDirectory(dir=job) as tmp:
        path = Path(tmp) / "take.mp4"
        with path.open("xb") as stream:
            api.request("GET", route + "/content", output=stream)
        receive(job, path)
    try:
        api.request("DELETE", route)
    except (OSError, ValueError, http.client.HTTPException):
        print("Video archived. Remote cleanup pending.", file=sys.stderr)


def receive(job, video):
    # Select the first real video stream, excluding attached cover art.
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-select_streams", "V:0",
        "-count_frames", "-show_entries",
        "stream=codec_name,width,height,avg_frame_rate,r_frame_rate,duration,nb_read_frames",
        "-of", "json", str(video.resolve()),
    ], capture_output=True, text=True, check=True)
    streams = json.loads(probe.stdout)["streams"]
    if probe.stderr or not streams or int(streams[0].get("nb_read_frames", 0)) < 2:
        raise ValueError(f"Expected decodable video: {video} {probe.stderr}")
    takes = job / "takes"
    takes.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=takes) as tmp:
        root = Path(tmp)
        name = "source" + video.suffix
        shutil.copyfile(video, root / name)
        (root / "probe.json").write_text(probe.stdout, encoding="utf-8")
        index = 1
        while (takes / f"take-{index:02d}").exists():
            index += 1
        dest = takes / f"take-{index:02d}"
        root.rename(dest)
    print(dest / name, streams[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("pack")
    create.add_argument("job", type=Path)
    create.add_argument("--upload", nargs=2, action="append", metavar=("SLOT", "FILE"), default=[])
    for key in ("settings", "prompt", "resume"):
        create.add_argument("--" + key, required=True)
    create.add_argument("--negative")
    commands.add_parser("models", help="list video models and capabilities")
    start = commands.add_parser("generate", help="generate and archive one motion reference")
    start.add_argument("job", type=Path)
    start.add_argument("--first", type=Path)
    start.add_argument("--last", type=Path)
    start.add_argument("--model")
    start.add_argument("--prompt")
    start.add_argument("--size")
    start.add_argument("--seconds", type=float)
    start.add_argument("--frames", type=int)
    start.add_argument("--options", type=argparse.FileType("r", encoding="utf-8"), help="JSON file or - for stdin")
    start.add_argument("--notes", dest="resume", default="", help="private local continuation notes")
    fetch = commands.add_parser("resume", help="retrieve a video without a new submission")
    fetch.add_argument("job", type=Path)
    add = commands.add_parser("receive")
    add.add_argument("job", type=Path)
    add.add_argument("video", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        if args.command == "models":
            print(json.dumps(VideoAPI().models(), ensure_ascii=False))
        elif args.command == "generate":
            generate(args)
        elif args.command == "resume":
            resume(args.job)
        elif args.command == "pack":
            if not all(value.strip() for value in (args.settings, args.prompt, args.resume)):
                parser.error("settings, prompt and resume must be nonempty")
            pack(args)
        else:
            for path in [args.job / "resume.txt", args.job / "send/settings.txt"]:
                print(path.read_text(encoding="utf-8"))
            for video in args.video:
                receive(args.job, video)
    except subprocess.CalledProcessError as error:
        parser.error(error.stderr or str(error))
    except StopIteration:
        parser.error("No ready video model was discovered")
    except (KeyError, TypeError, IndexError, AttributeError):
        parser.error("Invalid video configuration, options or API response")
    except http.client.HTTPException:
        parser.error("Video API connection interrupted. Resume the same job.")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
