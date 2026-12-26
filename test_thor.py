import io
import json
from pathlib import Path
import struct
import tarfile
import tempfile
import unittest
import zlib

import thor


def sample(data=True):
    raw = io.BytesIO()
    with tarfile.open(mode="w", fileobj=raw) as tar:
        if data:
            item = tarfile.TarInfo("apps/example/f/test")
            item.size = 3
            tar.addfile(item, io.BytesIO(b"abc"))
    return b"ANDROID BACKUP\n2\n1\nnone\n" + zlib.compress(raw.getvalue())


class FakeUSB:
    def __init__(self, reply):
        self.reply = io.BytesIO(reply)

    def makefile(self, mode):
        return self.reply

    def sendall(self, data):
        self.request = data


class BackupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()

    def test_valid(self):
        p = self.folder / "sample.ab"
        p.write_bytes(sample())
        self.assertEqual(thor.check_archive(p), {"example"})

    def test_failed(self):
        p = self.folder / "sample.ab"
        for data in (
            b"",
            sample(False),
            sample()[:-4],
            sample().replace(b"none", b"AES-256"),
        ):
            with self.subTest(data=data[:30]):
                p.write_bytes(data)
                with self.assertRaises((ValueError, tarfile.ReadError)):
                    thor.check_archive(p)

    def test_windows_names(self):
        used = set()
        for raw, expected in [
            ("file?", "file_"),
            ("File*", "_File_"),
            ("CON.txt", "_CON.txt"),
            ("..", "_"),
        ]:
            self.assertEqual(thor.safe_name(raw, used), expected)

    def test_short_usb(self):
        with self.assertRaises(EOFError):
            thor.exact(io.BytesIO(b"abc"), 4)

    def test_sync(self):
        frame = (
            struct.pack("<4sI", b"DATA", 3) + b"abc" + struct.pack("<4sI", b"DONE", 0)
        )
        sock = FakeUSB(frame)
        p = self.folder / "x"
        value = thor.Sync(sock).receive("/x", p, 3, 0, self.folder / "part")
        self.assertEqual(p.read_bytes(), b"abc")
        self.assertEqual(value, thor.digest(p))
        self.assertEqual(sock.request, b"RECV\x02\x00\x00\x00/x")

    def test_verification(self):
        p = self.folder / "x"
        p.write_bytes(b"abc")
        (self.folder / "Metadata").mkdir()
        (self.folder / "Metadata/inventory.json").write_text(
            json.dumps([["/x", "x", 3, 0]]), encoding="utf-8"
        )
        (self.folder / "SHA256SUMS.txt").write_text(
            thor.digest(p) + "  x\n", encoding="utf-8"
        )
        thor.verify(self.folder)
        p.write_bytes(b"xyz")
        with self.assertRaises(ValueError):
            thor.verify(self.folder)
