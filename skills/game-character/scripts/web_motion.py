#!/usr/bin/env python3
"""Bundle only the requested web inputs and keep returned motion takes with the job."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def pack(args):
    if args.job.exists():
        raise ValueError("Use a fresh action/version directory")
    args.job.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.job.parent) as tmp:
        root = Path(tmp)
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
        (root / "resume.txt").write_text(args.resume + "\n", encoding="utf-8")
        root.rename(args.job)
    print(args.job / "send" / "settings.txt")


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
    add = commands.add_parser("receive")
    add.add_argument("job", type=Path)
    add.add_argument("video", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        if args.command == "pack":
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
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
