# CT106 architecture

Observed December 16, 2026 from the supplied service, process and Docker output.

| Layer | Observed setup |
| --- | --- |
| Station | ESP32 uploads roughly once per minute |
| API | systemd weather-api.service runs Uvicorn app:app from /root/weather-api on TCP 8000 |
| Storage | weather-influxdb container exposes port 8086 on the guest |
| Dashboard | weather-grafana container exposes port 3000 |

POST /weather accepts temperature (F), pressure (hPa), humidity (%), rssi (dBm), battery_voltage (V) and battery_percent (%). The API writes temperature_f and pressure_hpa and keeps the other field names. InfluxDB assigns the timestamp. The measurement is weather, the tag is device=esp32-garage, the organization is Nodal and the bucket is weather. Grafana reads InfluxDB directly. This setup assumes one device.

## What Git captures

The annotated tag ct106-baseline-2026-12-16 reconstructs server/api/app.py and server/systemd/weather-api.service from the supplied text. The token comes from INFLUX_TOKEN. The original unit does not provide that variable. The tag records behavior for comparison and is not a ready-to-run backup. Other files at that tag belong to the development tree.

The current branch uses server/api/main.py for both the service and the portable Docker stack. It reuses one synchronous writer per worker, accepts both payload naming conventions and validates ranges. GET /health reports process liveness only. Storage failures propagate as errors.

The original Docker volume mappings, dashboards, dependency versions, network configuration and flashed binary have not been captured. Keep independent backups. The portable Compose stack uses different container names and defaults to lowercase nodal for existing installations. Set INFLUX_ORG=Nodal for a fresh CT106-style organization.
