"""Runs the downloader against a stand-in for the image service. Needs no database."""
import contextlib
import http.server
import io
import pathlib
import tempfile
import threading
import unittest
from unittest import mock

from PIL import Image

import portraits


def jpeg(color, **options):
    out = io.BytesIO()
    Image.new("RGB", (512, 512), color).save(out, "JPEG", **options)
    return out.getvalue()


SILHOUETTE, FACE = jpeg("grey"), jpeg("red", progressive=True)


class Service(http.server.BaseHTTPRequestHandler):
    answers, asked = {}, []

    def do_GET(self):
        character = int(self.path.split("/")[2])
        self.asked.append(character)
        queue = self.answers.get(character, [(200, FACE)])
        status, body = queue.pop(0) if len(queue) > 1 else queue[0]
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


class PortraitTest(unittest.TestCase):
    def setUp(self):
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Service)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name) / "Character"
        for name, value in (("FOLDER", self.folder), ("SOURCE", f"http://127.0.0.1:{self.server.server_port}")):
            patch = mock.patch.object(portraits, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        sleep = mock.patch("portraits.time.sleep")
        sleep.start()
        self.addCleanup(sleep.stop)
        Service.answers, Service.asked = {1: [(200, SILHOUETTE)]}, []

    def run_tool(self, *arguments, agents=((3011000, "Rakonainen Antalen"),)):
        out = io.StringIO()
        with mock.patch("portraits.find_agents", return_value=list(agents)), contextlib.redirect_stdout(out):
            code = portraits.main(arguments)
        return code, out.getvalue()

    def files(self):
        return sorted(path.name for path in self.folder.iterdir())

    def test_saves_baseline_jpegs_of_the_exact_size(self):
        code, _ = self.run_tool("--all")
        self.assertEqual(code, 0)
        self.assertEqual(self.files(), ["3011000_50.jpg", "3011000_512.jpg"])
        for size in (50, 512):
            with Image.open(self.folder / f"3011000_{size}.jpg") as picture:
                self.assertEqual((picture.format, picture.mode, picture.size), ("JPEG", "RGB", (size, size)))
                self.assertNotIn("progressive", picture.info)

    def test_leaves_out_agents_without_a_portrait(self):
        Service.answers[3000001] = [(200, SILHOUETTE)]
        Service.answers[3000002] = [(404, b"")]
        code, out = self.run_tool("--all", agents=((3000001, "A"), (3000002, "B"), (3000003, "C")))
        self.assertEqual(code, 0)
        self.assertEqual(self.files(), ["3000003_50.jpg", "3000003_512.jpg"])
        self.assertIn("Saved 1, no portrait for 2, failed 0.", out)

    def test_second_run_downloads_nothing(self):
        self.run_tool("--all")
        Service.asked.clear()
        self.assertEqual(self.run_tool("--all")[0], 0)
        self.assertEqual(Service.asked, [])

    def test_tries_again_after_a_server_error(self):
        Service.answers[3011000] = [(503, b""), (429, b""), (200, FACE)]
        self.assertEqual(self.run_tool("--all")[0], 0)
        self.assertEqual(len(self.files()), 2)

    def test_does_not_save_something_that_is_not_a_picture(self):
        Service.answers[3011000] = [(200, b"<html>")]
        self.assertEqual(self.run_tool("--all")[0], 1)
        self.assertEqual(self.files(), [])

    def test_gives_up_when_the_service_is_down(self):
        agents = [(3000000 + number, "A") for number in range(20)]
        Service.answers.update({agent: [(500, b"")] for agent, _ in agents})
        code, out = self.run_tool("--all", agents=agents)
        self.assertEqual(code, 1)
        self.assertIn("Stopping", out)
        self.assertEqual(len(set(Service.asked)) - 1, portraits.GIVE_UP_AFTER)

    def test_remove_keeps_other_pictures(self):
        self.run_tool("--all")
        (self.folder / "90000000_512.jpg").write_bytes(FACE)
        self.assertEqual(self.run_tool("--all", "--remove")[0], 0)
        self.assertEqual(self.files(), ["90000000_512.jpg"])

    def test_unknown_station(self):
        self.assertEqual(self.run_tool("--station", "Nowhere", agents=())[0], 1)


if __name__ == "__main__":
    unittest.main()
