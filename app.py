#!/usr/bin/env python3
"""兰理工辅导猫签到面板。"""
import atexit
import csv
import http.cookiejar
import hmac
import io
import json
import math
import os
import random
import re
import secrets
import shutil
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from flask import (Flask, Response, jsonify, redirect, request, send_from_directory,
                   session)

import fdm_core
from notify import NotifyError, send_pushplus

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
except ImportError:  # 本地只跑面板时允许没有 apscheduler
    BackgroundScheduler = None
    CronTrigger = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("FDM_DATA_DIR") or os.path.join(BASE_DIR, "data")
COOKIE_DIR = os.path.join(DATA_DIR, "cookies")
PHOTO_ROOT = os.environ.get("FDM_PHOTO_ROOT") or os.path.join(BASE_DIR, "pic")
WEB_DIST = os.path.join(BASE_DIR, "web", "dist")
DB_PATH = os.path.join(DATA_DIR, "fdm.db")
TZ = ZoneInfo(os.environ.get("FDM_TZ", "Asia/Shanghai"))

for d in (DATA_DIR, COOKIE_DIR, PHOTO_ROOT):
    os.makedirs(d, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("FDM_SECRET_KEY") or secrets.token_hex(24)
app.config["MAX_CONTENT_LENGTH"] = 30 * 1024 * 1024
ADMIN_PASSWORD = os.environ.get("FDM_ADMIN_PASSWORD") or ""
if not ADMIN_PASSWORD:
    raise RuntimeError("FDM_ADMIN_PASSWORD is required")

DEFAULT_SETTINGS = {
    "pushplus_token": os.environ.get("PUSHPLUS_TOKEN", ""),
    "pushplus_enabled": "1" if os.environ.get("PUSHPLUS_TOKEN") else "0",
    "notify_success": "1",
    "notify_fail": "1",
    "notify_expire": "1",
    "default_lng": os.environ.get("FDM_DEFAULT_LNG", "103.746892"),
    "default_lat": os.environ.get("FDM_DEFAULT_LAT", "36.063107"),
    "photo_mode": "random",
    "photo_fixed": "",
    "photo_root": PHOTO_ROOT,
    "schedule_enabled": os.environ.get("FDM_SCHEDULE_ENABLED", "1"),
    "jitter_max": os.environ.get("FDM_JITTER_MAX", "0"),
    "warmup_time": os.environ.get("FDM_WARMUP_TIME", "22:00"),
    "sign_time": os.environ.get("FDM_SIGN_TIME", "22:30"),
    "retry_until": os.environ.get("FDM_RETRY_UNTIL", "23:40"),
    "retry_interval": os.environ.get("FDM_RETRY_INTERVAL", "10"),
    "use_last_photo": "1",
    "use_last_coords": "1",
    "coord_jitter_m": os.environ.get("FDM_COORD_JITTER_M", "0"),
    "gate_recheck_seconds": os.environ.get("FDM_GATE_RECHECK_SECONDS", "120"),
}

_run_lock = threading.Lock()
_scheduler_lock_handle = None
_scheduler = None


# ---------- 数据库 ----------

def db():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    with db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS accounts (
            phone TEXT PRIMARY KEY,
            label TEXT DEFAULT '',
            cookie_path TEXT NOT NULL,
            fp TEXT DEFAULT '',
            lng REAL,
            lat REAL,
            created_at INTEGER NOT NULL,
            updated_at INTEGER NOT NULL,
            last_check INTEGER,
            last_error TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS login_states (
            phone TEXT PRIMARY KEY,
            state TEXT NOT NULL,
            created_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS notify_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT,
            kind TEXT,
            ref TEXT,
            sent_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts INTEGER NOT NULL,
            level TEXT NOT NULL,
            phone TEXT,
            message TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS last_sign (
            phone TEXT PRIMARY KEY,
            task_name TEXT,
            sign_time TEXT,
            sign_date TEXT,
            lng REAL,
            lat REAL,
            address TEXT,
            photo_url TEXT,
            photo_path TEXT,
            sign_mode INTEGER,
            source TEXT,
            updated_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS job_state (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_logs_ts ON logs(ts);
        """)
        for k, v in DEFAULT_SETTINGS.items():
            conn.execute("INSERT OR IGNORE INTO settings(key, value) VALUES(?, ?)", (k, v))
        conn.execute("DELETE FROM settings WHERE key IN ('remember_me','photo_dir')")
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(accounts)")}
        if "enabled" not in cols:
            conn.execute("ALTER TABLE accounts ADD COLUMN enabled INTEGER DEFAULT 1")
        if "username" not in cols:
            conn.execute("ALTER TABLE accounts ADD COLUMN username TEXT DEFAULT ''")


def get_setting(key, default=""):
    with db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key, value):
    with db() as conn:
        conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES(?, ?)", (key, str(value)))


def all_settings():
    with db() as conn:
        return {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings")}


def log(level, message, phone=None):
    print("[%s] %s %s" % (level, mask_phone(phone) if phone else "", message), flush=True)
    try:
        with db() as conn:
            conn.execute("INSERT INTO logs(ts, level, phone, message) VALUES(?,?,?,?)",
                         (int(time.time()), level, phone, message[:2000]))
            conn.execute("DELETE FROM logs WHERE id < (SELECT MAX(id) FROM logs) - 2000")
    except Exception:
        pass


def mask_phone(phone):
    phone = str(phone or "")
    if len(phone) >= 7:
        return phone[:3] + "****" + phone[-4:]
    return phone


def now():
    return datetime.now(TZ)


def upsert_account(phone, fp, cookie_path, username="", label=""):
    ts = int(time.time())
    with db() as conn:
        row = conn.execute("SELECT phone FROM accounts WHERE phone=?", (phone,)).fetchone()
        if row:
            conn.execute("""UPDATE accounts
                            SET fp=?, cookie_path=?, updated_at=?,
                                username=CASE WHEN ?!='' THEN ? ELSE username END,
                                label=CASE WHEN ?!='' THEN ? ELSE label END
                            WHERE phone=?""",
                         (fp, cookie_path, ts, username, username, label, label, phone))
        else:
            conn.execute("""INSERT INTO accounts(phone, label, cookie_path, fp, created_at,
                                                 updated_at, enabled, username)
                            VALUES(?,?,?,?,?,?,1,?)""",
                         (phone, label, cookie_path, fp, ts, ts, username))


def get_account(phone):
    with db() as conn:
        row = conn.execute("SELECT * FROM accounts WHERE phone=?", (phone,)).fetchone()
    return dict(row) if row else None


def list_accounts(enabled_only=False):
    with db() as conn:
        sql = "SELECT * FROM accounts"
        if enabled_only:
            sql += " WHERE COALESCE(enabled, 1)=1"
        sql += " ORDER BY created_at"
        return [dict(r) for r in conn.execute(sql)]


def account_public(acc):
    return {
        "phone": acc["phone"],
        "username": acc.get("username") or "",
        "label": acc.get("label") or mask_phone(acc["phone"]),
        "lng": acc.get("lng"),
        "lat": acc.get("lat"),
        "updated_at": acc.get("updated_at"),
        "last_check": acc.get("last_check"),
        "last_error": acc.get("last_error") or "",
        "enabled": int(acc.get("enabled") if acc.get("enabled") is not None else 1),
    }


def castgc_info(acc):
    path = acc.get("cookie_path")
    if not path or not os.path.exists(path):
        return None, False
    try:
        jar = http.cookiejar.LWPCookieJar(path)
        jar.load(ignore_discard=True, ignore_expires=True)
        for c in jar:
            if c.name == "CASTGC":
                return c.expires, True
    except Exception:
        pass
    return None, False


def get_last_sign(phone):
    with db() as conn:
        row = conn.execute("SELECT * FROM last_sign WHERE phone=?", (phone,)).fetchone()
    return dict(row) if row else None


def save_last_sign(phone, task_name, sign_time, lng, lat, address,
                   photo_url, photo_path, sign_mode, source="manual"):
    with db() as conn:
        conn.execute("""INSERT OR REPLACE INTO last_sign
            (phone, task_name, sign_time, sign_date, lng, lat, address,
             photo_url, photo_path, sign_mode, source, updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                     (phone, task_name, sign_time, str(sign_time)[:10],
                      lng, lat, address, photo_url, photo_path,
                      sign_mode, source, int(time.time())))


def get_job_state(key):
    with db() as conn:
        row = conn.execute("SELECT value FROM job_state WHERE key=?", (key,)).fetchone()
    return row["value"] if row else ""


def set_job_state(key, value):
    with db() as conn:
        conn.execute("INSERT OR REPLACE INTO job_state(key, value) VALUES(?,?)",
                     (key, value))


def photo_root():
    return all_settings().get("photo_root") or PHOTO_ROOT


def account_photo_dir(acc):
    path = os.path.join(photo_root(), acc["phone"])
    os.makedirs(path, exist_ok=True)
    return path


def auto_yesterday_photo(client, acc, settings=None):
    """账号相册为空时，取最近一条带照片的已签记录（优先昨天）。"""
    settings = settings or all_settings()
    adir = account_photo_dir(acc)
    target = (now().date() - timedelta(days=1)).isoformat()
    auto_path = os.path.join(adir, "_auto_yesterday.jpg")
    meta_path = os.path.join(adir, "_auto.json")
    meta = {}
    if os.path.exists(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
        except Exception:
            meta = {}
    if meta.get("source_date") == target and os.path.exists(auto_path):
        return auto_path, meta

    stats = client.month_stats(target[:7])
    candidates = [x for x in stats.get("signedData") or []
                  if str(x.get("signDate")) <= target]
    candidates.sort(key=lambda x: str(x.get("signDate")), reverse=True)
    for item in candidates[:6]:
        try:
            detail = client.detail(item.get("signInstanceWid"), item.get("signWid"))
        except Exception:
            continue
        url = detail.get("signPhotoUrl")
        if not url:
            continue
        try:
            fdm_core.download_photo(url, auto_path)
        except Exception:
            continue
        meta = {
            "source_date": detail.get("signDate") or item.get("signDate"),
            "source_task": detail.get("taskName") or item.get("taskName"),
            "downloaded_at": int(time.time()),
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        return auto_path, meta
    raise fdm_core.ApiError("账号相册为空，且最近没有带照片的签到记录")


def history_coords(client, fence, limit_per_month=20):
    """往前找手动签过的真实坐标，必须在本次围栏内。"""
    first = now().replace(day=1)
    months = [now().strftime("%Y-%m"),
              (first - timedelta(days=1)).strftime("%Y-%m")]
    for month in months:
        try:
            stats = client.month_stats(month)
        except Exception:
            continue
        items = sorted(stats.get("signedData") or [],
                       key=lambda x: str(x.get("signDate")), reverse=True)
        for item in items[:limit_per_month]:
            try:
                d = client.detail(item.get("signInstanceWid"), item.get("signWid"))
                lng = float(d.get("longitude"))
                lat = float(d.get("latitude"))
            except Exception:
                continue
            if not lng or not lat or d.get("deviceInfoExtVo"):
                continue
            if fdm_core.distance_m(lng, lat, fence["lng"], fence["lat"]) > fence["radius"] * 0.95:
                continue
            return {
                "lng": lng, "lat": lat,
                "address": d.get("signAddress") or "",
                "date": d.get("signDate") or item.get("signDate") or "",
            }
    return None


# ---------- 面板登录 ----------

def login_required(fn):
    from functools import wraps

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("auth"):
            if request.path.startswith("/api/"):
                return jsonify(ok=False, error="未登录面板"), 401
            return redirect("/login")
        return fn(*args, **kwargs)
    return wrapper


@app.post("/api/panel-login")
def api_panel_login():
    data = json_body()
    if not hmac.compare_digest(str(data.get("password", "")), ADMIN_PASSWORD):
        return jsonify(ok=False, error="密码错误"), 401
    session["auth"] = True
    return jsonify(ok=True)


@app.get("/api/panel-session")
def api_panel_session():
    return jsonify(ok=True, authenticated=bool(session.get("auth")))


@app.post("/api/logout")
def api_logout():
    session.clear()
    return jsonify(ok=True)


# ---------- 会话 ----------

def ensure_client(phone):
    acc = get_account(phone)
    if not acc:
        raise fdm_core.AuthError("账号不存在")
    s = fdm_core.new_session(acc["cookie_path"])
    client = fdm_core.FdmClient(s)
    if fdm_core.has_auth_cookie(s) and fdm_core.check_session(client):
        fdm_core.save_session(s, acc["cookie_path"])
        return client, s, acc
    if fdm_core.refresh_session(s, acc["cookie_path"]) and fdm_core.check_session(client):
        fdm_core.save_session(s, acc["cookie_path"])
        return client, s, acc
    raise fdm_core.SessionExpired("会话已失效，请重新登录")


def in_window(begin, end):
    try:
        b = datetime.strptime(begin, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        e = datetime.strptime(end, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    except (TypeError, ValueError):
        return False
    return b <= now() <= e


def parse_hm(value):
    try:
        h, m = str(value).split(":")[:2]
        return int(h), int(m)
    except (ValueError, AttributeError):
        return None


def phone_window(detail):
    """手机签到窗口：IoT 截止到手机签到截止。"""
    base = str(detail.get("singleTaskBeginTime") or "")
    date = base[:10]
    start = detail.get("iotEndTime") or detail.get("rateTaskEndTime")
    if not start and len(base) >= 16:
        start = base[11:16]
    end = detail.get("mobileEndTime")
    if not end and len(str(detail.get("singleTaskEndTime") or "")) >= 16:
        end = str(detail["singleTaskEndTime"])[11:16]
    if not date or not start or not end:
        return None
    return "%s %s" % (date, start), "%s %s" % (date, end)


def gate_state(detail):
    """区分门禁、手动、门禁待同步。"""
    status = str(detail.get("signStatus"))
    device = detail.get("deviceInfoExtVo")
    has_device = bool(device)
    has_location = any(detail.get(k) for k in
                       ("signAddress", "longitude", "latitude", "signPhotoUrl"))
    sign_time = detail.get("signTime")
    if status == "4":
        if has_device or (sign_time and not has_location):
            return "gate"
        return "manual"
    if status == "0":
        if has_device or sign_time or has_location:
            return "pending_gate"
        return "none"
    return "other"


def jitter_point(lng, lat, meters):
    if not meters or meters <= 0:
        return lng, lat
    r = meters * math.sqrt(random.random())
    theta = random.uniform(0, 2 * math.pi)
    dlat = r * math.cos(theta) / 111320.0
    dlng = r * math.sin(theta) / (111320.0 * math.cos(math.radians(lat)) or 1e-9)
    return round(lng + dlng, 6), round(lat + dlat, 6)


def task_rows(datas):
    out = []
    for key, label in (("unSignedTasks", "未签"), ("signedTasks", "已签"),
                       ("registerLeaveTasks", "登记请假")):
        for t in datas.get(key) or []:
            t = dict(t)
            t["_status"] = label
            t["_can_sign"] = False
            t["_display_status"] = label
            t["_gate"] = ""
            out.append(t)
    return out


# ---------- 通知 ----------

def should_notify(phone, kind, ref, cooldown):
    with db() as conn:
        row = conn.execute("""SELECT 1 FROM notify_log
                              WHERE phone=? AND kind=? AND ref=? AND sent_at>?""",
                           (phone, kind, ref, int(time.time()) - cooldown)).fetchone()
    return row is None


def mark_notified(phone, kind, ref):
    with db() as conn:
        conn.execute("INSERT INTO notify_log(phone, kind, ref, sent_at) VALUES(?,?,?,?)",
                     (phone, kind, ref, int(time.time())))
        conn.execute("DELETE FROM notify_log WHERE sent_at < ?", (int(time.time()) - 30 * 86400,))


def notify_event(phone, kind, ref, title, content, cooldown):
    settings = all_settings()
    if settings.get("pushplus_enabled") != "1":
        return
    if kind == "success" and settings.get("notify_success") != "1":
        return
    if kind == "fail" and settings.get("notify_fail") != "1":
        return
    if kind == "expire" and settings.get("notify_expire") != "1":
        return
    if not should_notify(phone, kind, ref, cooldown):
        return
    token = settings.get("pushplus_token", "")
    if not token:
        return
    try:
        send_pushplus(token, title, content)
        mark_notified(phone, kind, ref)
        log("INFO", "通知已发送: %s" % title, phone)
    except NotifyError as e:
        log("WARN", "通知发送失败: %s" % e, phone)


def notify_expired(phone, reason=""):
    notify_event(phone, "expire", "session",
                 "[辅导猫] 登录已失效",
                 "账号：%s\n原因：%s\n请打开面板重新登录。" % (mask_phone(phone), reason or "会话过期"),
                 cooldown=6 * 3600)


def notify_gate_success(phone, detail, sign_instance_wid):
    device = detail.get("deviceInfoExtVo") or {}
    device_name = " / ".join(
        str(v) for v in (device.get("deviceFactoryName"), device.get("deviceName")) if v
    )
    content = "账号：%s\n任务：%s\n时间：%s\n方式：门禁自动签到" % (
        mask_phone(phone),
        detail.get("taskName") or "查寝",
        detail.get("signTime") or now().strftime("%Y-%m-%d %H:%M"),
    )
    if device_name:
        content += "\n设备：%s" % device_name
    notify_event(phone, "success", str(sign_instance_wid),
                 "[辅导猫] 签到成功（门禁）", content, cooldown=12 * 3600)


# ---------- 签到 ----------

def sign_task(client, acc, sign_instance_wid, sign_wid, source="manual"):
    phone = acc["phone"]
    settings = all_settings()
    detail = client.detail(sign_instance_wid, sign_wid)
    task_name = detail.get("taskName") or "查寝"
    status = str(detail.get("signStatus"))
    gate = gate_state(detail)
    if status == "4":
        if gate == "gate":
            log("INFO", "门禁已自动签到，跳过", phone)
            notify_gate_success(phone, detail, sign_instance_wid)
            return {"ok": True, "gate": True, "already": True, "task": task_name,
                    "message": "门禁已自动签到，跳过"}
        return {"ok": True, "already": True, "task": task_name,
                "message": "任务已是已签状态"}
    if status != "0":
        return {"ok": True, "already": True, "task": task_name,
                "message": "任务状态为 %s，跳过" % status}
    if gate == "pending_gate":
        log("WARN", "门禁记录已存在但状态未同步，跳过", phone)
        return {"ok": False, "gate": True, "pending": True, "task": task_name,
                "message": "门禁记录已存在但状态未同步，跳过"}

    win = phone_window(detail)
    if not win:
        return {"ok": False, "task": task_name, "message": "无法确定手机签到窗口"}
    if not in_window(*win):
        return {"ok": False, "task": task_name,
                "message": "不在手机签到时段（%s - %s）" % win, "window": win,
                "early": True}

    mode = int(str(detail.get("signMode") or 0))
    if mode in (1, 2, 4, 5):
        return {"ok": False, "task": task_name,
                "message": "该任务需要扫码/NFC，无法自动提交"}

    if mode == 3 and gate == "none":
        wait = int(settings.get("gate_recheck_seconds") or 0)
        key = "gate_recheck:%s:%s" % (now().strftime("%Y-%m-%d"), sign_instance_wid)
        if wait > 0 and get_job_state(key) != "1":
            set_job_state(key, "1")
            log("INFO", "门禁复核等待 %d 秒后再提交" % wait, phone)
            time.sleep(wait)
            detail = client.detail(sign_instance_wid, sign_wid)
            status = str(detail.get("signStatus"))
            gate = gate_state(detail)
            if status == "4":
                message = "门禁已自动签到，跳过" if gate == "gate" else "任务已是已签状态"
                log("INFO", message, phone)
                if gate == "gate":
                    notify_gate_success(phone, detail, sign_instance_wid)
                return {"ok": True, "gate": gate == "gate", "already": True,
                        "task": task_name, "message": message}
            if gate == "pending_gate":
                log("WARN", "门禁记录已存在但状态未同步，跳过", phone)
                return {"ok": False, "gate": True, "pending": True,
                        "task": task_name, "message": "门禁记录已存在但状态未同步，跳过"}
            win2 = phone_window(detail)
            if not win2 or not in_window(*win2):
                return {"ok": False, "task": task_name,
                        "message": "复核后已超出手机签到时段", "early": True}

    fences = []
    for p in detail.get("signPlaceSelected") or []:
        try:
            fences.append({"lng": float(p["longitude"]), "lat": float(p["latitude"]),
                           "radius": float(p.get("radius") or 0),
                           "address": p.get("address", "")})
        except (KeyError, TypeError, ValueError):
            pass
    if not fences:
        return {"ok": False, "task": task_name, "message": "任务没有签到范围"}
    fence = fences[0]

    last = get_last_sign(phone)
    lng = lat = None
    use_last_coords = settings.get("use_last_coords") == "1"
    if use_last_coords and last and last.get("lng") and last.get("lat"):
        lng, lat = float(last["lng"]), float(last["lat"])
    if use_last_coords and (not lng or not lat or
                            fdm_core.distance_m(lng, lat, fence["lng"], fence["lat"]) > fence["radius"] * 0.95):
        hist = history_coords(client, fence)
        if hist:
            lng, lat = hist["lng"], hist["lat"]
            log("INFO", "沿用 %s 的历史坐标 %.6f,%.6f" % (
                hist.get("date") or "更早记录", lng, lat), phone)
    if not lng or not lat:
        lng = acc.get("lng") or float(settings.get("default_lng") or 0)
        lat = acc.get("lat") or float(settings.get("default_lat") or 0)
    if not lng or not lat or fdm_core.distance_m(lng, lat, fence["lng"], fence["lat"]) > fence["radius"] * 0.95:
        lng, lat = fdm_core.random_point(fence)
    jitter_m = float(settings.get("coord_jitter_m") or 0)
    if jitter_m > 0:
        jlng, jlat = jitter_point(lng, lat, jitter_m)
        if fdm_core.distance_m(jlng, jlat, fence["lng"], fence["lat"]) <= fence["radius"] * 0.95:
            lng, lat = jlng, jlat

    pdir = account_photo_dir(acc)
    photo_url = ""
    photo_path = ""
    if str(detail.get("isPhoto", "0")) == "1":
        path = None
        if settings.get("use_last_photo") == "1" and last:
            last_path = last.get("photo_path")
            if last_path and os.path.exists(last_path):
                path = last_path
            elif last.get("photo_url"):
                try:
                    path = os.path.join(pdir, "_last_sign.jpg")
                    fdm_core.download_photo(last["photo_url"], path)
                except Exception:
                    path = None
        if not path and fdm_core.user_photo_files(pdir):
            path = fdm_core.pick_photo(pdir, settings.get("photo_mode", "random"),
                                       settings.get("photo_fixed", ""))
        if not path:
            path, meta = auto_yesterday_photo(client, acc, settings)
            log("INFO", "账号相册为空，沿用 %s 的照片" % meta.get("source_date"), phone)
        photo_path = path
        photo_url = client.upload_photo(fdm_core.prepare_photo(path))
        log("INFO", "照片已上传: %s" % os.path.basename(path), phone)

    try:
        if client.check_validation():
            log("INFO", "风控验证通过", phone)
        else:
            log("WARN", "风控验证未通过，尝试空 ticket 提交", phone)
    except fdm_core.ApiError as e:
        log("WARN", "风控探测失败: %s" % e, phone)

    client.submit_sign(sign_instance_wid, lng, lat, photo_url, fence["address"])
    datas = client.today_tasks()
    signed = None
    for t in datas.get("signedTasks") or []:
        if str(t.get("signInstanceWid")) == str(sign_instance_wid):
            signed = t
            break
    if not signed:
        return {"ok": False, "task": task_name, "message": "提交后未查到已签记录"}

    sign_ts = now().strftime("%Y-%m-%d %H:%M")
    save_last_sign(phone, task_name, sign_ts, lng, lat, fence["address"],
                   photo_url, photo_path, mode, source)
    log("INFO", "签到成功: %s %.6f,%.6f" % (task_name, lng, lat), phone)
    notify_event(phone, "success", str(sign_instance_wid),
                 "[辅导猫] 签到成功",
                 "账号：%s\n任务：%s\n时间：%s\n位置：%s" % (
                     mask_phone(phone), task_name, sign_ts, fence["address"]),
                 cooldown=12 * 3600)
    return {"ok": True, "task": task_name, "signTime": sign_ts,
            "address": fence["address"], "lng": lng, "lat": lat}


def run_account(phone, source="schedule"):
    acc = get_account(phone)
    if not acc:
        return {"ok": False, "message": "账号不存在"}
    settings = all_settings()
    jitter = int(settings.get("jitter_max") or 0)
    if source == "schedule" and jitter > 0:
        delay = random.randint(0, jitter)
        if delay:
            log("INFO", "随机延迟 %d 秒" % delay, phone)
            time.sleep(delay)
    try:
        client, s, acc = ensure_client(phone)
    except fdm_core.SessionExpired as e:
        with db() as conn:
            conn.execute("UPDATE accounts SET last_error=? WHERE phone=?", (str(e), phone))
        notify_expired(phone, str(e))
        return {"ok": False, "message": str(e)}
    except Exception as e:
        log("ERROR", "会话检查失败: %s" % e, phone)
        return {"ok": False, "message": str(e)}

    try:
        datas = client.today_tasks()
    except fdm_core.SessionExpired as e:
        notify_expired(phone, str(e))
        return {"ok": False, "message": str(e)}
    except fdm_core.ApiError as e:
        log("ERROR", "查询任务失败: %s" % e, phone)
        return {"ok": False, "message": str(e)}

    for t in datas.get("signedTasks") or []:
        try:
            detail = client.detail(t.get("signInstanceWid"), t.get("signWid"))
            if gate_state(detail) == "gate":
                notify_gate_success(phone, detail, t.get("signInstanceWid"))
        except Exception as e:
            log("WARN", "检查门禁签到状态失败: %s" % e, phone)

    results = []
    pending = list(datas.get("unSignedTasks") or []) + list(datas.get("registerLeaveTasks") or [])
    for t in pending:
        if not in_window(str(t.get("singleTaskBeginTime", "")),
                         str(t.get("singleTaskEndTime", ""))):
            continue
        try:
            r = sign_task(client, acc, t.get("signInstanceWid"), t.get("signWid"), source)
        except fdm_core.SessionExpired as e:
            notify_expired(phone, str(e))
            return {"ok": False, "message": str(e), "results": results}
        except Exception as e:
            log("ERROR", "签到失败: %s" % e, phone)
            notify_event(phone, "fail", str(t.get("signInstanceWid")),
                         "[辅导猫] 签到失败",
                         "账号：%s\n任务：%s\n原因：%s" % (
                             mask_phone(phone), t.get("taskName"), str(e)[:300]),
                         cooldown=3600)
            results.append({"ok": False, "task": t.get("taskName"), "message": str(e)})
            continue
        results.append(r)
        if r.get("gate"):
            log("INFO", str(r.get("message") or "门禁已处理"), phone)
        elif not r.get("ok") and not r.get("already") and not r.get("early"):
            notify_event(phone, "fail", str(t.get("signInstanceWid")),
                         "[辅导猫] 签到失败",
                         "账号：%s\n任务：%s\n原因：%s" % (
                             mask_phone(phone), r.get("task"), r.get("message")),
                         cooldown=3600)

    ts = int(time.time())
    with db() as conn:
        conn.execute("UPDATE accounts SET last_check=?, last_error='' WHERE phone=?", (ts, phone))
    log("INFO", "检查完成，可签任务 %d 个" % len(results), phone)
    return {"ok": True, "results": results}


def run_all_accounts():
    if all_settings().get("schedule_enabled") != "1":
        return False
    if not _run_lock.acquire(blocking=False):
        log("WARN", "已有任务在运行，跳过本轮")
        return False
    try:
        for acc in list_accounts(enabled_only=True):
            try:
                run_account(acc["phone"], source="schedule")
            except Exception as e:
                log("ERROR", "定时任务异常: %s" % e, acc["phone"])
        return True
    finally:
        _run_lock.release()


def warmup_accounts():
    if all_settings().get("schedule_enabled") != "1":
        return
    if not _run_lock.acquire(blocking=False):
        log("WARN", "预热时已有任务在运行，跳过")
        return
    try:
        for acc in list_accounts(enabled_only=True):
            phone = acc["phone"]
            try:
                ensure_client(phone)
                log("INFO", "预热：会话有效", phone)
            except fdm_core.SessionExpired as e:
                notify_expired(phone, str(e))
                log("WARN", "预热：会话失效，已通知", phone)
            except Exception as e:
                log("WARN", "预热失败: %s" % e, phone)
    finally:
        _run_lock.release()


def scheduler_test_push():
    """由后台调度器执行的一次性测试推送。"""
    accounts = list_accounts(enabled_only=True)
    phone = accounts[0]["phone"] if accounts else ""
    notify_event(phone, "test", "scheduler-%d" % int(time.time()),
                 "[辅导猫] 定时任务测试",
                 "这条消息由面板后台定时任务发送。\n时间：%s" % now().strftime("%Y-%m-%d %H:%M:%S"),
                 cooldown=0)
    log("INFO", "定时任务测试推送已执行", phone or None)


def tick_job():
    """每分钟检查预热/签到时间，按设置动态执行。"""
    settings = all_settings()
    if settings.get("schedule_enabled") != "1":
        return
    cur = now()
    today = cur.strftime("%Y-%m-%d")
    hm = cur.strftime("%H:%M")

    warm = settings.get("warmup_time") or "22:00"
    if hm == warm and get_job_state("warmup") != today:
        set_job_state("warmup", today)
        warmup_accounts()

    start = parse_hm(settings.get("sign_time") or "22:30")
    until = parse_hm(settings.get("retry_until") or "23:40")
    if not start or not until:
        return
    start_dt = cur.replace(hour=start[0], minute=start[1], second=0, microsecond=0)
    until_dt = cur.replace(hour=until[0], minute=until[1], second=0, microsecond=0)
    if start_dt <= cur <= until_dt:
        interval = max(1, int(settings.get("retry_interval") or 10))
        minutes = int((cur - start_dt).total_seconds() // 60)
        if minutes % interval == 0:
            slot = today + " " + hm
            if get_job_state("sign_slot") != slot:
                set_job_state("sign_slot", slot)
                run_all_accounts()


# ---------- 路由 ----------

def json_body():
    return request.get_json(silent=True) or {}


@app.get("/api/accounts")
@login_required
def api_accounts():
    accounts = []
    for acc in list_accounts():
        pub = account_public(acc)
        pub["castgc_expires"], pub["castgc_present"] = castgc_info(acc)
        accounts.append(pub)
    return jsonify(ok=True, accounts=accounts)


@app.post("/api/accounts/<phone>")
@login_required
def api_account_update(phone):
    acc = get_account(phone)
    if not acc:
        return jsonify(ok=False, error="账号不存在"), 404
    data = json_body()
    label = str(data.get("label", acc.get("label") or ""))[:40]
    enabled = 1 if data.get("enabled", acc.get("enabled", 1)) in (1, "1", True) else 0
    lng = data.get("lng", acc.get("lng"))
    lat = data.get("lat", acc.get("lat"))
    try:
        lng = float(lng) if lng not in (None, "") else None
        lat = float(lat) if lat not in (None, "") else None
    except (TypeError, ValueError):
        return jsonify(ok=False, error="坐标格式不正确"), 400
    with db() as conn:
        conn.execute("UPDATE accounts SET label=?, enabled=?, lng=?, lat=? WHERE phone=?",
                     (label, enabled, lng, lat, phone))
    return jsonify(ok=True, account=account_public(get_account(phone)))


@app.delete("/api/accounts/<phone>")
@login_required
def api_account_delete(phone):
    acc = get_account(phone)
    if not acc:
        return jsonify(ok=False, error="账号不存在"), 404
    data = json_body()
    with db() as conn:
        conn.execute("DELETE FROM accounts WHERE phone=?", (phone,))
        conn.execute("DELETE FROM last_sign WHERE phone=?", (phone,))
        conn.execute("DELETE FROM login_states WHERE phone=?", (phone,))
    cookie_path = acc.get("cookie_path")
    if cookie_path and os.path.exists(cookie_path):
        try:
            os.remove(cookie_path)
        except OSError:
            pass
    if data.get("photos"):
        pdir = os.path.join(photo_root(), phone)
        root = os.path.abspath(photo_root())
        if os.path.abspath(pdir).startswith(root + os.sep) and os.path.isdir(pdir):
            shutil.rmtree(pdir, ignore_errors=True)
    log("INFO", "账号已删除", phone)
    return jsonify(ok=True)


@app.post("/api/run_all")
@login_required
def api_run_all():
    if not _run_lock.acquire(blocking=False):
        return jsonify(ok=False, error="已有任务在运行"), 409
    try:
        results = []
        for acc in list_accounts(enabled_only=True):
            phone = acc["phone"]
            try:
                r = run_account(phone, source="manual")
                results.append({"phone": phone, "label": acc.get("label") or mask_phone(phone),
                                **r})
            except Exception as e:
                results.append({"phone": phone, "label": acc.get("label") or mask_phone(phone),
                                "ok": False, "message": str(e)})
        return jsonify(ok=True, results=results)
    finally:
        _run_lock.release()


@app.post("/api/login/password/send")
@login_required
def api_password_send():
    data = json_body()
    phone = str(data.get("phone", "")).strip()
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if phone and not re.fullmatch(r"1\d{10}", phone):
        return jsonify(ok=False, error="手机号格式不正确"), 400
    if not username or not password:
        return jsonify(ok=False, error="学号和密码不能为空"), 400
    key = phone or username
    with db() as conn:
        row = conn.execute("SELECT created_at FROM login_states WHERE phone=?", (key,)).fetchone()
    if row and int(time.time()) - int(row["created_at"]) < 60:
        return jsonify(ok=False, error="60 秒内已发过验证码，请稍后再试"), 429
    acc = get_account(key)
    cas = fdm_core.CasPasswordLogin(username, key, fp=(acc or {}).get("fp"))
    try:
        cas.begin()
        encrypted = cas.encrypt_password(password)
        detect = cas.detect(encrypted)
        mfa_state = detect.get("state") or ""
        if not detect.get("need"):
            s = cas.submit(encrypted, "")
            cookie_path = os.path.join(COOKIE_DIR, key + ".txt")
            fdm_core.save_session(s, cookie_path)
            upsert_account(key, cas.fp, cookie_path, username,
                           label=username if key == username else "")
            fdm_core.refresh_session(s, cookie_path)
            valid = fdm_core.check_session(fdm_core.FdmClient(s))
            fdm_core.save_session(s, cookie_path)
            return jsonify(ok=True, need_mfa=False, valid=valid,
                           message="登录成功" if valid else "登录成功，但会话验证未通过")
        info = cas.init_securephone(mfa_state)
        gid = info.get("gid")
        if not gid:
            return jsonify(ok=False, error="没有拿到安全手机 gid"), 400
        masked = info.get("securePhone") or ""
        if phone and masked:
            m = re.search(r"(\d{4})$", masked)
            if m and phone[-4:] != m.group(1):
                return jsonify(ok=False, error=(
                    "CAS 绑定的安全手机是 %s，与输入手机号不一致；"
                    "请留空让 CAS 自动识别，或输入该号码" % masked)), 400
        cas.send_securephone_code(gid)
    except (fdm_core.ApiError, fdm_core.AuthError) as e:
        log("WARN", "密码登录发码失败: %s" % e, key)
        return jsonify(ok=False, error=str(e)), 400
    state = cas.export_state(encrypted, mfa_state, gid)
    with db() as conn:
        conn.execute("INSERT OR REPLACE INTO login_states(phone, state, created_at) VALUES(?,?,?)",
                     (key, json.dumps(state, ensure_ascii=False), int(time.time())))
    log("INFO", "密码登录验证码已发送到 %s（学号 %s）" % (
        info.get("securePhone") or mask_phone(key), username), key)
    return jsonify(ok=True, need_mfa=True,
                   phone=info.get("securePhone") or mask_phone(key),
                   account_key=key,
                   message="验证码已发送")


@app.post("/api/login/password/submit")
@login_required
def api_password_submit():
    data = json_body()
    phone = str(data.get("phone", "")).strip()
    username = str(data.get("username", "")).strip()
    code = str(data.get("code", "")).strip()
    if (phone and not re.fullmatch(r"1\d{10}", phone)) or not re.fullmatch(r"\d{4,8}", code):
        return jsonify(ok=False, error="手机号或验证码格式不正确"), 400
    key = phone or username
    with db() as conn:
        row = conn.execute("SELECT state, created_at FROM login_states WHERE phone=?",
                           (key,)).fetchone()
    if not row:
        return jsonify(ok=False, error="请先发送验证码"), 400
    if int(time.time()) - int(row["created_at"]) > 600:
        return jsonify(ok=False, error="验证码请求已超过 10 分钟，请重新发送"), 410
    state = json.loads(row["state"])
    if state.get("mode") != "password" or state.get("username") != username:
        return jsonify(ok=False, error="登录状态不匹配，请重新发送验证码"), 400
    cas = fdm_core.CasPasswordLogin.from_state(state)
    try:
        cas.verify_securephone_code(state["gid"], code)
        s = cas.submit(state["encrypted_password"], state.get("mfa_state") or "")
    except (fdm_core.ApiError, fdm_core.AuthError) as e:
        log("WARN", "密码登录失败: %s" % e, key)
        return jsonify(ok=False, error=str(e)), 400
    cookie_path = os.path.join(COOKIE_DIR, key + ".txt")
    fdm_core.save_session(s, cookie_path)
    upsert_account(key, cas.fp, cookie_path, username,
                   label=username if key == username else "")
    with db() as conn:
        conn.execute("DELETE FROM login_states WHERE phone=?", (key,))
    valid = False
    try:
        if not fdm_core.check_session(fdm_core.FdmClient(s)):
            fdm_core.refresh_session(s, cookie_path)
        valid = fdm_core.check_session(fdm_core.FdmClient(s))
    except Exception:
        pass
    fdm_core.save_session(s, cookie_path)
    log("INFO", "密码登录成功，会话%s" % ("有效" if valid else "待验证"), key)
    return jsonify(ok=True, phone=key, account_key=key, valid=valid,
                   message="登录成功" if valid else "登录成功，但会话验证未通过")


@app.get("/api/status")
@login_required
def api_status():
    phone = request.args.get("phone", "")
    try:
        client, s, acc = ensure_client(phone)
        datas = client.month_stats(now().strftime("%Y-%m"))
    except fdm_core.SessionExpired as e:
        return jsonify(ok=True, valid=False, error=str(e))
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 400
    return jsonify(ok=True, valid=True, account=account_public(acc),
                   stu=datas.get("stuInfo"), month=datas)


@app.get("/api/last_sign")
@login_required
def api_last_sign():
    phone = request.args.get("phone", "")
    row = get_last_sign(phone)
    if not row:
        return jsonify(ok=True, last=None)
    return jsonify(ok=True, last={
        "task_name": row.get("task_name"),
        "sign_time": row.get("sign_time"),
        "sign_date": row.get("sign_date"),
        "lng": row.get("lng"),
        "lat": row.get("lat"),
        "address": row.get("address"),
        "source": row.get("source"),
        "has_photo": bool(row.get("photo_path") or row.get("photo_url")),
        "photo_name": os.path.basename(row.get("photo_path") or ""),
    })


@app.get("/api/tasks")
@login_required
def api_tasks():
    phone = request.args.get("phone", "")
    try:
        client, s, acc = ensure_client(phone)
        datas = client.today_tasks()
    except fdm_core.SessionExpired as e:
        return jsonify(ok=False, expired=True, error=str(e)), 401
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 400
    rows = task_rows(datas)
    for t in rows:
        try:
            detail = client.detail(t.get("signInstanceWid"), t.get("signWid"))
            win = phone_window(detail)
            gate = gate_state(detail)
            t["_phone_start"] = win[0] if win else ""
            t["_phone_end"] = win[1] if win else ""
            t["_gate"] = gate
            if t["_status"] == "已签":
                t["_display_status"] = "已签（门禁）" if gate == "gate" else "已签（手动）"
            elif gate == "pending_gate":
                t["_display_status"] = "门禁同步中"
            elif t["_status"] == "未签":
                t["_display_status"] = "未签"
                t["_can_sign"] = bool(win and in_window(*win))
        except Exception:
            t["_display_status"] = t["_status"]
    return jsonify(ok=True, tasks=rows, serverTime=now().strftime("%Y-%m-%d %H:%M:%S"))


@app.post("/api/sign")
@login_required
def api_sign():
    data = json_body()
    phone = str(data.get("phone", ""))
    wid = data.get("signInstanceWid")
    sign_wid = data.get("signWid")
    if not wid:
        return jsonify(ok=False, error="缺少任务参数"), 400
    try:
        client, s, acc = ensure_client(phone)
        result = sign_task(client, acc, wid, sign_wid, source="manual")
    except fdm_core.SessionExpired as e:
        return jsonify(ok=False, expired=True, error=str(e)), 401
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 400
    return jsonify(ok=bool(result.get("ok")), result=result,
                   error=None if result.get("ok") else result.get("message"))


@app.post("/api/run")
@login_required
def api_run():
    data = json_body()
    phone = str(data.get("phone", ""))
    if not _run_lock.acquire(blocking=False):
        return jsonify(ok=False, error="已有任务在运行"), 409
    try:
        return jsonify(run_account(phone, source="manual"))
    finally:
        _run_lock.release()


@app.get("/api/history")
@login_required
def api_history():
    phone = request.args.get("phone", "")
    month = request.args.get("month") or now().strftime("%Y-%m")
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        return jsonify(ok=False, error="月份格式应为 YYYY-MM"), 400
    try:
        client, s, acc = ensure_client(phone)
        stats = client.month_stats(month)
        rows = client.month_rows(month)
    except fdm_core.SessionExpired as e:
        return jsonify(ok=False, expired=True, error=str(e)), 401
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 400
    return jsonify(ok=True, month=month, stats=stats, days=(rows.get("rows") or []))


@app.get("/api/history/detail")
@login_required
def api_history_detail():
    phone = request.args.get("phone", "")
    wid = request.args.get("signInstanceWid", "")
    sign_wid = request.args.get("signWid", "")
    if not phone or not wid or not sign_wid:
        return jsonify(ok=False, error="缺少记录参数"), 400
    try:
        client, s, acc = ensure_client(phone)
        detail = client.detail(wid, sign_wid)
    except fdm_core.SessionExpired as e:
        return jsonify(ok=False, expired=True, error=str(e)), 401
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 400
    return jsonify(ok=True, detail=detail)


@app.get("/api/history.csv")
@login_required
def api_history_csv():
    phone = request.args.get("phone", "")
    month = request.args.get("month") or now().strftime("%Y-%m")
    try:
        client, s, acc = ensure_client(phone)
        stats = client.month_stats(month)
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 400
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["日期", "状态", "任务", "迟到", "异常位置", "signInstanceWid", "signWid"])
    for key, label in (("signedData", "已签"), ("unSignedData", "未签"),
                       ("leaveData", "请假"), ("registerLeaveData", "登记请假")):
        for x in stats.get(key) or []:
            w.writerow([x.get("signDate"), label, x.get("taskName"),
                        x.get("late") if x.get("late") is not None else x.get("isLate"),
                        x.get("isMalposition"), x.get("signInstanceWid"), x.get("signWid")])
    data = "\ufeff" + buf.getvalue()
    return Response(data, mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition":
                             "attachment; filename=attendance_%s.csv" % month})


@app.get("/api/settings")
@login_required
def api_settings_get():
    current = all_settings()
    s = {k: current.get(k, v) for k, v in DEFAULT_SETTINGS.items()}
    token = s.get("pushplus_token", "")
    s["pushplus_token"] = ("****" + token[-4:]) if token else ""
    s["pushplus_configured"] = bool(token)
    return jsonify(ok=True, settings=s)


@app.post("/api/settings")
@login_required
def api_settings_save():
    data = json_body()
    allowed = set(DEFAULT_SETTINGS.keys())
    for k, v in data.items():
        if k not in allowed:
            continue
        if k == "pushplus_token" and (not v or str(v).startswith("****")):
            continue
        set_setting(k, "1" if v is True else "0" if v is False else str(v))
    return jsonify(ok=True)


@app.post("/api/notify/test")
@login_required
def api_notify_test():
    s = all_settings()
    if s.get("pushplus_enabled") != "1":
        return jsonify(ok=False, error="PushPlus 未启用"), 400
    try:
        send_pushplus(s.get("pushplus_token", ""),
                      "[辅导猫] 测试通知",
                      "面板通知配置正常。\n时间：%s" % now().strftime("%Y-%m-%d %H:%M"))
    except NotifyError as e:
        return jsonify(ok=False, error=str(e)), 400
    return jsonify(ok=True)


@app.post("/api/scheduler/test-push")
@login_required
def api_scheduler_test_push():
    if _scheduler is None:
        return jsonify(ok=False, error="定时任务未启动"), 400
    run_at = now() + timedelta(seconds=15)
    job = _scheduler.add_job(
        scheduler_test_push, "date", run_date=run_at,
        id="fdm-test-push", replace_existing=True, misfire_grace_time=120)
    log("INFO", "已安排定时测试推送：%s" % run_at.strftime("%H:%M:%S"))
    return jsonify(ok=True, run_at=run_at.strftime("%Y-%m-%d %H:%M:%S"),
                   job_id=job.id)


@app.get("/api/photos")
@login_required
def api_photos():
    phone = request.args.get("phone", "")
    acc = get_account(phone)
    if not acc:
        return jsonify(ok=True, dir="", photos=[], auto=None)
    pdir = account_photo_dir(acc)
    files = [os.path.basename(p) for p in fdm_core.user_photo_files(pdir)]
    auto = None
    auto_path = os.path.join(pdir, "_auto_yesterday.jpg")
    if os.path.exists(auto_path):
        meta = {}
        meta_path = os.path.join(pdir, "_auto.json")
        if os.path.exists(meta_path):
            try:
                with open(meta_path, encoding="utf-8") as f:
                    meta = json.load(f)
            except Exception:
                meta = {}
        auto = {"name": "_auto_yesterday.jpg", "meta": meta}
    return jsonify(ok=True, dir=pdir, photos=files, auto=auto)


@app.post("/api/photos")
@login_required
def api_photo_upload():
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify(ok=False, error="没有文件"), 400
    phone = request.form.get("phone") or request.args.get("phone", "")
    acc = get_account(phone)
    if not acc:
        return jsonify(ok=False, error="请先选择账号"), 400
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in fdm_core.PHOTO_EXTS:
        return jsonify(ok=False, error="只支持 jpg/png/webp/bmp"), 400
    pdir = account_photo_dir(acc)
    name = uuid.uuid4().hex[:12] + ext
    f.save(os.path.join(pdir, name))
    return jsonify(ok=True, name=name)


@app.post("/api/photos/auto")
@login_required
def api_photo_auto():
    data = json_body()
    phone = str(data.get("phone", ""))
    acc = get_account(phone)
    if not acc:
        return jsonify(ok=False, error="请先选择账号"), 400
    try:
        client, s, acc = ensure_client(phone)
        path, meta = auto_yesterday_photo(client, acc)
    except fdm_core.SessionExpired as e:
        return jsonify(ok=False, expired=True, error=str(e)), 401
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 400
    return jsonify(ok=True, name=os.path.basename(path), meta=meta)


@app.get("/api/logs")
@login_required
def api_logs():
    with db() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT ts, level, phone, message FROM logs ORDER BY id DESC LIMIT 80")]
    for r in rows:
        r["time"] = datetime.fromtimestamp(r["ts"], TZ).strftime("%m-%d %H:%M:%S")
        r["phone"] = mask_phone(r["phone"]) if r.get("phone") else ""
    return jsonify(ok=True, logs=rows)


# ---------- React SPA ----------

@app.get("/")
@app.get("/<path:path>")
def spa(path=""):
    if path.startswith("api/"):
        return jsonify(ok=False, error="Not found"), 404
    target = os.path.join(WEB_DIST, path)
    if path and os.path.isfile(target):
        return send_from_directory(WEB_DIST, path)
    index_file = os.path.join(WEB_DIST, "index.html")
    if not os.path.exists(index_file):
        return "前端尚未构建，请运行 cd web && npm run build", 503
    return send_from_directory(WEB_DIST, "index.html")


# ---------- 启动 ----------

def start_scheduler():
    global _scheduler_lock_handle, _scheduler
    if BackgroundScheduler is None:
        log("WARN", "未安装 apscheduler，定时任务未启动")
        return
    if os.environ.get("FDM_ENABLE_SCHEDULER", "1") != "1":
        return
    lock_handle = None
    try:
        import fcntl
        lock_handle = open(os.path.join(DATA_DIR, "scheduler.lock"), "w")
        fcntl.flock(lock_handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _scheduler_lock_handle = lock_handle
    except ImportError:
        pass
    except OSError:
        log("WARN", "另一个进程已持有调度锁，本进程不启动定时任务")
        return
    scheduler = BackgroundScheduler(timezone=TZ)
    job = scheduler.add_job(tick_job, CronTrigger(minute="*"),
                            id="fdm-tick", max_instances=1, coalesce=True,
                            misfire_grace_time=300)
    scheduler.start()
    _scheduler = scheduler
    s = all_settings()
    next_run = getattr(job, "next_run_time", None)
    log("INFO", "定时任务已启动：预热 %s，签到 %s，重试至 %s（每 %s 分钟）；下次检查 %s" % (
        s.get("warmup_time"), s.get("sign_time"),
        s.get("retry_until"), s.get("retry_interval"),
        next_run.strftime("%m-%d %H:%M") if next_run else "未知"))

    def shutdown():
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass
    atexit.register(shutdown)


init_db()
if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
    start_scheduler()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("FDM_PORT", "8000")), debug=False)
