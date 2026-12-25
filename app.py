# -*- coding: utf-8 -*-
"""班级事务管理系统（Flask + SQLite）。

模块：登录认证、班级事务管理、学生名单管理、学院管理、专业管理。
分层：Controller(本文件) → Service(affairs.py) → DAO(db.py) → SQLite。

启动：python app.py
本机访问：http://127.0.0.1:5000
健康检查：http://127.0.0.1:5000/api/health
局域网访问：启动后控制台打印的 http://<本机IP>:5000（发给同网段的人即可）

默认管理员账号：admin / admin123（首次启动自动创建）。
"""
import socket

from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import affairs
import db

app = Flask(__name__)
# 会话密钥：用于签名登录 cookie。开发阶段使用固定值，重启后登录态不失效。
app.secret_key = "class-affairs-dev-secret-key-change-me"


# ---------- 认证：未登录一律跳转到登录页 ----------
@app.before_request
def require_login():
    """除登录页、注册页、退出、健康检查、静态资源外，其余请求均需登录。

    CORS 预检（OPTIONS）直接放行；/api/ 下的未登录请求返回 JSON 401，
    避免前端 fetch 收到 302 重定向后的 HTML 而无法解析（接口契约一致性）。
    """
    if request.method == "OPTIONS":
        return ("", 204)
    if session.get("user_id"):
        return None
    if request.path in ("/login", "/register", "/logout", "/api/health") or request.path.startswith("/static/"):
        return None
    if request.path.startswith("/api/"):
        return jsonify(affairs.fail("未登录或登录已失效", 401)), 401
    return redirect(url_for("login"))


@app.after_request
def add_cors_headers(response):
    """显式放行跨域（CORS）：前后端分离时浏览器同源策略会拦截响应。"""
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


# ---------- 统一错误处理（仅 /api/ 返回 JSON） ----------
@app.errorhandler(affairs.ApiError)
def handle_api_error(err):
    return jsonify(affairs.fail(err.message, err.status)), err.status


@app.errorhandler(404)
def handle_404(err):
    if request.path.startswith("/api/"):
        return jsonify(affairs.fail("资源不存在", 404)), 404
    return err


@app.errorhandler(500)
def handle_500(err):
    if request.path.startswith("/api/"):
        return jsonify(affairs.fail("服务器内部错误", 500)), 500
    return err


def get_lan_ip():
    """获取本机局域网 IP，用于提示他人访问地址。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # 不会真正发包，仅用于路由选路
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


# ---------- 登录 / 退出 ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = db.get_user(username)
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("index"))
        error = "用户名或密码错误"
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    """注册账号：创建新用户，成功后跳转登录页并提示。"""
    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm") or ""

        if not username:
            error = "用户名不能为空"
        elif len(username) < 2:
            error = "用户名至少 2 个字符"
        elif len(password) < 6:
            error = "密码至少 6 位"
        elif password != confirm:
            error = "两次输入的密码不一致"
        elif db.get_user(username):
            error = "用户名已存在"
        else:
            db.add_user(username, generate_password_hash(password))
            return redirect(url_for("login", registered=1))

    return render_template("register.html", error=error)


# ---------- 页面 ----------
@app.route("/")
def index():
    """渲染主页面。"""
    return render_template("index.html", username=session.get("username", ""))


# ---------- 健康检查（实验步骤 02） ----------
@app.route("/api/health", methods=["GET"])
def api_health():
    """无需登录：确认服务与数据库连通，返回 {status, db}。"""
    connected = db.check_db()
    body = {"status": "ok" if connected else "error",
            "db": "connected" if connected else "disconnected"}
    return jsonify(body), (200 if connected else 500)


# ---------- 班级事务 RESTful API（实验步骤 03） ----------
# 统一响应：{code, message, data}；DELETE 成功返回 204 空响应体。
@app.route("/api/affairs", methods=["GET"])
def api_list_affairs():
    """查询事务列表，支持 ?search= & ?type= & ?status= 筛选。"""
    rows = db.list_affairs(
        request.args.get("search", "").strip(),
        request.args.get("type", "").strip(),
        request.args.get("status", "").strip(),
    )
    return jsonify(affairs.ok(rows, "ok", 0) | {"stats": db.affair_stats()})


@app.route("/api/affairs/<int:affair_id>", methods=["GET"])
def api_get_affair(affair_id):
    """查询单条事务，不存在返回 404。"""
    row = db.get_affair(affair_id)
    if row is None:
        return jsonify(affairs.fail("事务不存在", 404)), 404
    return jsonify(affairs.ok(row))


@app.route("/api/affairs", methods=["POST"])
def api_add_affair():
    """新增事务：{title, description?, type?, status?}，发布人取当前登录用户。"""
    fields = affairs.validate_payload(request.get_json(silent=True), partial=False)
    row = db.add_affair(
        fields["title"], fields["description"], fields["type"],
        fields["status"], session.get("user_id"),
    )
    return jsonify(affairs.ok(row, "创建成功")), 201


@app.route("/api/affairs/<int:affair_id>", methods=["PUT"])
def api_update_affair(affair_id):
    """更新事务：允许只提交部分字段，不存在返回 404。"""
    if db.get_affair(affair_id) is None:
        return jsonify(affairs.fail("事务不存在", 404)), 404
    fields = affairs.validate_payload(request.get_json(silent=True), partial=True)
    return jsonify(affairs.ok(db.update_affair(affair_id, fields), "更新成功"))


@app.route("/api/affairs/<int:affair_id>", methods=["DELETE"])
def api_delete_affair(affair_id):
    """删除事务，成功返回 204（无响应体），不存在返回 404。"""
    if not db.delete_affair(affair_id):
        return jsonify(affairs.fail("事务不存在", 404)), 404
    return ("", 204)


# ---------- 工具 ----------
def parse_optional_int(value):
    """把 JSON 里的可空整数转换为 int 或 None。"""
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def validate_student_fields(name, email, status, college_id, major_id):
    """校验并规整学生字段。成功返回字段 dict，失败返回错误字符串。"""
    name = (name or "").strip()
    email = (email or "").strip()
    status = status if status in ("active", "leave") else "active"

    if not name:
        return "姓名不能为空"
    if not email or "@" not in email or "." not in email:
        return "请输入有效的邮箱地址"

    college_id = parse_optional_int(college_id)
    major_id = parse_optional_int(major_id)

    # 学院、专业存在性校验，并保证专业属于所选学院
    if college_id is not None and db.get_college(college_id) is None:
        return "所选学院不存在"
    if major_id is not None:
        major = db.get_major(major_id)
        if major is None:
            return "所选专业不存在"
        if college_id is not None and major["college_id"] != college_id:
            return "专业不属于所选学院"

    return {
        "name": name,
        "email": email,
        "status": status,
        "college_id": college_id,
        "major_id": major_id,
    }


# ---------- 学生名单 API ----------
@app.route("/api/students", methods=["GET"])
def api_list_students():
    """查询学生列表，支持 ?search=关键词 & status=active|leave。"""
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    students = db.list_students(search, status)
    return jsonify({"data": students, "stats": db.get_stats()})


@app.route("/api/students", methods=["POST"])
def api_add_student():
    """新增学生：{name, email, status?, college_id?, major_id?}，学号自动生成。"""
    data = request.get_json(silent=True) or {}
    result = validate_student_fields(
        data.get("name"), data.get("email"), data.get("status", "active"),
        data.get("college_id"), data.get("major_id"),
    )
    if isinstance(result, str):
        return jsonify({"error": result}), 400

    student = db.add_student(
        result["name"], result["email"], result["status"],
        result["college_id"], result["major_id"],
    )
    return jsonify({"data": student}), 201


@app.route("/api/students/<student_id>", methods=["PUT"])
def api_update_student(student_id):
    """更新学生：{name, email, status, college_id?, major_id?}。"""
    data = request.get_json(silent=True) or {}
    result = validate_student_fields(
        data.get("name"), data.get("email"), data.get("status", "active"),
        data.get("college_id"), data.get("major_id"),
    )
    if isinstance(result, str):
        return jsonify({"error": result}), 400

    if not db.update_student(
        student_id, result["name"], result["email"], result["status"],
        result["college_id"], result["major_id"],
    ):
        return jsonify({"error": "学生不存在"}), 404
    return jsonify({"data": db.get_student(student_id)})


@app.route("/api/students/<student_id>", methods=["DELETE"])
def api_delete_student(student_id):
    """删除学生。"""
    if not db.delete_student(student_id):
        return jsonify({"error": "学生不存在"}), 404
    return jsonify({"ok": True})


# ---------- 学院 API ----------
@app.route("/api/colleges", methods=["GET"])
def api_list_colleges():
    return jsonify({"data": db.list_colleges()})


@app.route("/api/colleges", methods=["POST"])
def api_add_college():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "学院名称不能为空"}), 400
    college, error = db.add_college(name)
    if error:
        return jsonify({"error": error}), 409
    return jsonify({"data": college}), 201


@app.route("/api/colleges/<int:college_id>", methods=["PUT"])
def api_update_college(college_id):
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "学院名称不能为空"}), 400
    college, error = db.update_college(college_id, name)
    if error:
        return jsonify({"error": error}), (404 if error == "学院不存在" else 409)
    return jsonify({"data": college})


@app.route("/api/colleges/<int:college_id>", methods=["DELETE"])
def api_delete_college(college_id):
    ok, error = db.delete_college(college_id)
    if not ok:
        return jsonify({"error": error}), (404 if error == "学院不存在" else 409)
    return jsonify({"ok": True})


# ---------- 专业 API ----------
@app.route("/api/majors", methods=["GET"])
def api_list_majors():
    """查询专业列表，支持 ?college_id= 筛选。"""
    college_id = request.args.get("college_id", type=int)
    return jsonify({"data": db.list_majors(college_id)})


@app.route("/api/majors", methods=["POST"])
def api_add_major():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    college_id = parse_optional_int(data.get("college_id"))
    if not name:
        return jsonify({"error": "专业名称不能为空"}), 400
    if college_id is None:
        return jsonify({"error": "请选择所属学院"}), 400
    major, error = db.add_major(name, college_id)
    if error:
        return jsonify({"error": error}), 409
    return jsonify({"data": major}), 201


@app.route("/api/majors/<int:major_id>", methods=["PUT"])
def api_update_major(major_id):
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    college_id = parse_optional_int(data.get("college_id"))
    if not name:
        return jsonify({"error": "专业名称不能为空"}), 400
    if college_id is None:
        return jsonify({"error": "请选择所属学院"}), 400
    major, error = db.update_major(major_id, name, college_id)
    if error:
        return jsonify({"error": error}), (404 if error == "专业不存在" else 409)
    return jsonify({"data": major})


@app.route("/api/majors/<int:major_id>", methods=["DELETE"])
def api_delete_major(major_id):
    ok, error = db.delete_major(major_id)
    if not ok:
        return jsonify({"error": error}), (404 if error == "专业不存在" else 409)
    return jsonify({"ok": True})


def init_app():
    """初始化数据库，创建默认管理员账号，并写入演示事务数据。"""
    db.init_db()
    if db.get_user("admin") is None:
        db.add_user("admin", generate_password_hash("admin123"))
        print("已创建默认管理员账号：admin / admin123")
    db.seed_affairs()


if __name__ == "__main__":
    init_app()
    host = "0.0.0.0"
    port = 5000
    lan_ip = get_lan_ip()
    print("=" * 52)
    print("  班级事务管理系统已启动")
    print(f"  本机访问:  http://127.0.0.1:{port}")
    print(f"  健康检查:  http://127.0.0.1:{port}/api/health")
    print(f"  事务接口:  http://127.0.0.1:{port}/api/affairs")
    print(f"  局域网访问: http://{lan_ip}:{port}")
    print("  把上面的局域网地址发给同网段的人即可登录")
    print("  默认账号: admin / admin123")
    print("=" * 52)
    app.run(debug=True, host=host, port=port)
