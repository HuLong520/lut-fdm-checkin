# 兰理工辅导猫签到面板

兰州理工大学 `fdm.lut.edu.cn` 夜间查寝签到面板。使用学号、密码和短信 MFA 登录，服务端保存长期 CASTGC，自动检查查寝任务、门禁签到状态并完成手机签到，结果通过 PushPlus 推送到微信。

## 功能

- 复刻今日校园 App 的 CAS 登录流程：学号 + 密码 + 短信 MFA
- 登录成功后获取 10 年 `CASTGC`，`MOD_AUTH_CAS` 过期后可静默续期
- 手机号可留空，CAS 自动识别绑定手机；填错会在发码前拦截
- 多账号管理：添加、启停、改名、删除、全部检查
- 22:00 预热检查会话，22:30 开始签到，22:40–23:40 每 10 分钟重试
- 按任务详情识别手机签到窗口（通常 22:20–23:59），避免提前提交
- 识别门禁自动签到（`deviceInfoExtVo`）：门禁完成同样推送签到成功，状态未同步时等待复核
- 坐标优先复用上次快照，其次回溯历史手动签到坐标，最后使用默认坐标
- 照片优先复用上次手动签到照片，其次回溯历史带照片记录
- 签到成功、失败、会话失效通过 PushPlus 推送
- 按月查询签到记录、查看单条完整详情、导出 CSV
- React Admin Dashboard：浅色/深色模式，桌面侧边栏与移动端适配

## 技术栈

**前端**

- React 19 + TypeScript + Vite
- Tailwind CSS v4 + shadcn/ui
- TanStack Query / TanStack Table
- React Router、next-themes、Sonner

**后端**

- Flask + SQLite
- APScheduler
- requests / cryptography
- PushPlus

## Docker 部署

### 1. 准备

- Docker 与 Docker Compose
- 一台可访问 `fdm.lut.edu.cn` 的服务器
- 建议只通过 SSH 隧道访问面板，不向公网开放 `8000`

### 2. 获取代码

```bash
git clone <your-repository-url>
cd <repository-folder>
```

### 3. 配置环境变量

```bash
cp .env.example .env
nano .env
```

至少修改：

```dotenv
FDM_ADMIN_PASSWORD=your-strong-password
FDM_SECRET_KEY=random-long-string
```

### 4. 启动

```bash
docker compose up -d --build
docker compose logs -f
```

如果服务器使用旧版 Compose：

```bash
docker-compose up -d --build
docker-compose logs -f
```

首次构建会安装前端依赖并执行 Vite 构建，然后启动 Flask。

### 5. SSH 隧道访问

服务默认只监听 `127.0.0.1:8000`。在本地执行：

```bash
ssh -L 8000:127.0.0.1:8000 <user>@<server-ip>
```

保持 SSH 连接，浏览器打开：

```text
http://127.0.0.1:8000
```

### 6. 首次使用

1. 使用 `.env` 中的面板密码登录
2. 在概览页点击「添加账号」
3. 输入学号、密码；手机号可留空，由 CAS 自动识别绑定手机
4. 点击「发送验证码」，输入收到的短信验证码
5. 登录成功后账号旁会显示 CASTGC 有效期
6. 在「设置」中填写 PushPlus token，并点击「测试通知」
7. 在「签到照片」中上传至少一张宿舍照片，或直接使用历史照片
8. 点击「立即签到」验证一次；22:20 前提交会被拒绝

## 环境变量

| 变量 | 必填 | 默认值 | 说明 |
|---|---|---|---|
| `FDM_ADMIN_PASSWORD` | 是 | 内置默认值 | 面板登录密码，必须修改 |
| `FDM_SECRET_KEY` | 是 | 随机 | Flask session 密钥 |
| `FDM_DATA_DIR` | 否 | `/data` | 数据库与 Cookie 目录 |
| `FDM_PHOTO_ROOT` | 否 | `/app/pic` | 照片根目录，每账号一个子目录 |
| `FDM_TZ` | 否 | `Asia/Shanghai` | 时区 |
| `FDM_ENABLE_SCHEDULER` | 否 | `1` | 是否启动定时任务 |
| `FDM_SCHEDULE_ENABLED` | 否 | `1` | 定时任务初始开关 |
| `FDM_JITTER_MAX` | 否 | `0` | 定时任务随机延迟上限（秒） |
| `FDM_WARMUP_TIME` | 否 | `22:00` | 预热检查时间 |
| `FDM_SIGN_TIME` | 否 | `22:30` | 开始签到时间 |
| `FDM_RETRY_UNTIL` | 否 | `23:40` | 重试截止时间 |
| `FDM_RETRY_INTERVAL` | 否 | `10` | 重试间隔（分钟） |
| `FDM_GATE_RECHECK_SECONDS` | 否 | `120` | 门禁状态复核等待（秒） |
| `FDM_COORD_JITTER_M` | 否 | `0` | 坐标随机偏移（米），0 表示完全复用 |
| `FDM_TRUST_ENV` | 否 | `0` | 是否使用系统代理环境变量 |
| `FDM_DEFAULT_LNG` | 否 | `103.746892` | 默认签到经度 |
| `FDM_DEFAULT_LAT` | 否 | `36.063107` | 默认签到纬度 |
| `PUSHPLUS_TOKEN` | 否 | 空 | PushPlus token，也可在面板设置 |

## 数据与持久化

```text
data/
├─ fdm.db              # 账号、设置、日志、通知去重
└─ cookies/<账号>.txt  # 登录 Cookie（含 CASTGC）

pic/
└─ <账号>/             # 该账号的签到照片
```

`docker-compose.yml` 已将 `./data` 和 `./pic` 挂载到容器。升级或重建容器不会丢失数据。

备份时同时备份 `data/` 和 `pic/`。账号 key 对密码登录是学号，手机号只用于显示和可选校验。

## 更新

```bash
git pull
docker compose up -d --build
```

## 安全建议

- 只开放 SSH 端口，`8000` 仅绑定 `127.0.0.1`
- 不要提交 `.env`、`data/`、`pic/` 或 `cookies.txt`
- 使用强面板密码和随机 `FDM_SECRET_KEY`
- PushPlus token、CASTGC、Cookie 都属于敏感凭证
- 阿里云等机房 IP 可能比校园网更容易触发 CAS 风控

## 常见问题

**收不到短信验证码**

确认学号对应的 CAS 绑定手机号是否与预期一致。面板会显示 `188****7890` 这类掩码号码；手机号留空时完全由 CAS 识别。短时间内多次发码可能被限流，请稍后再试。

**签到按钮不可点**

手机签到窗口通常从 22:20 开始，22:20 前会显示「未到签到时间」。

**面板提示会话失效**

CASTGC 仍有效时会自动续期；如果 CASTGC 被吊销或过期，需要在「添加账号」中重新走一次学号 + 密码 + 短信登录。

**Docker 构建失败或很慢**

首次构建需要访问 npm registry。可以配置 npm 镜像，或在其他机器构建 `web/dist` 后再部署。

**时间不对**

确认容器和 `.env` 的 `TZ=Asia/Shanghai`。

## 免责声明

本项目仅用于个人学习与自动化实践。使用前请确认符合学校相关管理规定，因使用本项目产生的任何后果由使用者自行承担。

## 来源

本项目基于 [LYCaikano/fudaomao-auto-check-in](https://github.com/LYCaikano/fudaomao-auto-check-in)
（commit 4a52953）二次开发，主要改动为兰理工 CAS 登录、Web 面板、定时签到和多账号支持。
