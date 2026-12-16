"""CT106 reconstruction. The embedded token has been replaced with an environment lookup."""
import os
from fastapi import FastAPI
from pydantic import BaseModel
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

INFLUX_URL = "http://localhost:8086"
INFLUX_TOKEN = os.environ["INFLUX_TOKEN"]
INFLUX_ORG = "Nodal"
INFLUX_BUCKET = "weather"

app = FastAPI()
client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
write_api = client.write_api(write_options=SYNCHRONOUS)


class WeatherReading(BaseModel):
    temperature: float
    humidity: float
    pressure: float
    rssi: int
    battery_voltage: float
    battery_percent: float


@app.post("/weather")
def write_weather(reading: WeatherReading):
    point = (
        Point("weather")
        .tag("device", "esp32-garage")
        .field("temperature_f", reading.temperature)
        .field("humidity", reading.humidity)
        .field("pressure_hpa", reading.pressure)
        .field("rssi", reading.rssi)
        .field("battery_voltage", reading.battery_voltage)
        .field("battery_percent", reading.battery_percent)
    )
    write_api.write(bucket=INFLUX_BUCKET, org=INFLUX_ORG, record=point)
    return {"status": "ok"}
