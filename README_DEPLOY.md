# 兰理工辅导猫签到面板 · 部署说明

目标环境：阿里云 Ubuntu 22.04、2 核 2G。服务只监听 `127.0.0.1:8000`，通过 SSH 隧道访问，不开放公网端口。

## 1. 上传代码

```bash
sudo mkdir -p /opt/fdm
sudo chown -R "$USER":"$USER" /opt/fdm
# 从本机 scp 整个 MAIN 目录内容到 /opt/fdm
```

## 2. 安装 Docker

```bash
sudo apt update
sudo apt install -y docker.io docker-compose
sudo systemctl enable --now docker
```

## 3. 配置

```bash
cd /opt/fdm
cp .env.example .env
nano .env          # 修改 FDM_ADMIN_PASSWORD 和 FDM_SECRET_KEY
mkdir -p pic
```

## 4. 启动

```bash
cd /opt/fdm
sudo docker-compose up -d --build
sudo docker-compose logs -f
```

## 5. SSH 隧道访问

已接入本机 `E:\DeepseekHarness\QQ_Bot\StartTunnel.cmd`：双击后同时转发
`7500`（frp 面板）和 `8000`（签到面板），保持窗口开启即可。

在 Windows 本机：

```powershell
ssh -L 8000:127.0.0.1:8000 root@<服务器公网IP>
```

保持 SSH 窗口不关，浏览器打开：

```text
http://127.0.0.1:8000
```

## 6. 首次使用

1. 用 `.env` 里的面板密码登录
2. 输入学号、密码；手机号可留空，CAS 会自动识别绑定手机
3. 点发送验证码，输入短信码后登录，成功后获取 10 年 CASTGC
4. 在“设置”里填 PushPlus token，点“测试通知”
5. 上传至少一张签到照片
6. 点“立即检查并签到”验证一次；22:20 前手动提交会被拒绝

照片按账号隔离：`/opt/fdm/pic/<账号>/`。某个账号目录为空时，签到会自动取该账号最近一条带照片的签到记录，缓存为 `_auto_yesterday.jpg`。坐标优先回溯历史手动签到。

## 7. 定时任务

- 22:00 预热检查会话；22:30 开始签到；22:40–23:40 每 10 分钟重试
- 手动触发用页面上的“立即检查并签到”
- 会话失效会通过 PushPlus 通知，打开面板重新登录即可
- 调度器每分钟检查一次；设置页「通知」里的「定时任务测试」会在 15 秒后
  由后台调度器发送一条 PushPlus 测试消息，用于验证调度与推送链路

## 8. 常用维护

```bash
sudo docker-compose logs -f          # 看日志
sudo docker-compose restart          # 重启
sudo docker-compose up -d --build    # 更新代码后重建
```

运行数据在 `/opt/fdm/data`：`fdm.db`、`cookies/`；照片在 `/opt/fdm/pic`。

## 9. 安全组

- 只开放 `22`，并限制来源 IP
- 不要开放 `8000`
- 应用只绑定 `127.0.0.1`，只能经 SSH 隧道访问

## 不使用 Docker 时

```bash
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs python3 python3-venv python3-pip
cd /opt/fdm
cd web && npm ci && npm run build && cd ..
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

`/etc/systemd/system/fdm.service`：

```ini
[Unit]
Description=FDM Panel
After=network.target

[Service]
WorkingDirectory=/opt/fdm
Environment=FDM_ADMIN_PASSWORD=change-me
Environment=FDM_SECRET_KEY=change-me
Environment=FDM_DATA_DIR=/opt/fdm/data
ExecStart=/opt/fdm/.venv/bin/gunicorn -w 1 --threads 4 -b 127.0.0.1:8000 --timeout 300 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now fdm
```
