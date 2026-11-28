import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

from git_pulse.server import discover_repos, make_server

from fixture_repo import build


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        root = Path(cls._tmp.name)
        cls.repo = build(root / "projects" / "alpha")
        (root / "projects" / "not-a-repo").mkdir()
        (root / "projects" / "node_modules" / "pkg" / ".git").mkdir(parents=True)  # skipped dir
        cls.root = root
        cls.srv = make_server([root], port=0, quiet=True)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls._tmp.cleanup()

    def get(self, path, host=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        conn.request("GET", path, headers={"Host": host or f"127.0.0.1:{self.port}"})
        resp = conn.getresponse()
        body = resp.read().decode("utf-8")
        conn.close()
        return resp.status, resp.getheader("Content-Type"), body

    def test_discovery_finds_nested_repo_and_skips_vendor_dirs(self):
        found = discover_repos([self.root])
        self.assertEqual([p.name for p in found], ["alpha"])

    def test_index_page(self):
        status, ctype, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn("/api/repos", body)

    def test_api_repos(self):
        status, ctype, body = self.get("/api/repos")
        self.assertEqual(status, 200)
        self.assertIn("application/json", ctype)
        repos = json.loads(body)["repos"]
        self.assertEqual(len(repos), 1)
        self.assertEqual(repos[0]["name"], "alpha")
        self.assertEqual(repos[0]["commits"], 9)            # merge commit not counted
        self.assertEqual(repos[0]["last_commit"], "2024-03-06")

    def test_report_matches_cli_numbers(self):
        q = urlencode({"repo": str(self.repo), "exclude": "package-lock.json", "half_life": "1e9"})
        status, _, body = self.get(f"/report?{q}")
        self.assertEqual(status, 200)
        self.assertIn("All repositories", body)            # served nav bar present
        data = json.loads(body.split('<script id="report-data" type="application/json">')[1].split("</script>")[0])
        self.assertEqual(data["bus_factor"]["value"], 2)
        self.assertEqual(data["overview"]["lines_tracked"], 155)

    def test_report_errors(self):
        status, _, body = self.get("/report")
        self.assertEqual(status, 400)
        self.assertIn("Missing", body)
        status, _, body = self.get("/report?" + urlencode({"repo": str(self.root / "projects" / "not-a-repo")}))
        self.assertEqual(status, 400)
        self.assertIn("Not a git repository", body)
        status, _, _ = self.get("/report?" + urlencode({"repo": str(self.repo), "half_life": "abc"}))
        self.assertEqual(status, 400)
        status, _, _ = self.get("/report?" + urlencode({"repo": str(self.repo), "ownership": "x"}))
        self.assertEqual(status, 400)

    def test_error_page_escapes_html(self):
        status, _, body = self.get("/report?" + urlencode({"repo": "<script>alert(1)</script>"}))
        self.assertEqual(status, 400)
        self.assertNotIn("<script>alert(1)</script>", body)

    def test_rejects_foreign_host_header(self):
        status, _, _ = self.get("/api/repos", host="evil.example:80")
        self.assertEqual(status, 403)
        status, _, _ = self.get("/", host=f"localhost:{self.port}")
        self.assertEqual(status, 200)

    def test_unknown_route(self):
        status, _, _ = self.get("/nope")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
