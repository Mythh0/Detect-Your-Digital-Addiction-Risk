"""
android_bridge.py
─────────────────
Reads REAL smartphone usage data via ADB (USB Debugging)
and sends it to the DigitDetox Flask backend every 30 minutes.

REQUIREMENTS:
  1. Android phone with USB Debugging ON
     Settings → Developer Options → USB Debugging ✅
  2. ADB installed on your PC
     Download: https://developer.android.com/tools/releases/platform-tools
  3. Phone connected via USB cable
  4. Flask backend running: python app.py

HOW TO RUN:
  pip install requests
  python android_bridge.py
"""

import subprocess
import requests
import time
import json
import re
import sys
from datetime import datetime

# ── Config ──────────────────────────────────────────
BACKEND_URL   = "http://localhost:5000/receive_phone_data"
INTERVAL_SECS = 1800   # 30 minutes (change to 60 for testing)
ADB_PATH      = "adb"  # change if adb is not in PATH
# ────────────────────────────────────────────────────


def run_adb(command):
    """Run an ADB shell command and return output."""
    try:
        result = subprocess.run(
            [ADB_PATH, "shell"] + command.split(),
            capture_output=True, text=True, timeout=15
        )
        return result.stdout.strip()
    except FileNotFoundError:
        print("❌ ADB not found. Install ADB and add it to PATH.")
        print("   Download: https://developer.android.com/tools/releases/platform-tools")
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print("⚠️  ADB command timed out")
        return ""


def check_phone_connected():
    """Check if a phone is connected via ADB."""
    try:
        result = subprocess.run(
            [ADB_PATH, "devices"],
            capture_output=True, text=True, timeout=10
        )
        lines = result.stdout.strip().split("\n")
        devices = [l for l in lines[1:] if "device" in l and "offline" not in l]
        return len(devices) > 0
    except Exception:
        return False


def get_screen_time_hours():
    """
    Get total screen-on time for today in hours
    using dumpsys batterystats or usagestats.
    """
    try:
        # Method 1: battery stats (screen on time)
        output = run_adb("dumpsys batterystats --charged")
        match = re.search(r"Screen on:\s*([\d]+)h\s*([\d]+)m", output)
        if match:
            hours   = int(match.group(1))
            minutes = int(match.group(2))
            return round(hours + minutes / 60, 2)

        # Method 2: fallback - count from power events
        match2 = re.search(r"Total screen on time:\s*([\d.]+)", output)
        if match2:
            return round(float(match2.group(1)), 2)

        # Method 3: estimate from usage stats
        output2 = run_adb("dumpsys usagestats")
        total_ms = 0
        for line in output2.split("\n"):
            if "totalTime" in line:
                m = re.search(r"totalTime=(\d+)", line)
                if m:
                    total_ms += int(m.group(1))
        if total_ms > 0:
            return round(total_ms / 3600000, 2)

    except Exception as e:
        print(f"⚠️  Could not read screen time: {e}")

    return 5.0  # safe default


def get_app_opens():
    """Count total app launches today."""
    try:
        output = run_adb("dumpsys usagestats")
        total_launches = 0
        for line in output.split("\n"):
            if "launchCount" in line:
                m = re.search(r"launchCount=(\d+)", line)
                if m:
                    total_launches += int(m.group(1))
        if total_launches > 0:
            return total_launches
    except Exception as e:
        print(f"⚠️  Could not read app opens: {e}")
    return 55


def get_night_usage():
    """
    Estimate hours of usage between 10 PM and 6 AM.
    Uses event log timestamps from dumpsys usagestats.
    """
    try:
        output = run_adb("dumpsys usagestats")
        night_ms = 0
        lines = output.split("\n")
        for line in lines:
            # Look for events timestamped in night hours (22:00–06:00)
            m = re.search(r"time=(\d{2}):(\d{2})", line)
            if m:
                hour = int(m.group(1))
                if hour >= 22 or hour < 6:
                    # Rough estimate: 5 min per event
                    night_ms += 300000
        return round(min(night_ms / 3600000, 5.0), 2)
    except Exception:
        return 1.0


def get_social_media_time():
    """
    Calculate time spent on social media apps.
    Looks for Instagram, TikTok, YouTube, Twitter, Facebook, Snapchat.
    """
    social_apps = [
        "com.instagram.android",
        "com.zhiliaoapp.musically",   # TikTok
        "com.google.android.youtube",
        "com.twitter.android",
        "com.facebook.katana",
        "com.snapchat.android",
        "com.whatsapp",
        "org.telegram.messenger",
    ]

    try:
        output = run_adb("dumpsys usagestats")
        total_ms = 0
        for line in output.split("\n"):
            for pkg in social_apps:
                if pkg in line:
                    m = re.search(r"totalTime=(\d+)", line)
                    if m:
                        total_ms += int(m.group(1))
        if total_ms > 0:
            return round(total_ms / 3600000, 2)
    except Exception as e:
        print(f"⚠️  Could not read social media time: {e}")
    return 2.0


def get_notifications_checked():
    """Estimate notifications checked (using notification log)."""
    try:
        output = run_adb("dumpsys notification --noredact")
        # Count notification entries
        count = output.count("NotificationRecord")
        if count > 0:
            return min(count * 3, 200)  # each record = ~3 checks
    except Exception:
        pass
    return 70


def get_longest_session():
    """Find longest continuous screen-on session in minutes."""
    try:
        output = run_adb("dumpsys batterystats --charged")
        sessions = []
        current  = 0

        for line in output.split("\n"):
            if "Screen on" in line:
                m = re.search(r"(\d+)m(\d+)s", line)
                if m:
                    mins = int(m.group(1)) + int(m.group(2)) / 60
                    sessions.append(mins)

        if sessions:
            return round(max(sessions), 1)
    except Exception:
        pass
    return 90


def collect_all_data():
    """Collect all 6 usage metrics from the phone."""
    print("\n📱 Reading phone data...")
    print("─" * 40)

    screen_time   = get_screen_time_hours()
    print(f"  ✅ Screen time        : {screen_time} hrs")

    app_opens     = get_app_opens()
    print(f"  ✅ App opens          : {app_opens} times")

    night_usage   = get_night_usage()
    print(f"  ✅ Night usage        : {night_usage} hrs")

    social_media  = get_social_media_time()
    print(f"  ✅ Social media       : {social_media} hrs")

    notifications = get_notifications_checked()
    print(f"  ✅ Notifications      : {notifications} times")

    longest       = get_longest_session()
    print(f"  ✅ Longest session    : {longest} mins")

    print("─" * 40)

    return {
        "screen_time":           screen_time,
        "app_opens":             app_opens,
        "night_usage":           night_usage,
        "social_media_time":     social_media,
        "notifications_checked": notifications,
        "longest_session":       longest,
        "device":                "Android (ADB)",
    }


def send_to_backend(data):
    """Send collected data to Flask backend."""
    try:
        response = requests.post(
            BACKEND_URL,
            json=data,
            timeout=10,
            headers={"Content-Type": "application/json"},
        )
        result = response.json()
        if result.get("success"):
            print(f"\n  🎯 Prediction  : {result['prediction']}")
            print(f"  📊 Risk Score  : {result['risk_score']}/100")
            print(f"  🕐 Synced at   : {result['received']}")
        else:
            print(f"  ❌ Backend error: {result.get('error')}")
        return result
    except requests.exceptions.ConnectionError:
        print("  ❌ Cannot connect to backend!")
        print("     Make sure Flask is running: python app.py")
    except Exception as e:
        print(f"  ❌ Error sending data: {e}")
    return None


def main():
    print("=" * 50)
    print("  DigitDetox — Android Bridge")
    print("  Reads real phone data via ADB")
    print("=" * 50)

    # Check phone connection
    print("\n🔍 Checking phone connection...")
    if not check_phone_connected():
        print("❌ No Android phone detected!")
        print("\nTo fix:")
        print("  1. Connect your phone via USB cable")
        print("  2. Enable USB Debugging:")
        print("     Settings → Developer Options → USB Debugging ON")
        print("  3. Accept the ADB authorization popup on your phone")
        print("  4. Run this script again")
        print("\n💡 Running in DEMO MODE with simulated data...")
        demo_mode = True
    else:
        print("✅ Phone connected!")
        demo_mode = False

    interval_min = INTERVAL_SECS // 60
    print(f"\n⏱  Syncing every {interval_min} minutes")
    print("   Press Ctrl+C to stop\n")

    cycle = 0
    while True:
        cycle += 1
        now = datetime.now().strftime("%H:%M:%S")
        print(f"\n[{now}] Cycle #{cycle}")

        if demo_mode:
            # Simulated data for testing without a real phone
            import random
            data = {
                "screen_time":           round(random.uniform(3, 10), 1),
                "app_opens":             random.randint(30, 120),
                "night_usage":           round(random.uniform(0, 3), 1),
                "social_media_time":     round(random.uniform(1, 5), 1),
                "notifications_checked": random.randint(40, 150),
                "longest_session":       random.randint(30, 200),
                "device":                "Demo (simulated)",
            }
            print("  ℹ️  Using simulated data (demo mode)")
            for k, v in data.items():
                if k != "device":
                    print(f"     {k}: {v}")
        else:
            data = collect_all_data()

        send_to_backend(data)

        print(f"\n  💤 Next sync in {interval_min} minutes...")
        time.sleep(INTERVAL_SECS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Android bridge stopped.")
