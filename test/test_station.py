import os
from pathlib import Path
import runpy
import sys
import unittest
from io import StringIO
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server/api"))
with patch.dict(os.environ, STATION_API_KEY="test"):
    import main

clean = runpy.run_path(str(ROOT / "weather-analysis/pre-processing.py"))["clean"]
DATA = dict(temperature_f=72.5, pressure_hpa=1000, humidity=45, rssi=-65,
            battery_voltage=4, battery_percent=80)


@patch.dict(os.environ, INFLUX_URL="test", INFLUX_TOKEN="test", INFLUX_ORG="test",
            INFLUX_BUCKET="test")
class StationTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app, headers={"X-API-Key": "test"})
        mock = patch.object(main, "InfluxDBClient")
        self.writer = mock.start().return_value.__enter__.return_value.write_api.return_value
        self.addCleanup(mock.stop)

    def test_rejections(self):
        response = self.client.post("/weather", json=DATA, headers={"X-API-Key": "wrong"})
        self.assertEqual(response.status_code, 401)
        for key, value in [("humidity", 150), ("battery_percent", -1), ("pressure_hpa", 0)]:
            response = self.client.post("/weather", json={**DATA, key: value})
            self.assertEqual(response.status_code, 422)
        self.writer.write.assert_not_called()

    def test_upload(self):
        legacy = DATA.copy()
        legacy["temperature"] = legacy.pop("temperature_f")
        legacy["pressure"] = legacy.pop("pressure_hpa")
        for payload in (legacy, DATA):
            self.assertEqual(self.client.post("/weather", json=payload).status_code, 200)
            point = self.writer.write.call_args.kwargs["record"]
            for field in DATA:
                self.assertIn(field + "=", point.to_line_protocol())

    def test_exports(self):
        stamp = "2026-08-01T00:00:00Z"
        wide = "_time," + ",".join(DATA) + "\n" + stamp + "," + ",".join(map(str, DATA.values()))
        long = "_time,_field,_value\n" + "".join(
            f"{stamp},{k},{v}\n" for k, v in DATA.items()
        )
        for csv in (wide, long):
            for export in (csv, csv.replace("temperature_f", "temperature").replace("pressure_hpa", "pressure")):
                self.assertEqual(clean(StringIO(export)).iloc[0].to_dict(), DATA)
