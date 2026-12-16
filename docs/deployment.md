# Deploying to CT106

These steps describe a future supervised cutover. They have only been tested locally at the API level. Keep the existing InfluxDB and Grafana containers running. Do not launch the portable Compose stack alongside them.

## Prepare and preserve rollback

1. Back up CT106 and both data stores. Save the active unit, API directory and installed dependency versions privately. Test recovery in isolation. Keep secrets out of Git. Check that Docker, Python 3.9+ with venv, and systemd are available.
2. Replace the exposed InfluxDB token promptly. Create a token limited to reads and writes on Nodal/weather for the shared exporter and API, migrate the existing service to the replacement and verify a fresh reading before revoking the exposed token. Ensure the rollback copy also uses a valid replacement. Check other token consumers before revocation.
3. From a clean checkout run the tests described in README.md. Record git rev-parse HEAD. Transfer only server/api and server/systemd from that commit into a new staging directory on CT106. Keep the old /root/weather-api installation intact.

## Stage on the guest

From the staging directory containing api/ and systemd/, as root, set REV to the actual commit hash. Use a new release directory for every build.

```sh
set -eu
: "${REV:?Set REV to the reviewed commit hash}"
id weather-api >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin weather-api
release="/opt/weather-api/$REV"
install -d -m 755 /opt/weather-api
mkdir -m 755 "$release"
install -m 644 api/main.py "$release/"
install -m 644 systemd/requirements-ct106.txt "$release/requirements.txt"
python3 -m venv "$release/venv"
"$release/venv/bin/python" -m pip install -r "$release/requirements.txt"
"$release/venv/bin/python" -m pip freeze > "$release/installed.txt"
test -e /etc/weather-api.env || install -m 600 systemd/weather-api.env.example /etc/weather-api.env
```

Edit /etc/weather-api.env privately. Set INFLUX_TOKEN and a separate random STATION_API_KEY. Use the exact organization name Nodal. The service reads this root-owned file through systemd. Keep port 8000 private. HTTP transmits the key in clear text.

## Choose the migration order

Prefer flashing the updated firmware with the matching key first. It still sends temperature and pressure, which the observed API accepts. Confirm readings before switching the API. Leave ALLOW_LEGACY_UPLOADS=0.

If the original firmware must stay online, temporarily set ALLOW_LEGACY_UPLOADS=1 on a trusted isolated network. Anyone with network access can submit an unsigned old-format payload in this mode. Incorrect keys are rejected. After upgrading the station, set the value back to 0, restart the service and verify another reading.

## Cut over

Save the previous unit and any current symlink target before each release. Use a maintenance window because restarts can lose samples. The following assumes the same shell and staging directory as above.

```sh
backup="/root/weather-api-rollback-$REV"
mkdir -m 700 "$backup"
cp -a /etc/systemd/system/weather-api.service "$backup/"
if test -L /opt/weather-api/current; then readlink -f /opt/weather-api/current > "$backup/target"; fi
ln -sfnT "$release" /opt/weather-api/current
install -m 644 systemd/weather-api.service /etc/systemd/system/weather-api.service
systemctl daemon-reload
systemctl enable weather-api.service
systemctl restart weather-api.service
systemctl status weather-api.service --no-pager
```

Follow [maintenance checks](maintenance.md). Record the deployed revision and time only after confirming fresh data. The repository tag is a historical reference, not evidence that a release has been deployed.
