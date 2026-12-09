#!/usr/bin/env python3
"""PushPlus 推送。"""
import time

import requests

PUSHPLUS_URL = "https://www.pushplus.plus/send"


class NotifyError(Exception):
    pass


def send_pushplus(token, title, content, retries=2, timeout=10):
    if not token:
        raise NotifyError("未配置 PushPlus token")
    payload = {
        "token": token,
        "title": title,
        "content": content,
        "template": "txt",
    }
    last = None
    for i in range(retries + 1):
        try:
            r = requests.post(PUSHPLUS_URL, json=payload, timeout=timeout)
            try:
                obj = r.json()
            except ValueError:
                raise NotifyError("PushPlus 响应异常（HTTP %d）" % r.status_code)
            if str(obj.get("code")) == "200":
                return obj
            last = obj.get("msg") or obj.get("message") or str(obj)
            raise NotifyError("PushPlus 返回: %s" % last)
        except (requests.RequestException, NotifyError) as e:
            last = e
            if i < retries:
                time.sleep(1.5 * (i + 1))
    raise NotifyError("PushPlus 发送失败: %s" % last)
