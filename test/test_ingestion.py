"""Exercise the real InfluxDB client against a loopback recorder."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import sys
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server/api"))
import main


class Recorder(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.writes.append((self.path, body))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


class IngestionTests(unittest.TestCase):
    def test_wire_format(self):
        server = HTTPServer(("127.0.0.1", 0), Recorder)
        server.writes = []
        self.addCleanup(server.server_close)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        env = dict(INFLUX_URL=f"http://127.0.0.1:{server.server_port}",
                   INFLUX_TOKEN="test", INFLUX_ORG="Nodal", INFLUX_BUCKET="weather",
                   STATION_API_KEY="test", ALLOW_LEGACY_UPLOADS="1")
        data = dict(temperature=72.5, pressure=1000, humidity=45, rssi=-65,
                    battery_voltage=4, battery_percent=80)
        with patch.dict(os.environ, env), TestClient(main.app) as client:
            self.assertEqual(client.post("/weather", json=data).status_code, 200)
        self.assertEqual(len(server.writes), 1)
        path, body = server.writes[0]
        url = urlsplit(path)
        self.assertEqual(url.path, "/api/v2/write")
        self.assertEqual(parse_qs(url.query)["org"], ["Nodal"])
        self.assertEqual(parse_qs(url.query)["bucket"], ["weather"])
        self.assertEqual(body, b"weather,device=esp32-garage battery_percent=80,"
                               b"battery_voltage=4,humidity=45,pressure_hpa=1000,"
                               b"rssi=-65i,temperature_f=72.5")
