"""Generate motion references or bundle web inputs, then archive the original takes."""

import argparse
import json
import os
import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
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


def video_use():
    cli = os.environ.get("VIDEO_USE_CLI")
    if cli:
        paths = [Path(cli)]
    else:
        paths = [Path.home() / home / "skills/video-use/scripts/generate.mjs"
                 for home in (".agents", ".codex", ".claude", ".pi/agent", ".gemini/config")]
    for path in paths:
        if path.is_absolute() and path.is_file():
            if not shutil.which("node"):
                raise ValueError("video-use requires Node.js 22 or newer")
            return ["node", path]
    raise ValueError("Set VIDEO_USE_CLI to the absolute path of video-use/scripts/generate.mjs "
                     "or use receive to import a clip locally")


def archive_frame(root, path, slot, body):
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-select_streams", "v:0",
        "-show_entries", "stream=codec_name,width,height", "-of", "json", str(path.resolve())])
    stream = json.loads(probe)["streams"][0]
    fmt = {"png": "png", "mjpeg": "jpeg", "webp": "webp"}.get(stream["codec_name"])
    if not fmt:
        raise ValueError("Use PNG, JPEG or WebP renders")
    shutil.copyfile(path, root / f"{slot}.{fmt}")
    if slot == "first":
        body.setdefault("size", f"{stream['width']}x{stream['height']}")


def request_args(job):
    options = job / "options.json"
    body = json.loads(options.read_text(encoding="utf-8"))
    if (job / "prompt.txt").read_bytes() != body["prompt"].encode():
        raise ValueError("Archived prompt changed")
    args = ["--request", options, "--receipt", job / "receipt.json"]
    for slot in ("first", "last", "ref"):
        for path in sorted(job.glob("ref-*.*" if slot == "ref" else slot + ".*")):
            args.extend(["--" + slot, path])
    return args


def fetch(job, command):
    with TemporaryDirectory(dir=job) as tmp:
        target = Path(tmp) / "take.mp4"
        subprocess.run([*command, "--output", target], stdout=subprocess.DEVNULL, check=True)
        receive(job, target)


def generate(args):
    body = json.load(args.options) if args.options else {}
    if not isinstance(body, dict):
        raise TypeError("Expected a JSON object for video options")
    private = {"video_api_config", "video_use_cli", "base_url", "api_key_file", "api_key",
               "authorization", "headers", "key", "token"}
    if private.intersection(key.lower() for key in body):
        raise ValueError("Keep connection settings and credentials out of generation options")
    for name in ("model", "prompt", "size", "seconds", "frames"):
        value = getattr(args, name)
        if value is not None:
            body[name] = value
    if not body.get("prompt", "").strip():
        raise ValueError("Provide a prompt via --prompt or --options")
    if not shutil.which("ffprobe"):
        raise ValueError("ffprobe is required to verify the downloaded clip")
    client = video_use()
    with fresh_job(args) as root:
        (root / "prompt.txt").write_bytes(body["prompt"].encode())
        for slot, path in (("first", args.first), ("last", args.last)):
            if path:
                archive_frame(root, path, slot, body)
        for index, path in enumerate(args.ref, 1):
            archive_frame(root, path, f"ref-{index:04d}", body)
        (root / "options.json").write_text(json.dumps(body, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    fetch(args.job, client + request_args(args.job))


def resume(job, *, replay=False):
    if (job / "send/settings.txt").exists():
        raise ValueError("Use receive for returned web clips")
    print((job / "resume.txt").read_text(encoding="utf-8"))
    archived = job / "takes/take-01/source.mp4"
    if archived.is_file():
        print(archived)
        return
    if (job / "take.mp4").is_file():
        return receive(job, job / "take.mp4")

    receipt = job / "receipt.json"
    legacy = [job / "video-id", *job.glob("take.mp4.*-job")]
    records = [p for p in (receipt, *legacy) if p.exists() or p.is_symlink()]
    if len(records) != 1 or not records[0].is_file() or records[0].is_symlink():
        raise ValueError("Missing or ambiguous job record. Check the original submission.")
    saved = records[0].read_text(encoding="utf-8").strip()
    if records[0] == receipt:
        data = json.loads(saved)
        if replay and "id" not in data and data.get("key") and data.get("signature"):
            return fetch(job, video_use() + request_args(job) + ["--key", data["key"]])
        saved = data.get("id")
    if not isinstance(saved, str) or not saved:
        raise ValueError("Submission uncertain. Check the original request before resubmitting.")
    print(f"Use {saved} for extend_from while the clip is available.")
    fetch(job, video_use() + ["--resume", saved])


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
    takes.mkdir(parents=True, exist_ok=True)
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
    commands.add_parser("models", help="show the configured video-use model and capabilities")
    start = commands.add_parser("generate", help="generate and archive one motion reference")
    start.add_argument("job", type=Path)
    start.add_argument("--first", type=Path)
    start.add_argument("--last", type=Path)
    start.add_argument("--ref", action="append", type=Path, default=[], help="reference image, repeat in pin order")
    start.add_argument("--keep-remote", action="store_true", help="already the default with video-use")
    start.add_argument("--model")
    start.add_argument("--prompt")
    start.add_argument("--size")
    start.add_argument("--seconds", type=float)
    start.add_argument("--frames", type=int)
    start.add_argument("--options", type=argparse.FileType("r", encoding="utf-8"), help="JSON file or - for stdin")
    start.add_argument("--notes", dest="resume", default="", help="private local continuation notes")
    recover = commands.add_parser("resume", help="retrieve a video without a new submission")
    recover.add_argument("job", type=Path)
    recover.add_argument("--replay", action="store_true", help="replay a lost POST only while its idempotency key is live")
    add = commands.add_parser("receive", help="import original footage locally, with or without a web bundle")
    add.add_argument("job", type=Path)
    add.add_argument("video", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        if args.command == "models":
            subprocess.run(video_use() + ["--models"], check=True)
        elif args.command == "generate":
            generate(args)
        elif args.command == "resume":
            resume(args.job, replay=args.replay)
        elif args.command == "pack":
            if not all(value.strip() for value in (args.settings, args.prompt, args.resume)):
                parser.error("settings, prompt and resume must be nonempty")
            pack(args)
        else:
            settings = args.job / "send/settings.txt"
            if settings.is_file():
                print((args.job / "resume.txt").read_text(encoding="utf-8"))
                print(settings.read_text(encoding="utf-8"))
            elif (args.job / "resume.txt").exists():
                raise ValueError("Use a fresh directory for imported clips or resume the existing job")
            for video in args.video:
                receive(args.job, video)
    except subprocess.CalledProcessError as error:
        parser.error(error.stderr or f"{error.cmd[0]} exited with status {error.returncode}")
    except (KeyError, TypeError, IndexError, AttributeError):
        parser.error("Invalid video configuration, options or API response")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
