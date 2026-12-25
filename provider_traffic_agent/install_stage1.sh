#!/usr/bin/env bash
# Stage 1 only: no existing app, VPS, network, Docker, SMS, or database modifications.
set -euo pipefail
[[ $(id -u) == 0 ]] || { echo ROOT_REQUIRED; exit 2; }
SRC="$(cd "$(dirname "$0")" && pwd)"
APP=/opt/hesab-provider-traffic-agent
STATE_BASE=/var/lib/hesab-provider-traffic-agent
HOME_DIR=$STATE_BASE
ACCOUNT=hesab-provider
if [[ "${1:-}" == --snap ]]; then
  HOME_DIR=/home/hesab-provider
  [[ -x /snap/bin/chromium ]] || { echo SNAP_CHROMIUM_REQUIRED; exit 3; }
fi
if ! id "$ACCOUNT" >/dev/null 2>&1; then
  useradd --system --create-home --home-dir "$HOME_DIR" --shell /usr/sbin/nologin "$ACCOUNT"
fi
AGENT_UID=$(id -u "$ACCOUNT")
[[ "$AGENT_UID" != 0 && "$(getent passwd "$ACCOUNT" | cut -d: -f7)" == /usr/sbin/nologin ]] || exit 3
for dir in "$HOME_DIR" "$STATE_BASE"; do
  [[ ! -L "$dir" && ( ! -e "$dir" || ( -d "$dir" && "$(stat -c %u "$dir")" == "$AGENT_UID" ) ) ]] || { echo UNSAFE_DIRECTORY; exit 3; }
done
EXTRA=()
if [[ "${1:-}" == --snap ]]; then
  old=$(getent passwd "$ACCOUNT" | cut -d: -f6)
  [[ "$old" == "$STATE_BASE" || "$old" == "$HOME_DIR" ]] || exit 3
  install -d -o "$ACCOUNT" -g "$(id -gn "$ACCOUNT")" -m 0700 "$HOME_DIR" "$STATE_BASE"
  if [[ "$old" != "$HOME_DIR" ]]; then
    usermod -d "$HOME_DIR" "$ACCOUNT"
  fi
  loginctl enable-linger "$ACCOUNT"
  systemctl start "user@$AGENT_UID.service"
  runtime=/run/user/$AGENT_UID
  [[ -S "$runtime/bus" ]] || { echo USER_BUS_MISSING; exit 3; }
  EXTRA=("XDG_RUNTIME_DIR=$runtime" "DBUS_SESSION_BUS_ADDRESS=unix:path=$runtime/bus")
  runuser -u "$ACCOUNT" -- env HOME="$HOME_DIR" "${EXTRA[@]}" /snap/bin/chromium --version
fi
[[ "$(getent passwd "$ACCOUNT" | cut -d: -f6)" == "$HOME_DIR" ]] || { echo UNEXPECTED_ACCOUNT_HOME; exit 3; }
install -d -o "$ACCOUNT" -g "$(id -gn "$ACCOUNT")" -m 0700 "$HOME_DIR"
install -d -m 0755 "$APP"
install -m 0644 "$SRC/agent.py" "$SRC/requirements.txt" "$APP/"
python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install -r "$APP/requirements.txt"
if [[ "${1:-}" == "--system-browser" || "${1:-}" == --snap ]]; then
  echo 'Using existing system browser; skipping browser CDN download.'
elif [[ -n "${1:-}" ]]; then
  echo 'Usage: install_stage1.sh [--system-browser|--snap]'; exit 2
else
  runuser -u "$ACCOUNT" -- env HOME="$HOME_DIR" "$APP/venv/bin/playwright" install chromium
fi
runuser -u "$ACCOUNT" -- env HOME="$HOME_DIR" "${EXTRA[@]}" "$APP/venv/bin/python" "$APP/agent.py" browser-probe
cat > /usr/local/sbin/hesab-provider-traffic <<'WRAPPER'
#!/usr/bin/env bash
set -euo pipefail
home=$(getent passwd hesab-provider | cut -d: -f6)
extra=()
if [[ "$home" == /home/hesab-provider ]]; then
  runtime=/run/user/$(id -u hesab-provider)
  extra=("XDG_RUNTIME_DIR=$runtime" "DBUS_SESSION_BUS_ADDRESS=unix:path=$runtime/bus")
fi
exec runuser -u hesab-provider -- env HOME="$home" "${extra[@]}" HESAB_PROVIDER_AGENT_DIR=/var/lib/hesab-provider-traffic-agent/state /opt/hesab-provider-traffic-agent/venv/bin/python /opt/hesab-provider-traffic-agent/agent.py "$@"
WRAPPER
chmod 0755 /usr/local/sbin/hesab-provider-traffic
install -m 0644 "$SRC/hesab-provider-traffic.service" "$SRC/hesab-provider-traffic.timer" /etc/systemd/system/
if [[ "${1:-}" == --snap ]]; then
  sed -i -e "s|^Environment=HOME=.*|Environment=HOME=$HOME_DIR\nEnvironment=XDG_RUNTIME_DIR=$runtime\nEnvironment=DBUS_SESSION_BUS_ADDRESS=unix:path=$runtime/bus|" \
    -e "s/^After=network-online.target$/After=network-online.target user@$AGENT_UID.service\nRequires=user@$AGENT_UID.service/" /etc/systemd/system/hesab-provider-traffic.service
fi
systemctl daemon-reload
echo 'STAGE1_INSTALLED=YES (timer NOT enabled, existing services untouched)'
echo 'Run setup, then check. Do not share credentials or browser state.'
