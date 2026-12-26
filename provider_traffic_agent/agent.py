#!/usr/bin/env python3
"""Read-only provider portal monitor. Config and sessions live outside Git."""
from __future__ import annotations
import argparse
import getpass
import json
import os
import re
import shutil
import tempfile
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

HOSTS = {"pouyanit": "pouyanit.com", "mizban": "panel.mizbanertebat.com"}
IDS = {"maya1": "pouyanit", "maya-s3": "mizban", "maya4": "pouyanit"}
ROOT = Path(os.environ.get("HESAB_PROVIDER_AGENT_DIR", str(Path.home() / ".local/state/hesab-provider-agent")))
TRANSLATION = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫٬", "01234567890123456789.,")
RATIO = re.compile(r"(?<![\w.])([0-9][0-9,.]*)\s*(?:GB\s*)?/\s*([0-9][0-9,.]*)\s*GB\b", re.I)
UPDATE = re.compile(r"آخرین\s*به\s*روز\s*رسانی\s*[:：]?\s*([0-9]{4}[/\-][0-9]{1,2}[/\-][0-9]{1,2})")
UPDATE_ALT = re.compile(r"آخرین\s*بروزرسانی\s*[:：]?\s*([0-9]{4}[/\-][0-9]{1,2}[/\-][0-9]{1,2})")
LABELS = ("Bandwidth", "ترافیک")
MAX_HISTORY = 1500

class AgentError(Exception):
    """Only safe, constant error codes may leave this process."""

def normalized(text):
    return text.translate(TRANSLATION).replace("\u200c", " ").replace("\u200f", "").replace("\u200e", "").replace("\xa0", " ")

def ratio(text):
    """Strictly require exactly one used/limit pair in the labeled resource card."""
    matches = RATIO.findall(normalized(text))
    if len(matches) != 1:
        return None
    def num(s):
        if "," in s and not re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", s):
            raise ValueError("ambiguous number")
        return float(s.replace(",", ""))
    try:
        used, total = map(num, matches[0])
    except ValueError:
        return None
    if not (0 < total <= 1e9 and 0 <= used <= 1e9):
        return None
    return {"used_gb": used, "total_gb": total, "remaining_gb": round(max(0.0, total-used), 3)}

def source_date(text):
    text = normalized(text)
    match = UPDATE.search(text) or UPDATE_ALT.search(text)
    return match.group(1).replace("-", "/") if match else None

def freshness(date, now):
    if not date:
        return "provider_timestamp_not_exposed"
    try:
        y,m,d = map(int, date.split("/"))
        local = datetime.fromtimestamp(now, ZoneInfo("Asia/Tehran")).date()
        if y < 1600:
            import jdatetime
            local = jdatetime.date.fromgregorian(date=local)
        seen = type(local)(y,m,d)
        if seen < local:
            return "provider_stale_date"
        if seen > local:
            return "provider_invalid_date"
        return "provider_date_today_time_unknown"
    except (ValueError, ImportError, TypeError):
        return "provider_date_unverified"

def valid_url(url, provider):
    u = urlparse(url)
    paths = {"pouyanit": "/client/clientarea.php", "mizban": "/clientarea.php"}
    q = parse_qs(u.query)
    return (u.scheme == "https" and u.netloc == HOSTS[provider] and
            not u.fragment and u.path == paths[provider] and set(q) == {"action", "id"} and
            q["action"] == ["productdetails"] and len(q["id"]) == 1 and
            re.fullmatch(r"[0-9]{1,12}", q["id"][0]) is not None)

def same_service(url, expected, provider):
    return valid_url(url, provider) and parse_qs(urlparse(url).query) == parse_qs(urlparse(expected).query)

def same_host(url, provider):
    u = urlparse(url)
    return u.scheme == "https" and u.netloc == HOSTS[provider]

def secure_root():
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    if ROOT.is_symlink() or not ROOT.is_dir() or ROOT.stat().st_uid != os.getuid() or ROOT.stat().st_mode & 0o077:
        raise AgentError("PRIVATE_DIRECTORY_REQUIRED")

def read(path, default=None):
    if not path.exists():
        return default
    if path.is_symlink() or not path.is_file() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise AgentError("UNSAFE_PRIVATE_FILE")
    if path.stat().st_size > 10_000_000:
        raise AgentError("FILE_TOO_LARGE")
    return json.loads(path.read_text(encoding="utf-8"))

def save(path, data):
    fd, tmp = tempfile.mkstemp(dir=ROOT, prefix=".private-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def routes(urls):
    result = dict(IDS)
    if valid_url(urls["maya1"], "mizban"):
        result["maya1"] = "mizban"
    seen = set()
    for sid, provider in result.items():
        url = urls[sid]
        if not valid_url(url, provider):
            raise AgentError("INVALID_CONFIG_URL")
        key = (provider, int(parse_qs(urlparse(url).query)["id"][0]))
        if key in seen:
            raise AgentError("DUPLICATE_SERVICE_URL")
        seen.add(key)
    return result

def switch_maya1(service_id):
    # Caller holds the collector lock. Validate the new product in a private
    # temporary browser context before committing any changes to live state.
    if not re.fullmatch(r"[1-9][0-9]{0,11}", service_id):
        raise AgentError("INVALID_PRODUCT_ID")
    cfg = read(ROOT/"config.json")
    url = "https://" + HOSTS["mizban"] + "/clientarea.php?action=productdetails&id=" + service_id
    urls = dict(cfg["urls"], maya1=url)
    routes(urls)
    state = read(ROOT/"state.json", {})
    old = state.get("maya1", {}) if same_service(cfg["urls"]["maya1"], url, "mizban") else {}
    from playwright.sync_api import sync_playwright
    storage = read(ROOT/"mizban.session.json")
    with tempfile.TemporaryDirectory(dir=ROOT) as td, sync_playwright() as pw:
        browser = launch_browser(pw)
        try:
            ctx = browser.new_context(storage_state=storage) if storage else browser.new_context()
            obs = observe(ctx, url, "mizban", cfg["credentials"]["mizban"], Path(td)/"test.json")
        finally:
            browser.close()
    now = int(time.time())
    row = update_row(old, obs, None, now)
    if row["state"] != "observed":
        raise AgentError("NEW_PRODUCT_DATA_STALE")
    state["maya1"] = row
    save(ROOT/"config.json", dict(cfg, urls=urls))
    save(ROOT/"state.json", state)
    save(ROOT/"snapshot.json", safe_snapshot(state, now))
    print("MAYA1_VERIFIED", {k: obs[k] for k in ("used_gb", "total_gb", "remaining_gb", "fetched_at")})

def configure(args):
    if not sys.stdin.isatty():
        raise AgentError("INTERACTIVE_TERMINAL_REQUIRED")
    urls = {"maya1": args.maya1, "maya-s3": args.maya3, "maya4": args.maya4}
    routes(urls)
    credentials = {}
    for p in HOSTS:
        print("Credentials for", p, "(stored only in private config; never printed)")
        email = input("Email: ").strip()
        password = getpass.getpass("Password: ")
        if not email or not password:
            raise AgentError("MISSING_CREDENTIAL")
        credentials[p] = {"email": email, "password": password}
    if (ROOT / "config.json").exists():
        print("Replacing existing config; old cookies reset.")
    save(ROOT / "config.json", {"urls": urls, "credentials": credentials})
    for name in (*[p+".session.json" for p in HOSTS], "state.json", "snapshot.json"):
        old = ROOT / name
        if old.exists():
            old.unlink()
    print("CONFIGURED; run check before enabling timer.")

def first_visible(locator):
    for item in locator.all():
        if item.is_visible():
            return item
    return None

def password_field(page):
    return first_visible(page.locator('input[type="password"]'))

def has_challenge(page):
    # Never try to solve CAPTCHA or bypass a site's verification.
    for frame in page.frames:
        if re.search("recaptcha|hcaptcha|turnstile|challenges.cloudflare", frame.url, re.I):
            elem = frame.frame_element() if frame != page.main_frame else None
            if elem is None or elem.is_visible():
                return True
    return False

def login(page, provider, credentials):
    if not same_host(page.url, provider):
        raise AgentError("UNEXPECTED_LOGIN_HOST")
    if has_challenge(page):
        raise AgentError("MANUAL_VERIFICATION_REQUIRED")
    pw = password_field(page)
    if pw is None:
        raise AgentError("LOGIN_FORM_NOT_FOUND")
    form = pw.locator("xpath=ancestor::form[1]")
    if form.count() != 1:
        raise AgentError("LOGIN_FORM_UNRECOGNIZED")
    # Validate the resolved submission destination before filling a secret.
    destination = form.evaluate("(f) => f.action")
    if not same_host(destination, provider):
        raise AgentError("UNEXPECTED_FORM_DESTINATION")
    email = first_visible(form.locator('input[type="email"],input[name="username"],input[name="email"]'))
    submit = first_visible(form.locator('button[type="submit"],input[type="submit"],button:not([type])'))
    if email is None or submit is None:
        raise AgentError("LOGIN_FIELDS_UNRECOGNIZED")
    email.fill(credentials["email"])
    pw.fill(credentials["password"])
    remember = first_visible(form.locator('input[type="checkbox"][name*="remember"]'))
    if remember is not None:
        remember.check()
    submit.click(timeout=15000)
    page.wait_for_load_state("domcontentloaded", timeout=20000)
    if has_challenge(page):
        raise AgentError("MANUAL_VERIFICATION_REQUIRED")
    if not same_host(page.url, provider):
        raise AgentError("UNEXPECTED_POST_LOGIN_HOST")
    if password_field(page) is not None:
        raise AgentError("LOGIN_UNCONFIRMED")

def date_in_frame(frame):
    try:
        # Do not persist or print page text: other portal fields may contain secrets.
        return source_date(frame.locator("body").inner_text(timeout=1500))
    except Exception:
        return None

def bandwidth_values(text):
    # Require the value directly after the heading. Never select a generic GB pair.
    text = re.sub(r"[\u061c\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", normalized(text))
    text = re.sub(r"\s+", " ", text.replace("⁄", "/").replace("∕", "/"))
    for label in re.finditer(r"\bband\s*width(?: usage)?\b", text, re.I):
        part = text[label.end():label.end()+140]
        start = re.match(r"[\s:：-]*(?:\d+(?:\.\d+)?\s*%\s*)?", part)
        match = RATIO.match(part, start.end())
        if match:
            pair = ratio(match.group())
            if pair:
                yield pair

def mizban_extract(page):
    deadline = time.monotonic() + 55
    previous = None
    flags = set()
    while time.monotonic() < deadline:
        pairs = {}
        frames = page.frames
        if len(frames)>1:
            flags.add("FRAMES")
        for frame in frames:
            try:
                body = frame.locator("body")
                if not body.is_visible():
                    continue
                text = body.inner_text(timeout=1500)
                if re.search(r"\bband\s*width\b",text,re.I):
                    flags.add("LABEL")
                if RATIO.search(normalized(text)):
                    flags.add("GB_PAIR")
                if re.search(r"Disk Usage|Overview",text,re.I):
                    flags.add("OVERVIEW")
                for pair in bandwidth_values(text):
                    pairs[pair["used_gb"],pair["total_gb"]] = pair
            except Exception:
                flags.add("FRAME_ERROR")
        if len(pairs)>1:
            raise AgentError("AMBIGUOUS_TRAFFIC_VALUES")
        current = next(iter(pairs.values()),None)
        if current and current == previous:
            return current, next((d for f in frames if (d := date_in_frame(f))), None)
        previous = current
        page.wait_for_timeout(1200)
    raise AgentError("TRAFFIC_CARD_NOT_FOUND_" + ("_".join(sorted(flags)) or "NO_MARKERS"))

def extract(page):
    """Only read the nearest visible container around the exact traffic label.
    Refuse ambiguous or missing pairs, never guess from disk usage or percentages."""
    end = time.monotonic() + 25
    while time.monotonic() < end:
        values = []
        for frame in page.frames:
            for label in LABELS:
                try:
                    items = frame.get_by_text(label, exact=True).all()
                    for item in items:
                        if not item.is_visible():
                            continue
                        ancestors = item.evaluate("""el => {
                          const values=[]; let n=el;
                          for(let i=0;n&&i<6;i++,n=n.parentElement){
                            const t=n.innerText||'';
                            if(t.length<1800)values.push(t);else break;
                          }return values;
                        }""")
                        for text in ancestors:
                            if re.search(r"Disk Usage|فضای\s*دیسک|Memory Usage|\bCPU\b", normalized(text), re.I):
                                break
                            pair = ratio(text)
                            if pair:
                                values.append(pair)
                                break
                            if len(RATIO.findall(normalized(text))) > 1:
                                break
                except Exception:
                    continue
        unique = {(v["used_gb"], v["total_gb"]):v for v in values}
        if len(unique) == 1:
            date = next((d for f in page.frames if (d := date_in_frame(f))), None)
            return next(iter(unique.values())), date
        if len(unique) > 1:
            raise AgentError("AMBIGUOUS_TRAFFIC_VALUES")
        page.wait_for_timeout(1000)
    raise AgentError("TRAFFIC_CARD_NOT_FOUND")

def observe(context, url, provider, credentials, session):
    page = context.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        if not same_host(page.url, provider):
            raise AgentError("UNEXPECTED_PAGE_HOST")
        if has_challenge(page):
            raise AgentError("MANUAL_VERIFICATION_REQUIRED")
        if password_field(page) is not None:
            login(page, provider, credentials)
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
        if not same_service(page.url, url, provider):
            raise AgentError("SERVICE_PAGE_UNCONFIRMED")
        save(session,context.storage_state())
        values, updated = mizban_extract(page) if provider == "mizban" else extract(page)
        if not same_service(page.url, url, provider):
            raise AgentError("SERVICE_PAGE_UNCONFIRMED")
        now = int(time.time())
        return {**values, "fetched_at": now, "source_date": updated,
                "freshness": freshness(updated, now)}
    finally:
        page.close()

def delay(remaining):
    return 300 if remaining < 30 else 900 if remaining <= 100 else 1800

def update_row(old, observation, error, now):
    row = dict(old)
    row["attempted_at"] = now
    if error:
        row.update(state="unavailable", error=error, next_due_at=now+(3600 if "LOGIN" in error or "VERIFICATION" in error else 900))
        return row
    state = "observed"
    if observation["freshness"] in ("provider_stale_date","provider_invalid_date","provider_date_unverified"):
        state = "provider_data_stale"
    row.update(state=state, error=None, last_observation=observation,
               next_due_at=now+(delay(observation["remaining_gb"]) if state=="observed" else 900))
    history = list(row.get("history", []))
    history.append(observation)
    row["history"] = history[-MAX_HISTORY:]
    return row

def safe_snapshot(state, now):
    result = {}
    for sid in IDS:
        row = state.get(sid, {})
        status = row.get("state", "not_checked")
        sample = row.get("last_observation")
        if status == "observed" and (not sample or now > row.get("next_due_at", 0)+180):
            status = "stale"
        result[sid] = {"state": status, "attempted_at": row.get("attempted_at"),
                       "last_observation": sample, "error": row.get("error"),
                       "remaining_gb": sample["remaining_gb"] if sample and status=="observed" else None,
                       "alert_level": ("critical" if sample["remaining_gb"] < 10 else "warning" if sample["remaining_gb"] < 30 else "normal") if sample and status=="observed" else "unknown",
                       "next_due_at": row.get("next_due_at")}
    return {"format":"HESAB_PROVIDER_TRAFFIC_AGENT_V1","generated_at":now,"servers":result}

def launch_browser(pw):
    """Prefer the installed browser; no download, proxy, or TLS bypass at runtime."""
    opts = {"headless": True, "chromium_sandbox": True}
    for name in ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser"):
        candidate = shutil.which(name, path="/usr/local/bin:/usr/bin:/bin:/snap/bin")
        if candidate:
            opts["executable_path"] = candidate
            break
    else:
        if not Path(pw.chromium.executable_path).is_file():
            raise AgentError("NO_SUPPORTED_BROWSER_INSTALLED")
    try:
        return pw.chromium.launch(**opts)
    except Exception:
        raise AgentError("BROWSER_START_FAILED")

def browser_probe():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = launch_browser(pw)
        try:
            page = browser.new_page()
            page.set_content("<title>Browser probe</title>")
            if page.title() != "Browser probe":
                raise AgentError("BROWSER_PROBE_FAILED")
            print("BROWSER_PROBE=PASS")
        finally:
            browser.close()

def poll(force=False, only=None):
    cfg = read(ROOT/"config.json")
    if not isinstance(cfg, dict):
        raise AgentError("RUN_SETUP_FIRST")
    providers = routes(cfg["urls"])
    state = read(ROOT/"state.json", {})
    now = int(time.time())
    due = [only] if only else [sid for sid in IDS if force or state.get(sid, {}).get("next_due_at",0) <= now]
    if due:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = launch_browser(pw)
            try:
                for provider in HOSTS:
                    sids = [sid for sid in due if providers[sid]==provider]
                    if not sids:
                        continue
                    session = ROOT/(provider+".session.json")
                    storage = read(session)
                    context = browser.new_context(storage_state=storage) if storage else browser.new_context()
                    provider_failed = False
                    try:
                        for sid in sids:
                            observation = None
                            error = None
                            if provider_failed:
                                error = "PROVIDER_LOGIN_OR_CHECK_FAILED"
                            else:
                                try:
                                    observation = observe(context, cfg["urls"][sid], provider, cfg["credentials"][provider], session)
                                except AgentError as exc:
                                    error = str(exc)
                                    provider_failed = error in {"LOGIN_UNCONFIRMED","MANUAL_VERIFICATION_REQUIRED","LOGIN_FORM_NOT_FOUND","LOGIN_FIELDS_UNRECOGNIZED","UNEXPECTED_LOGIN_HOST","UNEXPECTED_FORM_DESTINATION","UNEXPECTED_POST_LOGIN_HOST"}
                                except Exception:
                                    # Never log browser exception strings, which can include secrets.
                                    error = "BROWSER_CHECK_FAILED"
                                    provider_failed = True
                            state[sid] = update_row(state.get(sid,{}), observation, error, int(time.time()))
                            save(ROOT/"state.json",state)
                    finally:
                        context.close()
            finally:
                browser.close()
    doc = safe_snapshot(state,int(time.time()))
    save(ROOT/"snapshot.json",doc)
    return doc

def main():
    import fcntl
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("setup")
    for name in ("maya1","maya3","maya4"):
        setup.add_argument("--"+name, required=True)
    commands.add_parser("check").add_argument("--only", choices=tuple(IDS))
    commands.add_parser("switch-maya1").add_argument("product_id")
    commands.add_parser("poll")
    commands.add_parser("status")
    commands.add_parser("browser-probe")
    args = parser.parse_args()
    if args.command == "browser-probe":
        browser_probe()
        return 0
    secure_root()
    lock = ROOT/"lock"
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd,"a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.command=="switch-maya1":
            switch_maya1(args.product_id)
            return 0
        if args.command=="setup":
            configure(args)
            return 0
        if args.command=="status":
            doc=safe_snapshot(read(ROOT/"state.json",{}),int(time.time()))
        else:
            doc=poll(force=args.command=="check", only=getattr(args,"only",None))
            if getattr(args,"only",None):
                doc["servers"]={args.only:doc["servers"][args.only]}
        if args.command != "poll":
            print(json.dumps(doc,ensure_ascii=False,indent=2))
        return 1 if args.command=="check" and any(r["state"]!="observed" for r in doc["servers"].values()) else 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AgentError as e:
        print("STOP="+str(e),file=sys.stderr)
        raise SystemExit(2)
    except Exception as e:
        # No traceback or credential-bearing provider output.
        print("STOP="+type(e).__name__,file=sys.stderr)
        raise SystemExit(2)
