#!/usr/bin/env python3
"""
Sports2Calendar - Sports Broadcast to iCalendar & Google Calendar Sync Tool
"""

import sys
import json
import os
import datetime
import hashlib
import subprocess

WORKSPACE_DIR = os.path.dirname(os.path.abspath(__file__))
CALENDAR_FILE = os.path.join(WORKSPACE_DIR, "sports_schedule.ics")
DATA_FILE = os.path.join(WORKSPACE_DIR, "events_data.json")
ENV_FILE = os.path.join(WORKSPACE_DIR, ".env")


def load_dotenv():
    """Load key=value pairs from .env into os.environ if not already set."""
    if not os.path.exists(ENV_FILE):
        return
    with open(ENV_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val


load_dotenv()

def load_events():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_events(events):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(events, f, ensure_ascii=False, indent=2)

def generate_uid(title, start_time, broadcaster):
    raw = f"{title}_{start_time}_{broadcaster}".encode("utf-8")
    return hashlib.md5(raw).hexdigest() + "@sports2calendar"

def format_ics_date(dt_str):
    # Expects ISO format: YYYY-MM-DDTHH:MM:SS or YYYY-MM-DD HH:MM
    dt_str = dt_str.replace(" ", "T")
    try:
        dt = datetime.datetime.fromisoformat(dt_str)
    except Exception:
        dt = datetime.datetime.strptime(dt_str[:16], "%Y-%m-%dT%H:%M")
    return dt.strftime("%Y%m%dT%H%M%S")

def export_ics(events):
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Sports2Calendar//Sports Schedule//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Sports Broadcast Schedule",
        "X-WR-TIMEZONE:Europe/Berlin"
    ]

    now_stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    for ev in events:
        uid = ev.get("uid") or generate_uid(ev["title"], ev["start_time"], ev["broadcaster"])
        start_ics = format_ics_date(ev["start_time"])
        end_ics = format_ics_date(ev.get("end_time") or ev["start_time"])
        
        summary = f"[{ev['broadcaster']}] {ev['title']}"
        desc = f"Competition: {ev.get('competition', '')}\\nBroadcaster: {ev['broadcaster']}\\nDetails: {ev.get('details', '')}"

        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{now_stamp}",
            f"DTSTART:{start_ics}",
            f"DTEND:{end_ics}",
            f"SUMMARY:{summary}",
            f"DESCRIPTION:{desc}",
            f"LOCATION:{ev['broadcaster']}",
            "STATUS:CONFIRMED",
            "BEGIN:VALARM",
            "TRIGGER:-PT30M",
            "ACTION:DISPLAY",
            f"DESCRIPTION:Match Reminder: {summary}",
            "END:VALARM",
            "END:VEVENT"
        ])

    lines.append("END:VCALENDAR")
    
    with open(CALENDAR_FILE, "w", encoding="utf-8") as f:
        f.write("\r\n".join(lines) + "\r\n")

def send_notification(title, message):
    # Desktop notification fallback (macOS osascript)
    try:
        script = f'display notification "{message}" with title "{title}"'
        subprocess.run(["osascript", "-e", script], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

def sync_to_google_calendar(ev):
    calendar_id = os.environ.get("GOOGLE_CALENDAR_ID", "primary")
    summary = f"[{ev['broadcaster']}] {ev['title']}"
    desc = f"Competition: {ev.get('competition', '')}\nBroadcaster: {ev['broadcaster']}\nDetails: {ev.get('details', '')}"

    # Format RFC3339 with timezone offset
    st = ev["start_time"].replace(" ", "T")
    if "+" not in st and not st.endswith("Z"):
        st += "+01:00"
    et = (ev.get("end_time") or ev["start_time"]).replace(" ", "T")
    if "+" not in et and not et.endswith("Z"):
        et += "+01:00"

    cmd = [
        "gcalendar", "mutate", "create",
        "--cal", calendar_id,
        "--summary", summary,
        "--start", st,
        "--end", et,
        "--location", ev["broadcaster"],
        "--description", desc,
        "--transparency", "transparent",
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode == 0:
            output = (res.stdout or "").strip()
            print(f"[GOOGLE CALENDAR] Successfully synced to {calendar_id}: {summary}")
            if output:
                print(output)
            return True
        print(f"[GOOGLE CALENDAR] Sync error (exit {res.returncode}): {(res.stderr or res.stdout).strip()}")
        return False
    except Exception as e:
        print(f"[GOOGLE CALENDAR] Exception: {e}")
        return False

REPLAY_KEYWORDS = [
    "录像", "实况录像", "重播", "集锦", "回放", "精选",
    "4K实况", "Re-Live", "relive", "Wiederholung", "Highlights", "Zusammenfassung"
]

def is_replay_or_recording(title, details, broadcaster):
    full_text = f"{title} {details} {broadcaster}".lower()
    for kw in REPLAY_KEYWORDS:
        if kw.lower() in full_text:
            return True
    return False

def add_event(title, competition, broadcaster, start_time, end_time="", details=""):
    # Reject recorded games, replays, reruns, and highlights
    if is_replay_or_recording(title, details, broadcaster):
        print(f"[REJECTED_REPLAY] 忽略录像/重播/集锦赛事: {title} ({details})")
        return False

    events = load_events()
    uid = generate_uid(title, start_time, broadcaster)
    
    # Check if already exists
    for ev in events:
        if ev.get("uid") == uid:
            if ev.get("gcal_synced"):
                print(f"[EXISTS] Event already scheduled: {title} ({broadcaster})")
                return False
            print(f"[RETRY_SYNC] Event exists locally but not synced to Google Calendar, retrying: {title}")
            if sync_to_google_calendar(ev):
                ev["gcal_synced"] = True
                save_events(events)
                return True
            return False

    if not end_time:
        # Default duration: 2.5 hours
        try:
            st = datetime.datetime.fromisoformat(start_time.replace(" ", "T"))
            et = st + datetime.timedelta(hours=2.5)
            end_time = et.strftime("%Y-%m-%dT%H:%M:%S")
        except Exception:
            end_time = start_time

    new_ev = {
        "uid": uid,
        "title": title,
        "competition": competition,
        "broadcaster": broadcaster,
        "start_time": start_time,
        "end_time": end_time,
        "details": details,
        "created_at": datetime.datetime.now().isoformat(),
        "gcal_synced": False,
    }
    events.append(new_ev)
    save_events(events)
    export_ics(events)
    print(f"[ADDED] Successfully added event: {title} | Broadcaster: {broadcaster} | Time: {start_time}")
    send_notification("New Sports Broadcast Reminder", f"[{broadcaster}] {title} ({start_time})")
    if sync_to_google_calendar(new_ev):
        new_ev["gcal_synced"] = True
        save_events(events)
    return True


def sync_pending(include_past=False):
    events = load_events()
    now = datetime.datetime.now(datetime.timezone.utc)
    synced_count = 0
    failed_count = 0
    for ev in events:
        if ev.get("gcal_synced"):
            continue
        if not include_past:
            try:
                st_str = ev["start_time"].replace(" ", "T")
                if "+" not in st_str and not st_str.endswith("Z"):
                    st_str += "+01:00"
                st_dt = datetime.datetime.fromisoformat(st_str)
                if st_dt.astimezone(datetime.timezone.utc) < now:
                    continue
            except Exception:
                pass
        if sync_to_google_calendar(ev):
            ev["gcal_synced"] = True
            synced_count += 1
        else:
            failed_count += 1
    if synced_count > 0:
        save_events(events)
    print(f"[SYNC-PENDING] Synced: {synced_count}, Failed: {failed_count}")
    return failed_count == 0

def list_events():
    events = load_events()
    if not events:
        print("No scheduled sports events found.")
        return
    print(f"Total scheduled events: {len(events)}")
    for i, ev in enumerate(events, 1):
        print(f"{i}. [{ev['broadcaster']}] {ev['title']} ({ev.get('competition', '')}) - {ev['start_time']}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 sports_sync.py list")
        print("  python3 sports_sync.py add <title> <competition> <broadcaster> <start_time> [end_time] [details]")
        print("  python3 sports_sync.py sync-pending [--all]")
        print("  python3 sports_sync.py export")
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "list":
        list_events()
    elif cmd == "add":
        if len(sys.argv) < 6:
            print("Usage: python3 sports_sync.py add <title> <competition> <broadcaster> <start_time> [end_time] [details]")
            sys.exit(1)
        title = sys.argv[2]
        comp = sys.argv[3]
        broadcaster = sys.argv[4]
        start = sys.argv[5]
        end = sys.argv[6] if len(sys.argv) > 6 else ""
        details = sys.argv[7] if len(sys.argv) > 7 else ""
        add_event(title, comp, broadcaster, start, end, details)
    elif cmd == "sync-pending":
        include_past = "--all" in sys.argv[2:]
        ok = sync_pending(include_past=include_past)
        if not ok:
            sys.exit(1)
    elif cmd == "export":
        events = load_events()
        export_ics(events)
        print(f"Exported to {CALENDAR_FILE}")
    else:
        print(f"Unknown command: {cmd}")
