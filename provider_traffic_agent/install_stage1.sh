#!/usr/bin/env bash
# Stage 1 only: no existing app, VPS, network, Docker, SMS, or database modifications.
set -euo pipefail
[[ $(id -u) == 0 ]] || { echo ROOT_REQUIRED; exit 2; }
SRC="$(cd "$(dirname "$0")" && pwd)"
APP=/opt/hesab-provider-traffic-agent
HOME_DIR=/var/lib/hesab-provider-traffic-agent
ACCOUNT=hesab-provider
if ! id "$ACCOUNT" >/dev/null 2>&1; then
  useradd --system --create-home --home-dir "$HOME_DIR" --shell /usr/sbin/nologin "$ACCOUNT"
fi
[[ "$(getent passwd "$ACCOUNT" | cut -d: -f6)" == "$HOME_DIR" ]] || { echo UNEXPECTED_ACCOUNT_HOME; exit 3; }
install -d -o "$ACCOUNT" -g "$(id -gn "$ACCOUNT")" -m 0700 "$HOME_DIR"
install -d -m 0755 "$APP"
install -m 0644 "$SRC/agent.py" "$SRC/requirements.txt" "$APP/"
python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install -r "$APP/requirements.txt"
if [[ "${1:-}" == "--system-browser" ]]; then
  echo 'Using existing system browser; skipping browser CDN download.'
elif [[ -n "${1:-}" ]]; then
  echo 'Usage: install_stage1.sh [--system-browser]'; exit 2
else
  runuser -u "$ACCOUNT" -- env HOME="$HOME_DIR" "$APP/venv/bin/playwright" install chromium
fi
runuser -u "$ACCOUNT" -- env HOME="$HOME_DIR" "$APP/venv/bin/python" "$APP/agent.py" browser-probe
cat > /usr/local/sbin/hesab-provider-traffic <<'WRAPPER'
#!/usr/bin/env bash
set -euo pipefail
exec runuser -u hesab-provider -- env HOME=/var/lib/hesab-provider-traffic-agent HESAB_PROVIDER_AGENT_DIR=/var/lib/hesab-provider-traffic-agent/state /opt/hesab-provider-traffic-agent/venv/bin/python /opt/hesab-provider-traffic-agent/agent.py "$@"
WRAPPER
chmod 0755 /usr/local/sbin/hesab-provider-traffic
install -m 0644 "$SRC/hesab-provider-traffic.service" "$SRC/hesab-provider-traffic.timer" /etc/systemd/system/
systemctl daemon-reload
echo 'STAGE1_INSTALLED=YES (timer NOT enabled, existing services untouched)'
echo 'Run setup, then check. Do not share credentials or browser state.'
