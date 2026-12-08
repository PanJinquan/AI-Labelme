import bcrypt
from fastapi import APIRouter, Depends

from config.database import db_get, db_all, db_run
from middleware.auth import create_token, authenticate_token
from utils.response import success, error
from utils.helpers import (
    validate_username, validate_name, validate_email,
    validate_phone, validate_password
)

router = APIRouter(redirect_slashes=False)


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def init_default_users():
    default_users = [
        {"username": "admin", "name": "管理员", "email": "admin@example.com",
         "phone": "13800000000", "password": "admin", "role": "admin"},
        {"username": "user", "name": "普通用户", "email": "user@example.com",
         "phone": "13800000001", "password": "user", "role": "user"},
    ]
    for u in default_users:
        existing = db_get("SELECT id FROM users WHERE username = ?", (u["username"],))
        if existing:
            continue
        hashed = _hash_password(u["password"])
        try:
            db_run(
                "INSERT INTO users (username, name, email, phone, password, role) VALUES (?, ?, ?, ?, ?, ?)",
                (u["username"], u["name"], u["email"], u["phone"], hashed, u["role"]),
            )
            print(f"默认用户 {u['username']} 创建成功")
        except Exception as e:
            print(f"创建默认用户 {u['username']} 失败: {e}")


@router.post("/register")
def register(request: dict):
    username = request.get("username", "")
    name = request.get("name", "")
    email = request.get("email", "")
    phone = request.get("phone", "")
    password = request.get("password", "")

    if not validate_username(username):
        return error("用户名必须为2-20位字母、数字或下划线", 400)
    if not validate_name(name):
        return error("姓名必须为2-20个字符", 400)
    if not validate_email(email):
        return error("邮箱格式不正确", 400)
    if not validate_phone(phone):
        return error("手机号必须为11位数字", 400)
    if not validate_password(password):
        return error("密码必须为2-20位", 400)

    hashed = _hash_password(password)
    try:
        result = db_run(
            "INSERT INTO users (username, name, email, phone, password) VALUES (?, ?, ?, ?, ?)",
            (username, name, email, phone, hashed),
        )
        return success(
            {"id": result["lastID"], "username": username, "name": name,
             "email": email, "phone": phone},
            "注册成功", 201,
        )
    except Exception as e:
        if "UNIQUE constraint" in str(e):
            return error("用户名已存在", 409)
        return error("注册失败", 500)


@router.post("/login")
def login(request: dict):
    username = request.get("username", "")
    password = request.get("password", "")

    if not username or not password:
        return error("用户名和密码不能为空", 400)

    user = db_get("SELECT * FROM users WHERE username = ?", (username,))
    if not user:
        return error("用户名或密码错误", 401)

    if not _verify_password(password, user["password"]):
        return error("用户名或密码错误", 401)

    token = create_token(user["id"], user["username"], user["role"])
    user_info = {
        "id": user["id"], "username": user["username"],
        "name": user["name"], "email": user["email"],
        "phone": user["phone"], "role": user["role"],
    }
    return success({"token": token, "user": user_info}, "登录成功")


@router.get("/me")
def get_me(user: dict = Depends(authenticate_token)):
    u = db_get(
        "SELECT id, username, name, email, phone, role FROM users WHERE id = ?",
        (user["id"],),
    )
    if not u:
        return error("用户不存在", 404)
    return success(u, "获取用户信息成功")


@router.get("/users")
def get_users(
    search: str = "",
    user: dict = Depends(authenticate_token),
):
    conditions = ["1 = 1"]
    params = []
    if search and search.strip():
        keyword = f"%{search.strip()}%"
        conditions.append("(username LIKE ? OR name LIKE ? OR email LIKE ?)")
        params.extend([keyword, keyword, keyword])

    where = " AND ".join(conditions)
    rows = db_all(
        f"SELECT id, username, name, email, phone, role, created_at FROM users WHERE {where} ORDER BY role DESC, id ASC",
        params,
    )
    return success(rows, "获取用户列表成功")


@router.put("/profile")
def update_profile(request: dict, user: dict = Depends(authenticate_token)):
    name = request.get("name")
    email = request.get("email")
    phone = request.get("phone")
    role = request.get("role")

    user_id = user["id"]

    # 校验各字段
    if name is not None:
        if not name or not isinstance(name, str):
            return error("姓名不能为空", 400)
        name = name.strip()
        if not validate_name(name):
            return error("姓名必须为2-20个字符", 400)
    if email is not None:
        if not email or not isinstance(email, str):
            return error("邮箱不能为空", 400)
        email = email.strip()
        if not validate_email(email):
            return error("邮箱格式不正确", 400)
    if phone is not None:
        if not phone or not isinstance(phone, str):
            return error("手机号不能为空", 400)
        phone = phone.strip()
        if not validate_phone(phone):
            return error("手机号必须为11位数字", 400)
    if role is not None:
        if not isinstance(role, str) or role not in ("admin", "user"):
            return error("角色必须为 admin 或 user", 400)
        # 仅管理员可修改角色
        if user["role"] != "admin":
            return error("仅管理员可修改用户角色", 403)

    # 构建更新字段
    updates = []
    params = []
    if name is not None:
        updates.append("name = ?")
        params.append(name)
    if email is not None:
        updates.append("email = ?")
        params.append(email)
    if phone is not None:
        updates.append("phone = ?")
        params.append(phone)
    if role is not None:
        updates.append("role = ?")
        params.append(role)

    if not updates:
        return error("没有需要更新的字段", 400)

    params.append(user_id)
    db_run(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)

    # 返回更新后的用户信息
    u = db_get(
        "SELECT id, username, name, email, phone, role FROM users WHERE id = ?",
        (user_id,),
    )
    return success(u, "资料更新成功")


@router.post("/change-password")
def change_password(request: dict, user: dict = Depends(authenticate_token)):
    old_password = request.get("oldPassword", "")
    new_password = request.get("newPassword", "")

    if not old_password or not new_password:
        return error("原密码和新密码不能为空", 400)
    if not validate_password(new_password):
        return error("新密码必须为2-20位", 400)

    u = db_get("SELECT password FROM users WHERE id = ?", (user["id"],))
    if not u:
        return error("用户不存在", 404)
    if not _verify_password(old_password, u["password"]):
        return error("原密码错误", 401)

    db_run(
        "UPDATE users SET password = ? WHERE id = ?",
        (_hash_password(new_password), user["id"]),
    )
    return success(None, "密码修改成功")


# ---------- 管理员用户管理 ----------

def _require_admin(user):
    if user.get("role") != "admin":
        return error("仅管理员可执行此操作", 403)
    return None


@router.put("/users/{user_id}")
def admin_update_user(user_id: int, request: dict, user: dict = Depends(authenticate_token)):
    err = _require_admin(user)
    if err:
        return err

    target = db_get("SELECT * FROM users WHERE id = ?", (user_id,))
    if not target:
        return error("用户不存在", 404)

    username = request.get("username")
    name = request.get("name")
    email = request.get("email")
    phone = request.get("phone")
    role = request.get("role")

    if username is not None:
        username = str(username).strip()
        if not validate_username(username):
            return error("用户名必须为2-20位字母、数字或下划线", 400)
        # 检查唯一性
        exist = db_get("SELECT id FROM users WHERE username = ? AND id != ?", (username, user_id))
        if exist:
            return error("用户名已存在", 409)
    if name is not None:
        name = str(name).strip()
        if not validate_name(name):
            return error("姓名必须为2-20个字符", 400)
    if email is not None:
        email = str(email).strip()
        if not validate_email(email):
            return error("邮箱格式不正确", 400)
    if phone is not None:
        phone = str(phone).strip()
        if not validate_phone(phone):
            return error("手机号必须为11位数字", 400)
    if role is not None:
        if role not in ("admin", "user"):
            return error("角色必须为 admin 或 user", 400)

    updates = []
    params = []
    for field, key in [(username, "username"), (name, "name"), (email, "email"), (phone, "phone"), (role, "role")]:
        if field is not None:
            updates.append(f"{key} = ?")
            params.append(field)

    if not updates:
        return error("没有需要更新的字段", 400)

    params.append(user_id)
    db_run(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)

    updated = db_get("SELECT id, username, name, email, phone, role, created_at FROM users WHERE id = ?", (user_id,))
    return success(updated, "用户信息更新成功")


@router.delete("/users/{user_id}")
def admin_delete_user(user_id: int, user: dict = Depends(authenticate_token)):
    err = _require_admin(user)
    if err:
        return err

    if user_id == user["id"]:
        return error("不能删除自己的账户", 400)

    target = db_get("SELECT id FROM users WHERE id = ?", (user_id,))
    if not target:
        return error("用户不存在", 404)

    db_run("DELETE FROM users WHERE id = ?", (user_id,))
    return success(None, "用户已删除")


@router.post("/users/{user_id}/reset-password")
def admin_reset_password(user_id: int, user: dict = Depends(authenticate_token)):
    err = _require_admin(user)
    if err:
        return err

    target = db_get("SELECT id FROM users WHERE id = ?", (user_id,))
    if not target:
        return error("用户不存在", 404)

    default_password = "123456"
    db_run(
        "UPDATE users SET password = ? WHERE id = ?",
        (_hash_password(default_password), user_id),
    )
    return success(None, f"密码已重置为 {default_password}")
