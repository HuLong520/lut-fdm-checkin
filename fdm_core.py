#!/usr/bin/env python3
"""兰理工辅导猫核心：CAS 手机验证码登录、会话续期、签到接口。"""
import http.cookiejar
import io
import base64
import math
import os
import random
import re
import time
import urllib.parse
import uuid

import requests

FDM_BASE = "https://fdm.lut.edu.cn/wec-counselor-attendance-apps"
FDM_ENTRY = FDM_BASE + "/student/mobileStudent/index.html"
FDM_ORIGIN = "https://fdm.lut.edu.cn"
CAS_BASE = "https://cas-paas.lut.edu.cn"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0")
APP_UA = ("Mozilla/5.0 (Linux; Android 16; RMX3800) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/157.0.0.0 Mobile Safari/537.36 "
          "cpdaily/9.9.28 wisedu/9.9.28")
PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")


class AuthError(Exception):
    """会话/登录态失效。"""


class SessionExpired(AuthError):
    """服务端明确返回未登录或跳转登录。"""


class ApiError(Exception):
    """业务或网络错误。"""


def parse_form(html, form_id):
    m = re.search(r'<form[^>]*id="%s".*?</form>' % re.escape(form_id),
                  html, re.S | re.I)
    if not m:
        return {}
    fields = {}
    for tag in re.findall(r"<input[^>]*>", m.group(0), re.I):
        name = re.search(r'name="([^"]+)"', tag)
        if not name:
            continue
        value = re.search(r'value="([^"]*)"', tag)
        fields[name.group(1)] = value.group(1) if value else ""
    return fields


def new_session(cookies_path=None):
    s = requests.Session()
    s.trust_env = os.environ.get("FDM_TRUST_ENV", "0") == "1"
    s.headers.update({"User-Agent": UA})
    if cookies_path and os.path.exists(cookies_path):
        jar = http.cookiejar.LWPCookieJar(cookies_path)
        jar.load(ignore_discard=True, ignore_expires=True)
        for c in jar:
            s.cookies.set_cookie(c)
    return s


def save_session(s, cookies_path):
    os.makedirs(os.path.dirname(cookies_path), exist_ok=True)
    jar = http.cookiejar.LWPCookieJar(cookies_path)
    for c in s.cookies:
        jar.set_cookie(c)
    jar.save(ignore_discard=True, ignore_expires=True)


def has_auth_cookie(s):
    return any(c.name == "MOD_AUTH_CAS" for c in s.cookies)


class FdmClient:
    def __init__(self, session):
        self.s = session

    def api(self, path, body, timeout=25):
        try:
            r = self.s.post(FDM_BASE + path, json=body, timeout=timeout,
                            headers={"X-Requested-With": "XMLHttpRequest"})
        except requests.RequestException as e:
            raise ApiError("网络错误: %s" % e)
        if r.status_code in (301, 302, 303, 307, 308):
            raise SessionExpired("会话失效（HTTP %d）" % r.status_code)
        try:
            obj = r.json()
        except ValueError:
            raise SessionExpired("会话失效（非 JSON 响应）")
        datas = obj.get("datas")
        if isinstance(datas, dict) and str(datas.get("WEC-HASLOGIN")).lower() == "false":
            raise SessionExpired("会话失效（空壳响应）")
        if str(obj.get("code")) != "0":
            msg = obj.get("message") or "操作失败"
            code = str(obj.get("code"))
            if re.fullmatch(r"[0-9A-Fa-f]{32}", code) or any(
                    w in msg for w in ("登录", "权限", "失效")):
                raise SessionExpired(msg)
            raise ApiError(msg)
        return datas if isinstance(datas, dict) else {"_raw": datas}

    def interval_months(self):
        return self.api("/student/attendance/getStuIntervalMonths", {})

    def today_tasks(self):
        return self.api("/student/attendance/getStuAttendacesInOneDay", {})

    def detail(self, sign_instance_wid, sign_wid):
        return self.api("/student/attendance/detailSignInstance", {
            "signInstanceWid": str(sign_instance_wid),
            "signWid": str(sign_wid),
        })

    def check_validation(self):
        d = self.api("/student/attendance/checkValidation",
                     {"deviceId": "", "qrUuid": ""})
        return d.get("validation") is True

    def month_stats(self, month):
        return self.api("/student/attendance/getSignStatisticsInfoByMonth",
                        {"statisticYearMonth": month})

    def month_rows(self, month):
        return self.api("/student/attendance/getStuSignInfosByWeekMonth",
                        {"statisticYearMonth": month})

    def upload_photo(self, jpeg):
        policy = self.api("/student/attendance/getUploadPolicy", {"fileType": 1})
        host = policy.get("host", "")
        form = policy.get("formData") or {}
        if not host or not form:
            raise ApiError("获取上传凭证失败")
        file_name = policy.get("fileName") or "photo"
        content_type = policy.get("contentType") or "image/jpeg"
        files = [(k, (None, str(v))) for k, v in form.items()]
        files.append(("file", (file_name + ".png", jpeg, content_type)))
        try:
            r = requests.post(host, files=files, timeout=90)
        except requests.RequestException as e:
            raise ApiError("照片上传失败: %s" % e)
        if r.status_code >= 300:
            raise ApiError("照片上传失败（HTTP %d）" % r.status_code)
        r2 = self.api("/student/attendance/previewAttachment",
                      {"ossKey": form.get("key", "")})
        url = r2.get("_raw") or r2.get("url") or ""
        if not url:
            raise ApiError("获取照片地址失败")
        return url

    def submit_sign(self, sign_instance_wid, lng, lat, photo_url, position):
        return self.api("/student/attendance/submitSign", {
            "signInstanceWid": str(sign_instance_wid),
            "longitude": lng, "latitude": lat,
            "isMalposition": 0, "abnormalReason": "",
            "signPhotoUrl": photo_url, "position": position,
            "ticket": "", "uaIsCpadaily": False, "deviceId": "",
            "systemName": "", "systemVersion": "", "model": "",
        })


class CasPasswordLogin:
    """复刻今日校园 App：账号密码 + 短信 MFA + trustAgent，换 10 年 CASTGC。"""

    def __init__(self, username, phone, fp=None):
        self.username = username
        self.phone = phone
        self.fp = fp or uuid.uuid4().hex
        self.s = new_session()
        self.cas_url = ""
        self.fm1 = {}

    def begin(self):
        try:
            r = self.s.get(FDM_ENTRY, timeout=25, allow_redirects=True)
        except requests.RequestException as e:
            raise ApiError("网络错误: %s" % e)
        if "cas-paas.lut.edu.cn" not in r.url:
            raise AuthError("未跳转到 CAS 登录页")
        self.cas_url = r.url
        self.fm1 = parse_form(r.text, "fm1")
        if not self.fm1.get("execution"):
            raise AuthError("登录页缺少密码表单或 execution")
        # 页面解析用浏览器 UA；后续 CAS 提交切回今日校园 UA，trustAgent 才会被当成 App 设备
        self.s.headers["User-Agent"] = APP_UA
        return self.fm1

    def encrypt_password(self, password):
        try:
            r = self.s.get(CAS_BASE + "/cas/jwt/publicKey", timeout=20)
        except requests.RequestException as e:
            raise ApiError("获取公钥失败: %s" % e)
        try:
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.primitives.asymmetric import padding
            key = serialization.load_pem_public_key(r.text.encode())
            cipher = key.encrypt(password.encode("utf-8"), padding.PKCS1v15())
            return "__RSA__" + base64.b64encode(cipher).decode()
        except Exception as e:
            raise ApiError("密码加密失败: %s" % e)

    def _ajax_headers(self):
        return {
            "X-Requested-With": "XMLHttpRequest",
            "Origin": CAS_BASE,
            "Referer": self.cas_url,
        }

    def detect(self, encrypted_password):
        try:
            r = self.s.post(CAS_BASE + "/cas/mfa/detect", data={
                "username": self.username,
                "password": encrypted_password,
                "fpVisitorId": self.fp,
            }, headers=self._ajax_headers(), timeout=25)
        except requests.RequestException as e:
            raise ApiError("MFA 探测失败: %s" % e)
        try:
            obj = r.json()
        except ValueError:
            raise ApiError("MFA 探测响应异常")
        if obj.get("code") != 0:
            raise AuthError("账号或密码错误：%s" % (obj.get("message") or obj))
        return obj.get("data") or {}

    def init_securephone(self, state):
        try:
            r = self.s.get(CAS_BASE + "/cas/mfa/initByType/securephone?state=" +
                           urllib.parse.quote(state),
                           headers=self._ajax_headers(), timeout=25)
        except requests.RequestException as e:
            raise ApiError("初始化安全手机失败: %s" % e)
        obj = r.json()
        if obj.get("code") != 0:
            raise ApiError("初始化安全手机失败: %s" % obj.get("message"))
        return obj.get("data") or {}

    def send_securephone_code(self, gid):
        try:
            r = self.s.post(CAS_BASE + "/attest/api/guard/securephone/send",
                            json={"gid": gid}, headers=self._ajax_headers(), timeout=25)
        except requests.RequestException as e:
            raise ApiError("发送验证码失败: %s" % e)
        obj = r.json()
        if obj.get("code") != 0:
            raise ApiError("发送验证码失败: %s" % obj.get("message"))
        return obj

    def verify_securephone_code(self, gid, code):
        try:
            r = self.s.post(CAS_BASE + "/attest/api/guard/securephone/valid",
                            json={"gid": gid, "code": code},
                            headers=self._ajax_headers(), timeout=25)
        except requests.RequestException as e:
            raise ApiError("验证码校验失败: %s" % e)
        obj = r.json()
        data = obj.get("data") or {}
        if obj.get("code") != 0 or data.get("result") != "ok":
            raise AuthError("验证码错误或已过期")
        return data

    def submit(self, encrypted_password, mfa_state):
        data = {k: v for k, v in self.fm1.items()
                if k not in ("submit", "submit1", "rememberMe")}
        data.update({
            "username": self.username,
            "password": encrypted_password,
            "captcha": "",
            "mfaState": mfa_state,
            "currentMenu": "1",
            "failN": "0",
            "_eventId": "submit",
            "geolocation": data.get("geolocation") or "",
            "fpVisitorId": self.fp,
            "trustAgent": "true",
            "submit": "Login1_m",
        })
        try:
            r = self.s.post(self.cas_url, data=data, timeout=30,
                            allow_redirects=False, headers={
                                "X-Requested-With": "com.wisedu.cpdaily",
                                "Origin": CAS_BASE,
                                "Referer": self.cas_url,
                            })
        except requests.RequestException as e:
            raise ApiError("登录提交失败: %s" % e)
        loc = r.headers.get("Location") or ""
        if r.status_code not in (301, 302, 303, 307, 308):
            text = re.sub(r"<[^>]+>", " ", r.text)
            text = re.sub(r"\s+", " ", text).strip()
            raise AuthError("登录未通过：%s" % (text[:200] or "HTTP %d" % r.status_code))
        try:
            self.s.get(loc, timeout=30, allow_redirects=False, headers={
                "cpdailyauthtype": "Login",
                "X-Requested-With": "com.wisedu.cpdaily",
                "User-Agent": APP_UA,
            })
        except requests.RequestException as e:
            raise ApiError("换取会话失败: %s" % e)
        if not has_auth_cookie(self.s) and not any(c.name == "CASTGC" for c in self.s.cookies):
            raise AuthError("登录成功但没有拿到 CASTGC/MOD_AUTH_CAS")
        return self.s

    def export_state(self, encrypted_password, mfa_state, gid):
        cookies = [{"name": c.name, "value": c.value,
                    "domain": c.domain, "path": c.path}
                   for c in self.s.cookies]
        return {
            "mode": "password",
            "username": self.username,
            "phone": self.phone,
            "fp": self.fp,
            "cas_url": self.cas_url,
            "fm1": self.fm1,
            "encrypted_password": encrypted_password,
            "mfa_state": mfa_state,
            "gid": gid,
            "cookies": cookies,
            "created_at": int(time.time()),
        }

    @classmethod
    def from_state(cls, state):
        obj = cls(state["username"], state["phone"], state.get("fp"))
        obj.cas_url = state.get("cas_url", "")
        obj.fm1 = state.get("fm1") or {}
        for c in state.get("cookies") or []:
            obj.s.cookies.set(c["name"], c["value"],
                              domain=c.get("domain"), path=c.get("path") or "/")
        return obj


def refresh_session(session, cookies_path):
    """优先用 CASTGC 静默换 ticket；没有再走 TGC。"""
    # App 登录会下发 10 年有效的 CASTGC，/iap/login 可以直接换 ticket
    try:
        q = urllib.parse.urlencode({"service": FDM_ENTRY})
        r = session.get(FDM_ORIGIN + "/iap/login?" + q,
                        timeout=25, allow_redirects=False)
        loc = r.headers.get("Location") or ""
        if r.status_code in (301, 302, 303, 307, 308) and "ticket=" in loc:
            session.get(loc, timeout=30, allow_redirects=True, headers={
                "cpdailyauthtype": "Login",
                "X-Requested-With": "com.wisedu.cpdaily",
            })
            if has_auth_cookie(session):
                save_session(session, cookies_path)
                return True
    except requests.RequestException:
        pass

    # 旧路径：MOD_AUTH_CAS 失效但 CAS TGC 仍有效
    try:
        r = session.get(FDM_ENTRY, timeout=25, allow_redirects=True)
    except requests.RequestException as e:
        raise ApiError("网络错误: %s" % e)
    if has_auth_cookie(session) and "cas-paas.lut.edu.cn" not in r.url:
        save_session(session, cookies_path)
        return True
    return False


def check_session(client):
    try:
        client.interval_months()
        return True
    except SessionExpired:
        return False


def photo_files(photo_dir):
    if not os.path.isdir(photo_dir):
        return []
    return [os.path.join(photo_dir, f) for f in sorted(os.listdir(photo_dir))
            if f.lower().endswith(PHOTO_EXTS) and not f.startswith(".")]


def user_photo_files(photo_dir):
    """账号目录里用户自己放的照片，排除自动沿用的缓存文件。"""
    return [p for p in photo_files(photo_dir)
            if not os.path.basename(p).startswith("_auto_")]


def pick_photo(photo_dir, mode="random", fixed_name=""):
    files = user_photo_files(photo_dir)
    if not files:
        raise ApiError("照片目录为空")
    if mode == "rotate":
        return files[int(time.strftime("%Y%m%d")) % len(files)]
    if mode == "fixed" and fixed_name:
        path = os.path.join(photo_dir, fixed_name)
        if os.path.exists(path):
            return path
    return random.choice(files)


def download_photo(url, path, timeout=60):
    r = requests.get(url, timeout=timeout)
    if r.status_code != 200 or len(r.content) < 1000:
        raise ApiError("下载历史照片失败（HTTP %d）" % r.status_code)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(r.content)
    return path


def disturb_photo(img):
    import numpy as np
    from PIL import Image

    w, h = img.size
    scale = 0.96 + random.random() * 0.04
    img = img.resize((max(32, int(w * scale)), max(32, int(h * scale))), Image.LANCZOS)

    gamma = 0.95 + random.random() * 0.10
    bright = random.randint(-3, 3)
    lut = [max(0, min(255, int(255 * (i / 255.0) ** gamma + bright))) for i in range(256)]
    img = img.point(lut * 3)

    a = np.asarray(img, dtype=np.float64)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    sigma = (0.6 + random.random() * 0.8) + (0.6 + random.random() * 0.9) * np.sqrt(lum / 255.0 + 0.01)
    common = np.random.normal(0.0, sigma)
    noise = common[..., None] + np.random.normal(0.0, (sigma * 0.3)[..., None])
    return Image.fromarray(np.clip(a + noise, 0, 255).astype(np.uint8))


def prepare_photo(path):
    try:
        from PIL import Image
        img = Image.open(path).convert("RGB")
        img.thumbnail((1600, 1600))
        try:
            img = disturb_photo(img)
        except ImportError:
            pass
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=random.randint(72, 92))
        return buf.getvalue()
    except ImportError:
        with open(path, "rb") as f:
            return f.read()


def random_point(fence):
    lng, lat, radius = fence["lng"], fence["lat"], fence["radius"]
    r = radius * 0.8 * math.sqrt(random.random())
    theta = random.uniform(0, 2 * math.pi)
    dlat = r * math.cos(theta) / 111320.0
    dlng = r * math.sin(theta) / (111320.0 * math.cos(math.radians(lat)) or 1e-9)
    return round(lng + dlng, 6), round(lat + dlat, 6)


def distance_m(lng1, lat1, lng2, lat2):
    dx = (lng2 - lng1) * 111320 * math.cos(math.radians((lat1 + lat2) / 2))
    dy = (lat2 - lat1) * 111320
    return math.hypot(dx, dy)
