#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")"
rev=$(cat REVISION)
[[ $rev =~ ^[0-9a-f]{40}$ ]] || exit 1
base=/opt/weather-api
release=$base/$rev
backup=/root/weather-api-rollback-$rev
unit=/etc/systemd/system/weather-api.service
envfile=/etc/weather-api.env
[[ $EUID == 0 && $(hostname -s) == CT106 ]] || { echo "Run as root on CT106 only"; exit 1; }
rollback() {
    trap - ERR INT TERM
    [[ -f $backup/weather-api.service ]] || exit 1
    install -m 644 "$backup/weather-api.service" "$unit"
    systemctl daemon-reload
    systemctl restart weather-api.service
    sleep 3
    systemctl is-active weather-api.service
    echo "Original unit restored. Verify incoming measurements."
}
case "${1:-}" in
stage)
    sha256sum -c SHA256SUMS
    systemctl is-active weather-api.service
    test -f /root/weather-api/app.py
    test -f "$unit"
    test -z "$(systemctl show weather-api.service -p DropInPaths --value)"
    test ! -e "$base/current" && test ! -L "$base/current" || exit 1
    test ! -e "$envfile" || { echo "Existing environment file. Stop and review."; exit 1; }
    python3 -c 'import sys; assert sys.version_info >= (3,9), "Python 3.9+ required"'
    umask 077
    if [[ ! -d $backup ]]; then
        mkdir -m 700 "$backup"
        cp "$unit" /root/weather-api/app.py "$backup/"
        /root/weather-api/venv/bin/python3 -m pip freeze > "$backup/original-requirements.txt"
    fi
    cmp "$unit" "$backup/weather-api.service"
    cmp /root/weather-api/app.py "$backup/app.py"
    umask 022
    id weather-api >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin weather-api
    install -d -m 755 "$release"
    install -m 644 server/api/main.py "$release/"
    install -m 644 server/systemd/requirements-ct106.txt "$release/requirements.txt"
    python3 -m venv "$release/venv"
    "$release/venv/bin/python" -m pip install -r "$release/requirements.txt"
    "$release/venv/bin/python" -m pip check
    "$release/venv/bin/python" -m pip freeze > "$release/installed.txt"
    (cd "$release"; runuser -u weather-api -- ./venv/bin/python -c 'import main; print(main.app.title)')
    umask 077
    read -rsp "New shared InfluxDB read/write token for Nodal/weather (hidden): " token
    echo
    [[ $token =~ ^[a-zA-Z0-9_+=/-]+$ ]] || exit 1
    key=$(python3 -c 'import secrets;print(secrets.token_hex(32))')
    set -C
    printf 'INFLUX_URL=http://localhost:8086\nINFLUX_ORG=Nodal\nINFLUX_BUCKET=weather\nINFLUX_TOKEN=%s\nSTATION_API_KEY=%s\nALLOW_LEGACY_UPLOADS=1\n' "$token" "$key" > "$envfile"
    echo "Staged. Original API still running. No token validation until first write."
    ;;
activate)
    sha256sum -c SHA256SUMS
    cmp "$unit" "$backup/weather-api.service"
    cmp /root/weather-api/app.py "$backup/app.py"
    cmp server/api/main.py "$release/main.py"
    test -s "$envfile"
    test -x "$release/venv/bin/uvicorn"
    if [[ ! -L "$base/current" ]]; then ln -sT "$release" "$base/current"; fi
    test "$(readlink -f "$base/current")" = "$release"
    trap 'rollback; exit 1' ERR INT TERM
    install -m 644 server/systemd/weather-api.service "$unit"
    systemctl daemon-reload
    systemctl restart weather-api.service
    python3 - <<'PY'
import time, urllib.request, json
for _ in range(20):
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/health",timeout=2) as r:
            if json.load(r).get("status")=="ok": break
    except Exception:
        pass
    time.sleep(1)
else: raise SystemExit("Health check failed")
PY
    pid=$(systemctl show weather-api.service -p MainPID --value)
    [[ $pid != 0 ]]
    echo "Waiting up to five minutes for two natural POST successes."
    for i in {1..60}; do
        sleep 5
        logs=$(journalctl -b -u weather-api.service "_PID=$pid" --no-pager -o cat)
        count=$(grep -Ec 'POST /weather HTTP/[^ ]+" 200 ' <<< "$logs" || true)
        if ((count >= 2)); then
            trap - ERR INT TERM
            echo "Two successful writes. Confirm fresh readings in Grafana."
            exit 0
        fi
    done
    echo "Insufficient successful uploads. Restoring old service."
    rollback
    exit 1
    ;;
rollback) rollback ;;
*) echo "Usage: bash deploy.sh stage|activate|rollback"; exit 2 ;;
esac
