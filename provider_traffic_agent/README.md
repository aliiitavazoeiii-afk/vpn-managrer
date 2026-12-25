# Provider traffic monitoring agent — stage 1
Independent read-only collector for the three provider service pages. Adds no route, app restart, database migration, VPN action, auto-purchase, or customer communication.

## Install and verify on management host
Clone the feature branch to a separate directory, then run `bash provider_traffic_agent/install_stage1.sh` as root. This creates a dedicated unprivileged user and local virtual environment, downloads Chromium, and installs a command. It does not enable polling. Python 3 with venv support, system browser libraries, and access to the package/browser downloads are prerequisites. Do not disable browser sandboxing or TLS verification if installation/check fails. If the Playwright CDN is unavailable, install a supported Chrome/Chromium distribution from your operating system's authorized package source (or use an existing installation) and run `bash provider_traffic_agent/install_stage1.sh --system-browser`. This mode skips downloads, finds the installed browser, and requires a successful sandboxed local browser probe before installing the command and timer units. System browser compatibility is not guaranteed; report the probe result. The probe opens local HTML only, never signs in.

Use the three authorized direct service URLs (never commit them):

    hesab-provider-traffic setup --maya1 'POUYAN_SERVICE_URL' --maya3 'MIZBAN_SERVICE_URL' --maya4 'POUYAN_SERVICE_URL'
    hesab-provider-traffic check
    hesab-provider-traffic status

Enter the email and password for each provider interactively. The credentials and persistent browser sessions are access-restricted (0600 files, 0700 directory under the dedicated service account). They are not encrypted at rest; privileged administrators on that host can read them. Consider using dedicated read-only provider accounts if available. Never place credentials in Git, URL queries, logs, shell commands, or chat. Configuration changes clear existing observations and sessions.

The check uses the authenticated service URL and reads only the uniquely labeled `Bandwidth` or `ترافیک` card. Both English and Persian numbers are supported. Errors include missing or ambiguous cards, unconfirmed login, verification challenges, unexpected destinations, and stale publisher dates. No attempt is made to bypass verification. The safe output contains only server alias, quota observations, status and time; no HTML, IP, URL, cookies or credentials.

`check` forces one check per server. `poll` checks only due servers and records bounded history; suggested polling is 30 min above 100 GB, 15 min from 30–100 GB, 5 min below 30 GB. Login failure slows retries. A stale/error observation is not a live balance. The source's displayed date and the actual fetch timestamp are separate; missing provider timestamps do not imply real-time billing data. The provider date-only timestamp is not an exact timestamp.

**Before scheduling** compare the three real results to the pages manually. Stage 1 does not send notifications or alter the existing Control Room / Android app. After all three results are confirmed, enable the dedicated timer explicitly with `systemctl enable --now hesab-provider-traffic.timer`. Stop it with `systemctl disable --now hesab-provider-traffic.timer`. After validating authenticated DOM and any login challenges, integrate the sanitized snapshot into the existing read-only gateway and the owner Android notification job. No live authenticated test has been executed during development.

Tests: `cd provider_traffic_agent && python -m unittest -v`. Optional local fixture-browser tests: `FIXTURE_CHROMIUM=/usr/bin/chromium python -m unittest -v`.
