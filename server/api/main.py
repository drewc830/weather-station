import os
from secrets import compare_digest

from fastapi import Depends, FastAPI, Header, HTTPException
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

app = FastAPI()
api_key = os.environ["STATION_API_KEY"].encode()
if not api_key:
    raise RuntimeError("STATION_API_KEY is required")


def authenticate(x_api_key: str = Header(default="")):
    if not compare_digest(x_api_key.encode(), api_key):
        raise HTTPException(status_code=401, detail="Invalid station key")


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


@app.post("/weather", dependencies=[Depends(authenticate)])
def receive_weather(reading: WeatherReading):
    point = Point("weather")
    for name, value in reading.model_dump().items():
        point.field(name, value)

    with InfluxDBClient(
        url=os.environ["INFLUX_URL"],
        token=os.environ["INFLUX_TOKEN"],
        org=os.environ["INFLUX_ORG"],
    ) as client:
        writer = client.write_api(write_options=SYNCHRONOUS)
        writer.write(bucket=os.environ["INFLUX_BUCKET"], record=point)
    return {"status": "ok"}
