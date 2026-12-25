# 班级事务管理系统

一个基于 **Flask + SQLite** 的班级事务管理系统，开发阶段使用 SQLite 持久化数据。

## 功能

- 用户登录认证（会话保护，未登录无法访问；API 未登录返回 JSON 401）
- 账号注册：可自行注册新账号（用户名不重复、密码至少 6 位、两次密码一致）
- **班级事务管理**：事务增、删、改、查，含类型、状态、描述、发布人、创建时间
- 事务搜索 / 类型筛选 / 状态筛选 / 统计卡片，前端通过 fetch + JSON 异步交互
- 健康检查 `/api/health`、统一响应 `{code, message, data}`、CORS 放行
- 学生名单增、删、改、查，学生包含**学院、专业**信息
- 学院管理：学院的增、删、改、查，显示专业数与学生数
- 专业管理：专业的增、删、改、查，专业隶属学院，按学院筛选
- 学生表单中「学院 → 专业」级联选择
- 状态管理（在读 / 请假休学）、关键词搜索、状态筛选、统计卡片
- 学号自动分配（`S2024xxx` 递增）
- 删除保护：有专业的学院、有学生的专业/学院均不可直接删除

## 默认账号

首次启动自动创建管理员账号：

| 用户名 | 密码 |
| --- | --- |
| `admin` | `admin123` |

也可以在登录页点击「注册一个」，自行注册新账号。

## 技术栈

| 层 | 技术 |
| --- | --- |
| 后端 | Python 3 + Flask |
| 数据库 | SQLite（开发阶段） |
| 前端 | HTML + CSS + 原生 JavaScript（fetch 调用 API） |

三层结构（B/S）：浏览器（templates/ + static/）→ Controller（app.py 路由）
→ Service（affairs.py 校验与统一响应）→ DAO（db.py 执行 SQL）→ SQLite 数据库。

## 目录结构

```
班级名单管理/
├── app.py                # Controller：Flask 入口、路由、RESTful API、登录认证、CORS
├── affairs.py            # Service：事务字段校验、统一响应格式、业务异常
├── db.py                 # DAO：SQLite 连接、建表、CRUD、健康检查
├── class_roster.db       # SQLite 数据库文件
├── requirements.txt      # 依赖
├── templates/
│   ├── index.html        # 主页面（班级事务 / 学生 / 学院 / 专业四个视图）
│   ├── login.html        # 登录页
│   └── register.html     # 注册页
└── static/
    ├── style.css         # 样式
    └── app.js            # 前端逻辑（fetch 异步交互）
```

## 运行

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 启动（首次启动自动建表并写入演示数据）
python app.py

# 3. 本机浏览器访问（默认进入「班级事务」页）
http://127.0.0.1:5000

# 4. 健康检查（无需登录）
http://127.0.0.1:5000/api/health   →  {"db":"connected","status":"ok"}
```

## 发给别人访问（局域网）

启动时控制台会打印局域网地址，例如：

```
局域网访问: http://192.168.1.100:5000
```

把这个地址发给**同一局域网（同一 WiFi / 同一网线）**下的人即可登录访问。

> 若对方无法打开，通常是 Windows 防火墙拦截了 Python：
> 在「Windows 安全中心 → 防火墙 → 允许应用通过防火墙」中勾选 Python，
> 或临时关闭防火墙测试。

## API 接口

### 班级事务 RESTful 接口（实验二步骤 03）

统一响应格式：`{"code": 0, "message": "ok", "data": ...}`；失败时 `code` 与 HTTP 状态码一致，
`data` 为 `null`。`DELETE` 成功返回 **204**（无响应体）。`/api/` 下未登录统一返回 401 JSON。

| 方法 | URI | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查，返回 `{"status":"ok","db":"connected"}`（无需登录） |
| GET | `/api/affairs` | 事务列表，支持 `?search=`、`?type=`、`?status=pending|ongoing|done`，附带 `stats` |
| GET | `/api/affairs/{id}` | 单条事务，不存在返回 404 |
| POST | `/api/affairs` | 新增 `{title, description?, type?, status?}`，返回 201 |
| PUT | `/api/affairs/{id}` | 更新（允许只提交部分字段），返回 200 |
| DELETE | `/api/affairs/{id}` | 删除，返回 204；不存在返回 404 |

请求 / 响应示例：

```bash
# 登录（会话 cookie）
curl -c cookies.txt -d "username=admin&password=admin123" http://127.0.0.1:5000/login

# 新增一条事务
curl -b cookies.txt -H "Content-Type: application/json" \
  -d '{"title":"期末复习安排","description":"周五前提交复习计划","type":"通知","status":"pending"}' \
  http://127.0.0.1:5000/api/affairs
# → 201 {"code":0,"message":"创建成功","data":{"id":4,"title":"期末复习安排", ...}}

# 查询（统一响应）
curl -b cookies.txt http://127.0.0.1:5000/api/affairs
# → 200 {"code":0,"message":"ok","data":[{"id":3,...},{"id":2,...}],"stats":{"total":3,...}}

# 更新 / 删除
curl -b cookies.txt -X PUT -H "Content-Type: application/json" \
  -d '{"status":"done"}' http://127.0.0.1:5000/api/affairs/4
curl -b cookies.txt -X DELETE http://127.0.0.1:5000/api/affairs/4   # → 204
```

字段校验在 `affairs.py`：标题必填且 ≤100 字，状态限定 `pending/ongoing/done`，
**只接受字段白名单**，`publisher_id` 由登录会话注入（防止客户端伪造发布人）。

### 学生 / 学院 / 专业接口（原有模块，响应体为 `{data: ...}`）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/students` | 查询列表，支持 `?search=`、`?status=active|leave` |
| POST | `/api/students` | 新增 `{name, email, status?, college_id?, major_id?}`，学号自动生成 |
| PUT | `/api/students/<id>` | 更新 `{name, email, status, college_id?, major_id?}` |
| DELETE | `/api/students/<id>` | 删除 |
| GET | `/api/colleges` | 学院列表（含专业数、学生数） |
| POST | `/api/colleges` | 新增 `{name}` |
| PUT | `/api/colleges/<id>` | 更新 `{name}` |
| DELETE | `/api/colleges/<id>` | 删除（有专业或学生时返回 409） |
| GET | `/api/majors` | 专业列表，支持 `?college_id=` 筛选 |
| POST | `/api/majors` | 新增 `{name, college_id}` |
| PUT | `/api/majors/<id>` | 更新 `{name, college_id}` |
| DELETE | `/api/majors/<id>` | 删除（有学生时返回 409） |

## 数据表

```sql
colleges (学院)
    id         INTEGER PRIMARY KEY,
    name       TEXT UNIQUE NOT NULL,
    created_at TEXT

majors (专业)
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    college_id INTEGER REFERENCES colleges(id),
    created_at TEXT

students (学生)
    id         TEXT PRIMARY KEY,          -- 学号
    name       TEXT NOT NULL,             -- 姓名
    email      TEXT,                      -- 邮箱
    status     TEXT DEFAULT 'active',     -- active / leave
    college_id INTEGER REFERENCES colleges(id),
    major_id   INTEGER REFERENCES majors(id),
    created_at TEXT

users (登录用户，对应 E-R 中的「用户」实体)
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'student',   -- admin / student
    created_at    TEXT

affairs (班级事务)
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        VARCHAR(100) NOT NULL,
    description  TEXT,
    type         VARCHAR(40),
    publisher_id INTEGER REFERENCES users(id),       -- 一对多外键
    created_at   DATETIME NOT NULL DEFAULT (datetime('now','localtime')),
    status       VARCHAR(20) NOT NULL DEFAULT 'pending'
```

### 数据库设计（E-R 图与关系模式）

实体与联系：

```
用户(user) 1 ──── 发布 ──── n 班级事务(affair)
学院(college) 1 ── n 专业(major) 1 ── n 学生(student)
```

关系模式（主键保证唯一，外键维护引用完整性，约束保证数据合法）：

```sql
CREATE TABLE user (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    username VARCHAR(50) NOT NULL UNIQUE,
    role     VARCHAR(20)
);
CREATE TABLE affair (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        VARCHAR(100) NOT NULL,
    description  TEXT,
    type         VARCHAR(40),
    publisher_id INTEGER,
    created_at   DATETIME,
    status       VARCHAR(20),
    FOREIGN KEY (publisher_id) REFERENCES user(id)
);
```

本系统沿用已有 `users` 表作为「用户」实体（增加 `role`），`affairs` 表按上表建立，
`publisher_id` 外键关联 `users(id)`；旧库会自动迁移补列，不覆盖已有数据。

## 前后端联调与问题排查

- 后端在 `after_request` 中显式返回 `Access-Control-Allow-Origin / -Methods / -Headers`，
  并对 `OPTIONS` 预检直接放行 —— 解决前后端分离时浏览器同源策略（CORS）拦截响应。
- 前端 `app.js` 用 `fetch` 发起异步请求、解析 JSON 后渲染表格，表单通过 `submit` 提交。
- 联调可在 Chrome DevTools → **Network** 面板查看请求方法、状态码（200/201/204/400/401/404）
  与响应体，配合控制台定位问题；本系统 API 一律返回 JSON，避免 302 重定向导致解析失败。
- 完整闭环验证：新增一条事务 → 编辑 → 查询 → 删除，确认页面状态与 `class_roster.db`
  中记录一致（可用 `curl` 或 DB Browser for SQLite 查看）。

## 后续可扩展

系统预留了模块化结构（`db.py` 与 `app.py` 分层），可在此基础上增加考勤、成绩、班费等模块；数据库迁移时只需替换 `db.py` 中的 SQL 与连接方式。
