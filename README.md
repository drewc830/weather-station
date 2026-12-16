# Weather Station

This project is a battery-powered environmental monitoring system built around an ESP32 and BME280 sensor. It measures temperature, relative humidity, atmospheric pressure, Wi-Fi signal strength, and battery state, then transmits the measurements over Wi-Fi to a self-hosted server for storage and visualization.

The project was designed as a modular sensor platform rather than a single-purpose weather station. The ESP32 firmware handles sensor acquisition, battery monitoring, network communication, and power management, while a separate server stack receives and stores the measurements and provides historical visualization.
## Prototype

### Closed enclosure

![Closed weather station prototype](images/v1_closed.jpg)

### Open enclosure

![Weather station internal components](images/v1_open.jpg)


## System Architecture

```text
BME280 â”€â”€I2Câ”€â”€â–º ESP32 â”€â”€Wi-Fi / HTTPâ”€â”€â–º FastAPI â”€â”€â–º InfluxDB â”€â”€â–º Grafana
                   â–²
                   â”‚
            Battery Monitoring
```

## Hardware

The current weather station uses:

* ESP32 development board
* BME280 temperature, humidity, and pressure sensor
* 18650 lithium-ion battery
* MT3608 boost converter
* Resistor voltage divider for battery monitoring
* 3D-printed enclosure

The BME280 communicates with the ESP32 over I2C.

## Data Collected

The ESP32 currently sends:

* Temperature
* Relative humidity
* Atmospheric pressure
* Wi-Fi RSSI
* Battery voltage
* Estimated battery percentage

## Firmware

The current firmware is located in:

```text
src/main.cpp
```

The firmware follows a simple measurement cycle:

1. Wake from deep sleep.
2. Initialize the sensor hardware.
3. Connect to Wi-Fi.
4. Collect environmental and battery data.
5. Send the data to the server using HTTP and JSON.
6. Return to deep sleep.

The firmware is built and uploaded using PlatformIO.

To build the firmware:

```bash
pio run
```

To upload it to the ESP32:

```bash
pio run -t upload
```

To open the serial monitor:

```bash
pio device monitor
```

## Power Management

The weather station is powered by a single 18650 lithium-ion cell. The battery voltage is boosted by an MT3608 boost converter, which provides the regulated supply used by the weather station electronics.

Because continuous operation of the ESP32 and Wi-Fi radio would result in unnecessarily high power consumption, the firmware uses the ESP32's deep-sleep mode between measurements.

During each measurement cycle, the ESP32 wakes, initializes the BME280, connects to Wi-Fi, collects sensor and battery measurements, transmits the resulting JSON payload to the server, and returns to deep sleep. The current firmware performs this cycle approximately once per minute.

### Battery Voltage Measurement

Battery voltage is monitored through an ESP32 ADC input. A resistor voltage divider scales the battery voltage before it reaches the ADC.

The firmware reads the ADC multiple times and averages the samples to reduce measurement noise. The measured ADC voltage is then converted back to the estimated battery-terminal voltage using the voltage-divider ratio.

### Battery State-of-Charge Estimation

Lithium-ion battery voltage does not vary linearly with remaining capacity. For this reason, battery percentage is not calculated using a simple linear relationship between maximum and minimum cell voltage.

Instead, the firmware uses a piecewise approximation of the lithium-ion discharge curve to estimate state of charge from the measured battery voltage. This provides a more useful estimate than a linear voltage-to-percentage conversion, although it remains an approximation rather than a direct measurement of remaining capacity.

## Server Side

Sensor data is sent as JSON to a server endpoint.

The server stack is based on:

* FastAPI
* InfluxDB
* Grafana

FastAPI receives HTTP POST requests from the ESP32 and writes the measurements to InfluxDB. Grafana queries the stored time-series data and provides visualization of the measurements over time.

## CT106 production installation

Read the [architecture and baseline](docs/architecture.md), [deployment guide](docs/deployment.md) and [maintenance and rollback guide](docs/maintenance.md). The guest runs the API under systemd alongside two Docker containers. Use the following Compose instructions only for a separate portable installation.

## Portable configuration

1. Copy `server/.env.example` to `server/.env`. Use distinct, randomly generated hex secrets. For a fresh installation start InfluxDB and Grafana first with `docker compose up -d influxdb grafana` from `server/`. Give INFLUX_TOKEN a temporary nonempty placeholder for this step. Create a write-only token for the weather bucket in InfluxDB, replace INFLUX_TOKEN, then run `docker compose up -d --build`.
2. Existing volumes retain their credentials. Rotate any previously committed credentials in the services themselves and update the environment file. Keep the old database volume. Update Grafana queries for temperature_f and pressure_hpa, including historical temperature and pressure where needed.
3. Copy `include/secrets.example.h` to `include/secrets.h`. Set Wi-Fi, the /weather URL and the same STATION_API_KEY as the API. Build with `pio run`. The firmware retains the original field names and sends X-API-Key. See the CT106 guide for staged migration.
4. Keep ports on a trusted private network. HTTP carries the key in cleartext. Use a TLS gateway for untrusted networks. For the Linux demo hotspot set HOTSPOT_PASSWORD before creating the profile. Update existing NetworkManager profiles separately.

## Export station readings on Windows

Run powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\tools\Export-Weather.ps1 from the checkout. Enter the trusted server LAN IPv4 address and token when prompted. First run exports the available garage history. Later runs start at the previous successful cutoff. Use -Days 7 or -Start and -End with ISO dates for independent exports. CSV files and the position marker are in Documents/Weather Exports. Use -ResetToken after rotation. The shared token is stored using Windows PowerShell credential encryption for the current account under LocalAppData/WeatherStation. Use only on a trusted LAN because the InfluxDB URL uses HTTP.

## Verification and analysis

Install `python -m pip install -r test/requirements.txt` in a virtual environment and run `python -m unittest discover -s test` from the repository root. Tests use mock writes and a local HTTP recorder. No live database is required.

From a separate output directory, run the following scripts by path in order. They overwrite results in the current directory.

1. `pre-processing.py path/to/export.csv` accepts long or wide single-device InfluxDB data.
2. `analyze_weather.py` calculates minute values and UTC daily summaries.
3. `plot_weather.py` produces six PNG charts.

## Repository Structure

```text
weather-station/
â”œâ”€â”€ src/
â”‚   â””â”€â”€ main.cpp
â”œâ”€â”€ include/
â”œâ”€â”€ lib/
â”œâ”€â”€ test/
â”œâ”€â”€ hardware/
â”‚   â””â”€â”€ enclosure/
â”œâ”€â”€ images/
â”œâ”€â”€ docs/
â”œâ”€â”€ older versions/
â”œâ”€â”€ platformio.ini
â”œâ”€â”€ .gitignore
â””â”€â”€ README.md
```

### `src/`

Contains the current ESP32 firmware.

### `hardware/`

Contains physical design files associated with the weather station, including STL files for the 3D-printed enclosure.

### `older versions/`

Contains firmware and test programs created before the project was placed under Git version control. These files are preserved to show earlier stages of development.

Future revisions are tracked through Git commits instead of additional manually numbered versions.

### `docs/`

Contains deployment, architecture and recovery guides.

## Current Status

The weather station is operational and has been tested over multi-day periods.

The current development branch has not been deployed to CT106.

Further work may include improvements to battery state-of-charge estimation, hardware packaging, documentation, and expansion of the modular sensor platform.
