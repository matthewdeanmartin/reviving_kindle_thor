"""Read-only backup helpers for a single USB-connected Kindle Fire HDX 7."""

from collections import defaultdict
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import re
import socket
import stat
import struct
import subprocess
import tarfile
import time
from urllib.parse import quote
import zlib

ROOT = Path(__file__).resolve().parent
MODELS = {"KFTHWI", "KFTHWA"}


def adb(*args):
    return subprocess.check_output(
        ["adb", "-d", *args], encoding="utf-8", timeout=60
    ).strip()


def identify():
    model = adb("shell", "getprop", "ro.product.model")
    device = adb("shell", "getprop", "ro.product.device")
    sdk = adb("shell", "getprop", "ro.build.version.sdk")
    if model not in MODELS or device != "thor" or sdk != "19":
        raise ValueError(f"Expected Thor on API 19, got {model} {device} API {sdk}")
    return model


def connect(service):
    """Use the local adb server. KitKat expects colon-separated backup arguments."""
    sock = socket.create_connection(("127.0.0.1", 5037), timeout=450)
    try:
        with sock.makefile("rb", buffering=0) as stream:
            for command in (b"host:transport-usb", service):
                sock.sendall(f"{len(command):04x}".encode() + command)
                if exact(stream, 4) != b"OKAY":
                    raise OSError(exact(stream, int(exact(stream, 4), 16)))
        return sock
    except Exception:
        sock.close()
        raise


def exact(stream, count):
    result = bytearray()
    while len(result) < count:
        block = stream.read(count - len(result))
        if not block:
            raise EOFError("USB connection closed unexpectedly")
        result.extend(block)
    return bytes(result)


def safe_name(name, used):
    # Preserve a mapping to the device name in the inventory.
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).rstrip(". ")
    if not value or re.match(
        r"(?i)^(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])(\.|$)", value
    ):
        value = "_" + value
    while value.casefold() in used:
        value = "_" + value
    used.add(value.casefold())
    return value


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class Sync:
    """ADB sync v1. Directory listings include dotfiles, unlike shell globs."""

    def __init__(self, sock):
        self.sock = sock
        self.stream = sock.makefile("rb")

    def request(self, command, path):
        data = path.encode()
        self.sock.sendall(command + struct.pack("<I", len(data)) + data)

    def fields(self, fmt):
        return struct.unpack(fmt, exact(self.stream, struct.calcsize(fmt)))

    def listing(self, path):
        self.request(b"LIST", path)
        while True:
            kind, mode, size, mtime, length = self.fields("<4sIIII")
            if kind == b"DONE":
                return
            if kind != b"DENT" or length > 65535:
                raise ValueError("Unexpected directory entry")
            name = exact(self.stream, length).decode()
            if name not in (".", ".."):
                if "/" in name or not name:
                    raise ValueError("Invalid source filename")
                yield name, mode, size, mtime

    def tree(self, src, folder):
        folder.mkdir(exist_ok=True)
        used = set()
        for name, mode, size, mtime in sorted(self.listing(src)):
            child = src + "/" + name
            path = folder / safe_name(name, used)
            if stat.S_ISDIR(mode):
                yield from self.tree(child, path)
            elif stat.S_ISREG(mode):
                yield child, path, size, mtime
            else:
                raise ValueError(f"Unexpected special file {child}")

    def installers(self, packages, folder):
        folder.mkdir(exist_ok=True)
        used = set()
        for package, src in sorted(packages.items()):
            self.request(b"STAT", src)
            kind, mode, size, mtime = self.fields("<4sIII")
            if kind != b"STAT" or not stat.S_ISREG(mode):
                raise ValueError(f"Cannot read installer for {package}")
            yield src, folder / safe_name(package + ".apk", used), size, mtime

    def receive(self, src, path, expected, mtime, temp):
        self.request(b"RECV", src)
        checksum = hashlib.sha256()
        with temp.open("xb") as output:
            while True:
                kind, length = self.fields("<4sI")
                if kind == b"DONE":
                    break
                if length > 65536:
                    raise ValueError("Invalid ADB block length")
                block = exact(self.stream, length)
                if kind != b"DATA":
                    raise OSError(block)
                output.write(block)
                checksum.update(block)
        if temp.stat().st_size != expected or digest(temp) != checksum.hexdigest():
            raise ValueError(f"Size or digest changed during transfer of {src}")
        if mtime:
            os.utime(temp, (mtime, mtime))
        temp.replace(path)
        return checksum.hexdigest()


def user_apps():
    packages = {}
    for line in adb("shell", "pm", "list", "packages", "-3", "-f").splitlines():
        if line.startswith("package:"):
            path, name = line[8:].rsplit("=", 1)
            if not re.fullmatch(r"[a-zA-Z0-9_.]+", name):
                raise ValueError("Malformed package name")
            packages[name] = path
    return packages


def save_files(folder):
    folder.mkdir(parents=True, exist_ok=False)
    metadata = folder / "Metadata"
    metadata.mkdir()
    packages = user_apps()
    (metadata / "user-apps.json").write_text(
        json.dumps(packages, indent=2), encoding="utf-8"
    )
    with (
        connect(b"sync:") as sock,
        (folder / "SHA256SUMS.txt").open("x", encoding="utf-8") as sums,
    ):
        sync = Sync(sock)
        files = list(sync.tree("/sdcard", folder / "Shared"))
        if not files:
            raise ValueError(
                "Empty storage listing. Unlock the Fire and check USB access."
            )
        files.extend(sync.installers(packages, folder / "Apps"))
        rows = [
            [src, path.relative_to(folder).as_posix(), size, mt]
            for src, path, size, mt in files
        ]
        (metadata / "inventory.json").write_text(
            json.dumps(rows, indent=2), encoding="utf-8"
        )
        print(
            f"{len(files)} files including {len(packages)} APKs, {sum(row[2] for row in rows):,} bytes"
        )
        for i, item in enumerate(files, 1):
            checksum = sync.receive(*item, metadata / "transfer.part")
            print(
                checksum + "  " + item[1].relative_to(folder).as_posix(),
                file=sums,
                flush=True,
            )
            if i % 250 == 0:
                print(f"{i}/{len(files)}", flush=True)
    verify(folder)
    reading_index(folder)
    review(folder)


def verify(folder):
    entries = (folder / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    inventory = json.loads(
        (folder / "Metadata/inventory.json").read_text(encoding="utf-8")
    )
    if not inventory or len(entries) != len(inventory):
        raise ValueError("Incomplete backup inventory")
    for line, (_, name, size, _) in zip(entries, inventory):
        path = (folder / name).resolve()
        if (
            not path.is_relative_to(folder)
            or path.stat().st_size != size
            or line != digest(path) + "  " + name
        ):
            raise ValueError(f"Verification failed for {name}")
    print(f"Verified {len(entries)} files")


def reading_index(folder):
    links = []
    for path in (folder / "Shared").rglob("*"):
        if path.is_file() and path.suffix.lower() in (
            ".pdf",
            ".epub",
            ".prc",
            ".mobi",
            ".txt",
        ):
            name = path.relative_to(folder).as_posix()
            links.append(f'<li><a href="{quote(name)}">{html.escape(name)}</a></li>')
    (folder / "Reading files.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Fire library</title>'
        "<style>body{font:17px/1.6 system-ui;max-width:64em;margin:3em auto;overflow-wrap:anywhere}</style>"
        "<h1>Local reading files</h1><ul>" + "\n".join(sorted(links)) + "</ul>",
        encoding="utf-8",
    )


def check_archive(path):
    """Stream the legacy AB container without extracting untrusted paths."""
    with path.open("rb") as raw:
        if raw.readline(32) != b"ANDROID BACKUP\n" or raw.readline(8) not in (
            b"1\n",
            b"2\n",
        ):
            raise ValueError("Expected an Android 4.4 backup")
        compression = raw.readline(8)
        if compression not in (b"0\n", b"1\n"):
            raise ValueError("Invalid compression flag")
        if raw.readline(32) != b"none\n":
            raise ValueError(
                "Encrypted or invalid archive. Contents not verified. Keep the password private."
            )
        decoder = zlib.decompressobj() if compression == b"1\n" else None

        class Reader:
            pending = b""

            def read(self, n):
                while len(self.pending) < n:
                    block = raw.read(16384)
                    if not block:
                        break
                    self.pending += decoder.decompress(block) if decoder else block
                data, self.pending = self.pending[:n], self.pending[n:]
                return data

        reader = Reader()
        packages = set()
        with tarfile.open(mode="r|", fileobj=reader) as archive:
            for entry in archive:
                fields = entry.name.split("/")
                if (
                    entry.isfile()
                    and entry.size
                    and len(fields) >= 4
                    and fields[0] == "apps"
                    and fields[2] not in {"a", "_manifest", "_meta"}
                ):
                    packages.add(fields[1])
        while reader.read(65536):
            pass
        if decoder and not decoder.eof:
            raise ValueError("Truncated compressed stream")
        if not packages:
            raise ValueError("Archive contains no nonempty app data")
        print(f"Found nonempty data for {len(packages)} packages")
        return packages


def save_data(path, excluded):
    apps = user_apps()
    unknown = set(excluded) - apps.keys()
    if unknown:
        raise ValueError(f"Unknown exclusions {unknown}")
    names = sorted(apps.keys() - set(excluded))
    request = b"backup:-noapk:-noshared:" + ":".join(names).encode()
    if not names or len(request) >= 4096:
        raise ValueError("Empty or oversized package list")
    partial = path.with_suffix(".ab.partial")
    if path.exists() or path.suffix != ".ab":
        raise ValueError("Choose a new .ab filename")
    path.parent.mkdir(parents=True, exist_ok=True)
    print(
        "Unlock the tablet and confirm Back up my data within 60 seconds.", flush=True
    )
    with partial.open("xb") as output, connect(request) as sock:
        while block := sock.recv(131072):
            output.write(block)
    if partial.stat().st_size < 1024:
        raise ValueError("Empty or tiny backup. Check the prompt and Android logs.")
    partial.rename(path)
    checksum = digest(path)
    path.with_suffix(".ab.sha256").write_text(
        checksum + "  " + path.name + "\n", encoding="utf-8"
    )
    print(f"Saved {path}. SHA-256 {checksum}")
    packages = check_archive(path)
    print("Requested packages without nonempty data:", sorted(set(names) - packages))


def review(folder):
    """Group likely personal files without opening the documents or contacting a service."""
    groups = defaultdict(list)
    for line in (folder / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        checksum, name = line.split("  ", 1)
        if name.startswith("Shared/") and ".." not in Path(name).parts:
            groups[checksum].append(name)
    sections = defaultdict(list)
    for names in groups.values():
        for name in sorted(names, key=lambda n: n.startswith("Shared/Android/")):
            path = Path(name)
            ext = path.suffix.lower()
            if ext in {
                ".anki2",
                ".apkg",
                ".colpkg",
                ".pdb",
                ".csv",
                ".vcf",
                ".ics",
                ".kdbx",
            }:
                title = "Study files and personal databases"
            elif (
                path.parts[1] in {"Pictures", "DCIM"}
                and ".thumbnails" not in path.parts
                and ext in {".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov"}
            ):
                title = "Camera and pictures"
            elif ext in {
                ".pdf",
                ".epub",
                ".mobi",
                ".doc",
                ".docx",
                ".xls",
                ".xlsx",
                ".ppt",
                ".pptx",
                ".odt",
                ".txt",
                ".rtf",
            }:
                title = "Books and documents"
            elif (
                ext in {".mp3", ".m4a", ".wav", ".ogg", ".flac"}
                and path.parts[1] != "Android"
            ):
                title = "Audio"
            else:
                continue
            sections[title].append((name, names))
            break
    body = [
        '<!doctype html><meta charset="utf-8"><title>Files worth checking</title>',
        "<style>body{font:16px/1.6 system-ui;max-width:65em;margin:3em auto;padding:0 1em;overflow-wrap:anywhere}li{margin-bottom:.6em}small{color:#586574}a{color:#145891}</style>",
        "<h1>Files worth checking</h1><p>Selected by folder and extension. Each entry represents one distinct file by SHA-256. Other copies in this backup appear underneath. No other devices, folders or cloud libraries were searched. Keep the full backup, including app data.</p>",
    ]
    for title, items in sorted(sections.items(), key=lambda pair: len(pair[1])):
        body.append(f"<h2>{title} ({len(items)})</h2><ul>")
        for name, names in sorted(items):
            body.append(f'<li><a href="{quote(name)}">{html.escape(name)}</a>')
            for other in names:
                if other != name:
                    body.append(
                        f"<br><small>Also saved as {html.escape(other)}</small>"
                    )
            body.append("</li>")
        body.append("</ul>")
    (folder / "Files worth checking.html").write_text("\n".join(body), encoding="utf-8")
    print({title: len(items) for title, items in sections.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("probe")
    for action in ("files", "verify", "data", "check", "review"):
        sub = commands.add_parser(action)
        sub.add_argument("path", type=Path)
        if action == "data":
            sub.add_argument("--exclude", action="append", default=[])
    args = parser.parse_args()
    if args.action == "probe":
        model = identify()
        for _ in range(60):
            if identify() != model:
                raise ValueError("Device changed")
            time.sleep(1)
        print(f"{model} responded to all 60 probes")
        return
    path = args.path.expanduser().resolve()
    if args.action == "verify":
        verify(path)
    elif args.action == "review":
        review(path)
    elif args.action == "check":
        check_archive(path)
    else:
        if path.is_relative_to(ROOT):
            parser.error("Save private exports outside the checkout")
        identify()
        if args.action == "files":
            save_files(path)
        else:
            save_data(path, args.exclude)


if __name__ == "__main__":
    main()
