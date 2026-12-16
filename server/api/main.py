import os
from contextlib import asynccontextmanager
from secrets import compare_digest
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Request
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS
from starlette.concurrency import run_in_threadpool
from pydantic import AliasChoices, BaseModel, ConfigDict, Field


@asynccontextmanager
async def lifespan(app: FastAPI):
    key = os.environ["STATION_API_KEY"].encode()
    token = os.environ["INFLUX_TOKEN"]
    if not key or not token:
        raise RuntimeError("Station key and InfluxDB token are required")
    app.state.key = key
    app.state.allow_legacy = os.getenv("ALLOW_LEGACY_UPLOADS") == "1"
    app.state.bucket = os.environ["INFLUX_BUCKET"]
    app.state.org = os.environ["INFLUX_ORG"]
    with InfluxDBClient(
        url=os.environ["INFLUX_URL"], token=token, org=app.state.org
    ) as client:
        with client.write_api(write_options=SYNCHRONOUS) as writer:
            app.state.writer = writer
            yield


app = FastAPI(lifespan=lifespan)


class WeatherReading(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid", strict=True)

    temperature_f: float = Field(
        ge=-40, le=185, validation_alias=AliasChoices("temperature_f", "temperature")
    )
    humidity: float = Field(ge=0, le=100)
    pressure_hpa: float = Field(
        ge=300, le=1100, validation_alias=AliasChoices("pressure_hpa", "pressure")
    )
    rssi: int = Field(ge=-127, le=0)
    battery_voltage: float = Field(gt=0, le=5)
    battery_percent: float = Field(ge=0, le=100)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/weather")
async def receive_weather(
    request: Request, reading: WeatherReading, x_api_key: Optional[str] = Header(default=None)
):
    state = request.app.state
    if x_api_key is None and state.allow_legacy:
        payload = await request.json()
        if "temperature" not in payload or "pressure" not in payload:
            raise HTTPException(status_code=401, detail="Station key required")
    elif not compare_digest((x_api_key or "").encode(), state.key):
        raise HTTPException(status_code=401, detail="Invalid station key")

    point = Point("weather").tag("device", "esp32-garage")
    for name, value in reading.model_dump().items():
        point.field(name, value)

    await run_in_threadpool(
        state.writer.write, bucket=state.bucket, org=state.org, record=point
    )
    return {"status": "ok"}
