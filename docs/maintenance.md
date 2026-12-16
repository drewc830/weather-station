# Operations and recovery

## Verify an update

On CT106, check the service and the last five minutes of requests.

```sh
systemctl is-active weather-api.service
journalctl -u weather-api.service --since "5 minutes ago" --no-pager -l
curl -fsS http://127.0.0.1:8000/health
docker ps
```

Only the integrated API has /health. Wait for at least two natural uploads. Check HTTP 200 responses and advancing timestamps for device=esp32-garage in the weather bucket. Confirm the Grafana panels also advance. Avoid synthetic samples in production.

- 401 indicates a key or migration-mode mismatch.
- 422 indicates invalid fields or ranges.
- For 5xx responses check InfluxDB availability, token permissions, organization case and bucket name. Docker starting does not guarantee database readiness.
- For gaps check station power and Wi-Fi along with service logs. The firmware has no durable offline queue.

## Roll back

Use the exact backup directory created during cutover. Preserve the matching environment and valid token. If returning to the original installation, verify /root/weather-api is intact and its token remains valid. The original API accepts the current firmware field names.

```sh
set -eu
: "${backup:?Set backup to the saved rollback directory}"
test -f "$backup/weather-api.service"
if test -s "$backup/target"; then
    target=$(cat "$backup/target")
    test -x "$target/venv/bin/uvicorn"
    ln -sfnT "$target" /opt/weather-api/current
fi
cp -a "$backup/weather-api.service" /etc/systemd/system/weather-api.service
systemctl daemon-reload
systemctl restart weather-api.service
systemctl status weather-api.service --no-pager
```

Check fresh measurements again. A code rollback does not require restoring database volumes.

## Rebuild after guest loss

Keep periodic off-host guest backups, InfluxDB backups, Grafana configuration and dashboards, actual Docker definitions, image versions, volume mappings and secrets in protected storage. Test restores on a separate network. Restore the guest or recreate its network and Docker services using those backups, then restore storage, check the Nodal organization and weather bucket, restore dashboard access and deploy the recorded API revision. Confirm the station URL still resolves to the guest before reconnecting it. The portable Compose file alone cannot recover production data.
