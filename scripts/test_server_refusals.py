"""A refused PUT still reads the body it was sent, so the client receives the refusal and not a reset connection.

Closing a socket that has unread received bytes makes the system reset the connection (always on Linux, by timing on
Windows), and the client then sees an aborted connection instead of the 403, 404 or 422 reply. Each case sends the headers,
waits, then sends a body of 1 MiB (accepted size) over a raw socket and reads the whole reply."""
import json, socket, sys, tempfile, threading, time, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R/"backend"))
import server

BODY = b'{"pad": "' + b"x" * (1024 * 1024 - 11) + b'"}'


class Refusals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.http = server.make_server(server.Store(Path(cls.tmp.name)/"editor.sqlite3"), 0)
        threading.Thread(target=cls.http.serve_forever, daemon=True).start()
        cls.port = cls.http.server_port

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown(); cls.http.server_close(); cls.tmp.cleanup()

    def put(self, path, headers):
        head = [f"PUT {path} HTTP/1.1", f"Host: 127.0.0.1:{self.port}", f"Content-Length: {len(BODY)}", *headers, "", ""]
        with socket.create_connection(("127.0.0.1", self.port), timeout=30) as s:
            s.sendall("\r\n".join(head).encode("ascii")); time.sleep(0.3)  # the server has the headers before the body arrives
            s.sendall(BODY)
            reply = b""
            while chunk := s.recv(65536): reply += chunk
        status, _, rest = reply.partition(b"\r\n")
        return int(status.split()[1]), json.loads(rest.partition(b"\r\n\r\n")[2])

    def test_a_foreign_origin_gets_its_refusal(self):
        code, body = self.put("/api/workspace", ["Origin: https://invalid.example", "X-Tyr-Editor: 1", "Content-Type: application/json"])
        self.assertEqual((code, body), (403, {"error": "Local editor request required"}))

    def test_a_missing_editor_header_gets_its_refusal(self):
        code, _ = self.put("/api/workspace", ["Content-Type: application/json"])
        self.assertEqual(code, 403)

    def test_an_unknown_path_gets_its_refusal(self):
        code, body = self.put("/api/no-such-route", ["X-Tyr-Editor: 1", "Content-Type: application/json"])
        self.assertEqual((code, body), (404, {"error": "Not found"}))

    def test_a_body_that_is_not_json_gets_its_refusal(self):
        code, body = self.put("/api/workspace", ["X-Tyr-Editor: 1", "Content-Type: text/plain"])
        self.assertEqual((code, body), (422, {"error": "JSON required"}))


if __name__ == "__main__": unittest.main()
