#!/usr/bin/env python3
"""Generate H3 motion references or bundle web inputs, then archive the original takes."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import subprocess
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


def h3(args):
    if not shutil.which("h3-motion"):
        raise ValueError("h3-motion unavailable. Use pack for a web handoff.")
    settings = {"seconds": args.seconds, "preset": args.preset}
    if args.seed is not None:
        settings["seed"] = args.seed
    cmd = ["h3-motion"]
    # Publish the job before submitting. A second launch cannot submit this version again.
    with fresh_job(args) as root:
        for slot, source in (("first", args.first), ("last", args.last)):
            if source is not None:
                if not source.is_file() or not source.stat().st_size:
                    raise ValueError(f"Missing or empty input: {source}")
                shutil.copyfile(source, root / f"{slot}.png")
                cmd.extend([f"--{slot}", args.job / f"{slot}.png"])
        (root / "prompt.txt").write_text(args.prompt, encoding="utf-8")
        (root / "h3.json").write_text(json.dumps(settings) + "\n", encoding="utf-8")
    for key, value in settings.items():
        cmd.extend([f"--{key}", str(value)])
    video = args.job / "take.mp4"
    subprocess.run([*cmd, "--output", video], input=args.prompt.encode("utf-8"), check=True)
    receive(args.job, video)


def resume_h3(job):
    if not (job / "h3.json").is_file():
        raise ValueError("Expected an H3 job. Use receive for returned web clips.")
    print((job / "resume.txt").read_text(encoding="utf-8"))
    archived = job / "takes/take-01/source.mp4"
    if archived.is_file():
        print(archived)
        return
    video = job / "take.mp4"
    if not video.exists():
        subprocess.run(["h3-motion", "--resume", "--output", video], check=True)
    receive(job, video)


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
    generate = commands.add_parser("h3", help="generate and archive a new reference")
    generate.add_argument("job", type=Path)
    generate.add_argument("--first", type=Path, required=True)
    generate.add_argument("--last", type=Path)
    generate.add_argument("--seconds", type=int, choices=range(4, 16), default=5)
    generate.add_argument("--preset", choices=("balanced", "fast"), default="balanced")
    generate.add_argument("--seed", type=int)
    generate.add_argument("--prompt", required=True)
    generate.add_argument("--notes", dest="resume", required=True, help="private local notes for continuing the task")
    resume = commands.add_parser("resume", help="retrieve an existing H3 job without resubmitting")
    resume.add_argument("job", type=Path)
    add = commands.add_parser("receive")
    add.add_argument("job", type=Path)
    add.add_argument("video", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        if args.command in ("pack", "h3"):
            if not args.prompt.strip() or not args.resume.strip():
                parser.error("prompt and local notes must be nonempty")
            if args.command == "h3":
                h3(args)
            else:
                if not args.settings.strip():
                    parser.error("settings must be nonempty")
                pack(args)
        elif args.command == "resume":
            resume_h3(args.job)
        else:
            for path in [args.job / "resume.txt", args.job / "send/settings.txt"]:
                print(path.read_text(encoding="utf-8"))
            for video in args.video:
                receive(args.job, video)
    except subprocess.CalledProcessError as error:
        parser.error(error.stderr or str(error))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
