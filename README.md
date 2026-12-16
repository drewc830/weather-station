# Battery-powered ESP32 weather station

I built a wireless station to track temperature, humidity, and pressure in my garage. I assembled the electronics in a 3D-printed enclosure, wrote the ESP32 firmware, and built the data pipeline from the sensor to a self-hosted Grafana dashboard.

**22,146 readings over 16 days and 5 hours** · **62-second median interval**

| Inside the prototype | Assembled station |
|:---:|:---:|
| ![ESP32, sensor and wiring inside the printed enclosure](images/v1_open.jpg) | ![Assembled weather station with its enclosure closed](images/v1_closed.jpg) |

## From sensor to dashboard

The ESP32 wakes from deep sleep, reads a BME280 over I²C, samples the battery voltage, and posts six measurements over Wi-Fi. A Python API writes the readings to InfluxDB. Grafana queries the database for live charts, and I use pandas and Matplotlib to analyze longer runs.

| Design decision | Implementation |
| --- | --- |
| Limit time on Wi-Fi | The [C++ firmware](src/main.cpp) gives the connection 10 seconds to succeed, then sleeps between cycles. A failed connection costs a sample. |
| Track battery discharge | A single 18650 cell powers the board through an MT3608 boost converter. A voltage divider feeds the ESP32 ADC. I discard the first sample and average the next 20 before estimating charge from voltage. |
| Keep measurements consistent | The [FastAPI endpoint](server/api/main.py) validates readings and stores temperature in °F and pressure in hPa alongside humidity, signal strength, battery voltage, and estimated charge. |
| Package the electronics | The printed case houses the breadboard prototype. Both [enclosure revisions](hardware/enclosure) are available as STL files. |

## What the station recorded

In the [August 25–September 11, 2026 dataset](weather-analysis/weather-endurance.csv), the typical interval was two seconds longer than the 60-second sleep timer. Connecting to Wi-Fi, reading the sensors, and uploading the data take time on each wake cycle.

| Measured from the original timestamps | Result |
| --- | ---: |
| Median interval | 62.04 s |
| Longest gap | 1 h 11 min 21 s |
| Garage temperature | 87.3–105.5 °F |
| Relative humidity | 16.4–48.9% |
| Atmospheric pressure | 968.1–978.0 hPa |

![Battery voltage over the August and September recording period](weather-analysis/battery_voltage.png)

The voltage trace is more useful than the charge estimate near the end of the run. The firmware reports 0% at 3.2 V, but the station continued to send readings below that threshold. I would calibrate the estimate against a measured discharge curve before using it to predict remaining runtime.

![Garage temperature and calculated dew point over the same period](weather-analysis/temperature_dewpoint.png)

I calculated dew point from temperature and relative humidity, then resampled the data onto a one-minute grid to compare changes over one and three hours. The analysis interpolates up to five missing minutes per gap. The reading count and timing statistics above use the original observations.

[Pressure](weather-analysis/pressure.png) · [Humidity](weather-analysis/humidity.png) · [Three-hour pressure change](weather-analysis/pressure_change_3h.png) · [Three-hour dew point change](weather-analysis/dewpoint_change_3h.png)

## Reproduce the analysis

From the repository root, run these commands in a Python virtual environment. The included export works offline.

```sh
python -m pip install -r test/requirements.txt
python -m unittest discover -s test
cd weather-analysis
python pre-processing.py
python analyze_weather.py
python plot_weather.py
```

The scripts reshape the InfluxDB export, produce a daily summary, and regenerate six plots. The [tests](test) cover input validation, authentication, CSV formats, and the data sent to InfluxDB.

## Build the station

- **Hardware.** Connect the BME280 at address 0x77 with SDA on GPIO 4 and SCL on GPIO 5. The firmware reads the battery divider on GPIO 34.
- **Firmware.** Copy [the configuration template](include/secrets.example.h) to `include/secrets.h`, supply Wi-Fi credentials, the API URL and station key, and run `pio run` from the project root.
- **Server.** The [Docker Compose stack](server/docker-compose.yml) runs FastAPI, InfluxDB, and Grafana. Copy [the environment template](server/.env.example) to `server/.env` and supply local secrets. The station key must match the firmware. The API uses a separate InfluxDB token to write to the weather bucket.
