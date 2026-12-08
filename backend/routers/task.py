import asyncio
import json
import math
import random
import re
import shutil
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, UploadFile, File, Form, Query
from fastapi.responses import StreamingResponse
from config import config
from config.database import db_get, db_all, db_run, db_run_tx, db_begin, db_commit, db_rollback
from middleware.auth import authenticate_token
from utils.response import success, error
from utils.helpers import (format_date, parse_json, normalize_task_type, normalize_member_ids,
                           repair_file_name_encoding, build_file_url, build_file_name_candidates,
                           encode_download_filename, probe_video_metadata,
                           transcode_to_h264, HEVC_CODECS
                           )

router = APIRouter(redirect_slashes=False)

image_dir = Path(config.image_dir)
image_dir.mkdir(parents=True, exist_ok=True)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXTS = {".mp4", ".avi"}

TMP_UPLOAD_DIR = image_dir / "_tmp_uploads"
TMP_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MANIFEST_NAME = "_manifest.json"


def _sanitize_temp_token(token):
    token = str(token or "").strip()
    return token if re.fullmatch(r"[0-9a-fA-F]{32}", token) else ""


def _read_temp_sources(tmp_dir):
    """从临时目录读取源文件列表，按清单顺序返回 [(name, src_path), ...]。"""
    manifest_path = tmp_dir / MANIFEST_NAME
    names = parse_json(manifest_path.read_text(encoding="utf-8"), []) if manifest_path.exists() else []
    if not isinstance(names, list):
        names = []
    result = []
    for name in names:
        path = tmp_dir / name
        if path.is_file():
            result.append((name, path))
    # 兜底：清单缺失时按文件名排序补全
    known = {name for name, _ in result}
    for path in sorted(tmp_dir.iterdir()):
        if path.is_file() and path.name != MANIFEST_NAME and path.name not in known:
            result.append((path.name, path))
    return result


async def _materialize_sources(files, temp_token):
    """统一解析上传源，返回 (sources, cleanup_dir)。

    - 有 temp_token 时从临时目录读取，cleanup_dir 指向该临时目录；
    - 否则将 UploadFile 落盘到新建临时目录。
    sources 为 [(original_name, src_path), ...]；失败时返回 (None, None)。
    """
    token = _sanitize_temp_token(temp_token)
    if token:
        tmp_dir = TMP_UPLOAD_DIR / token
        if not tmp_dir.exists():
            return None, None
        return _read_temp_sources(tmp_dir), tmp_dir

    tmp_dir = TMP_UPLOAD_DIR / uuid.uuid4().hex
    tmp_dir.mkdir(parents=True, exist_ok=True)
    sources = []
    seen = set()
    for f in (files or []):
        name = repair_file_name_encoding(f.filename or "")
        if not name or name in seen:
            continue
        seen.add(name)
        path = tmp_dir / name
        with open(path, "wb") as out:
            while chunk := await f.read(1024 * 1024):
                out.write(chunk)
        sources.append((name, path))
    if not sources:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return [], None
    return sources, tmp_dir


def _save_video_source(src_path, dest_path, convert):
    """保存视频到 dest_path；convert=True 且源为 H.265 时先转码为 H.264。返回 video_meta。"""
    meta = probe_video_metadata(src_path)
    if convert and (meta.get("codec_name") or "").lower() in HEVC_CODECS:
        if transcode_to_h264(src_path, dest_path):
            return probe_video_metadata(dest_path)
    shutil.copyfile(src_path, dest_path)
    return meta


def _cleanup_stale_temp(max_age_seconds=86400):
    """清理超过 max_age_seconds 的遗留临时上传目录。"""
    import time
    now = time.time()
    try:
        for child in TMP_UPLOAD_DIR.iterdir():
            if child.is_dir():
                if now - child.stat().st_mtime > max_age_seconds:
                    shutil.rmtree(child, ignore_errors=True)
    except OSError:
        pass


def _get_users_by_ids(user_ids):
    if not user_ids:
        return []
    placeholders = ",".join("?" for _ in user_ids)
    rows = db_all(
        f"SELECT id, username, name, email, phone, role FROM users WHERE id IN ({placeholders})",
        user_ids,
    )
    row_map = {r["id"]: r for r in rows}
    return [row_map.get(uid) for uid in user_ids if row_map.get(uid)]


def _refresh_task_progress(task_id):
    row = db_get(
        "SELECT COUNT(*) AS totalCount, "
        "SUM(CASE WHEN status != 'pending' THEN 1 ELSE 0 END) AS annotatedCount "
        "FROM items WHERE task_id = ?",
        (task_id,),
    )
    total = int(row["totalCount"] or 0)
    annotated = int(row["annotatedCount"] or 0)
    task_status = "completed" if annotated >= total else ("annotating" if annotated > 0 else "pending")
    db_run(
        "UPDATE tasks SET total_items = ?, completed_items = ?, status = ? WHERE id = ?",
        (total, annotated, task_status, task_id),
    )


def _touch_task(task_id):
    db_run(
        "UPDATE tasks SET updated_at = ? WHERE id = ?",
        (format_date(), task_id),
    )


def _enrich_task_row(row):
    member_ids = normalize_member_ids(parse_json(row.get("members"), []))
    members = _get_users_by_ids(member_ids)
    total = int(row.get("total_items") or 0)
    annotated = int(row.get("completed_items") or 0)
    return {
        **row,
        "type": normalize_task_type(row["type"]) or row["type"],
        "members": members,
        "created_at": row["created_at"],
        "createdAt": row["created_at"],
        "updated_at": row.get("updated_at"),
        "updatedAt": row.get("updated_at"),
        "totalCount": total,
        "annotatedCount": annotated,
        "progress": round((annotated / total) * 100) if total > 0 else 0,
        "assigned_to": row.get("assigned_to"),
        "assigned_username": row.get("assigned_username"),
        "assigned_name": row.get("assigned_name"),
    }


def _map_annotation_row(row, item=None):
    if not row:
        return {"regions": [], "frames": [], "categories": [], "messages": [], "jev": None,
                "image_width": 0, "image_height": 0, "file_name": "", "status": "pending"}
    frames = parse_json(row.get("frames"), [])
    if isinstance(frames, list):
        frames = sorted(set(int(f) for f in frames if isinstance(f, (int, float)) and f >= 0))
    return {
        "id": row.get("id"),
        "item_id": row.get("item_id"),
        "file_name": item.get("file_name", "") if item else "",
        "tool_type": row.get("tool_type"),
        "regions": parse_json(row.get("regions"), []),
        "frames": frames,
        "categories": parse_json(row.get("categories"), []),
        "messages": parse_json(row.get("messages"), []),
        "jev": parse_json(row.get("jev"), None),
        "image_width": int(row.get("image_width") or 0),
        "image_height": int(row.get("image_height") or 0),
        "status": row.get("status", "pending"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def _map_item_row(item, annotation=None):
    ann = _map_annotation_row(annotation, item)
    display_name = repair_file_name_encoding(item.get("file_name", ""))
    return {
        "id": item["id"],
        "task_id": item["task_id"],
        "file_name": display_name,
        "file_path": item.get("file_path"),
        "file_type": item.get("file_type"),
        "name": display_name,
        "type": item.get("file_type"),
        "url": build_file_url(item.get("file_path", "")),
        "fps": float(item.get("fps") or 0),
        "total_frames": int(item.get("total_frames") or 0),
        "status": item.get("status"),
        "created_at": item.get("created_at"),
        "createdAt": item.get("created_at"),
        "annotation": ann,
        "annotation_data": ann,
    }


# ============================================================
# NOTE: /upload must be defined BEFORE /{task_id} routes
# to avoid "upload" being matched as a task_id parameter.
# ============================================================

def _refresh_main_task_from_sub(main_task_id):
    row = db_get(
        "SELECT COUNT(*) AS totalCount, "
        "SUM(CASE WHEN i.status != 'pending' THEN 1 ELSE 0 END) AS annotatedCount "
        "FROM items i INNER JOIN tasks t ON i.task_id = t.id "
        "WHERE t.parent_task_id = ?",
        (main_task_id,),
    )
    total = int(row["totalCount"] or 0)
    annotated = int(row["annotatedCount"] or 0)
    db_run(
        "UPDATE main_tasks SET total_items = ?, completed_items = ? WHERE id = ?",
        (total, annotated, main_task_id),
    )


@router.post("")
def create_task(request: dict, user: dict = Depends(authenticate_token)):
    name = request.get("name", "")
    tp = request.get("type", "")
    members = request.get("members", [])
    parent_task_id = request.get("parent_task_id")
    assigned_to = request.get("assigned_to")
    created_by = user["id"]
    created_at = format_date()
    normalized_type = normalize_task_type(tp)

    if not name or not str(name).strip():
        return error("任务名称不能为空", 400)
    if not normalized_type:
        return error("无效的任务类型", 400)

    if parent_task_id is not None:
        main_task = db_get("SELECT id FROM main_tasks WHERE id = ?", (int(parent_task_id),))
        if not main_task:
            return error("主任务不存在", 404)

    member_ids = normalize_member_ids(members)
    if not member_ids:
        member_ids = [user["id"]]
    assigned_val = int(assigned_to) if assigned_to is not None else None
    result = db_run(
        "INSERT INTO tasks (name, type, status, members, created_by, created_at, total_items, completed_items, parent_task_id, assigned_to) "
        "VALUES (?, ?, 'pending', ?, ?, ?, 0, 0, ?, ?)",
        (str(name).strip(), normalized_type, json.dumps(member_ids), created_by, created_at,
         int(parent_task_id) if parent_task_id is not None else None, assigned_val),
    )
    members_info = _get_users_by_ids(member_ids)
    return success({
        "id": result["lastID"],
        "name": str(name).strip(),
        "type": normalized_type,
        "members": members_info,
        "parent_task_id": int(parent_task_id) if parent_task_id is not None else None,
        "assigned_to": assigned_val,
        "created_by": created_by,
        "created_at": created_at,
        "createdAt": created_at,
    }, "任务创建成功", 201)


@router.post("/batch")
async def create_sub_tasks_batch(
        parent_task_id: int = Form(...),
        task_count: int = Form(1),
        assign_method: str = Form("sequential"),
        sub_name: str = Form(""),
        files: list[UploadFile] = File(None),
        temp_token: str = Form(None),
        convert: bool = Form(False),
        user: dict = Depends(authenticate_token),
):
    main_task = db_get("SELECT * FROM main_tasks WHERE id = ?", (parent_task_id,))
    if not main_task:
        return error("主任务不存在", 404)

    sources, cleanup_dir = await _materialize_sources(files, temp_token)
    if sources is None:
        return error("临时文件不存在或已过期", 400)
    if not sources:
        return error("没有上传文件", 400)

    has_image = False
    has_video = False
    for name, _ in sources:
        ext = Path(name or "").suffix.lower()
        if ext in IMAGE_EXTS:
            has_image = True
        if ext in VIDEO_EXTS:
            has_video = True

    if has_image and has_video:
        if cleanup_dir:
            shutil.rmtree(cleanup_dir, ignore_errors=True)
        return error("同一批次不能同时上传图片和视频", 400)

    file_type = "image" if has_image else "video"

    main_task_created_at = main_task["created_at"]
    creator_row = db_get("SELECT username FROM users WHERE id = ?", (main_task["created_by"],))
    creator_username = creator_row["username"] if creator_row else user["username"]
    main_dir = f"{creator_username}-{main_task_created_at}"
    main_upload_dir = image_dir / main_dir
    main_upload_dir.mkdir(parents=True, exist_ok=True)

    count = max(1, min(task_count, len(sources)))
    method = assign_method if assign_method in ("sequential", "random") else "sequential"

    file_groups = [[] for _ in range(count)]
    indices = list(range(len(sources)))
    if method == "random":
        random.shuffle(indices)
    for idx, file_idx in enumerate(indices):
        group_idx = idx % count
        file_groups[group_idx].append(sources[file_idx])

    main_task_name = main_task["name"]
    main_task_type = normalize_task_type(main_task["type"]) or main_task["type"]
    created_at = format_date()
    assigned_to = user["id"]

    existing_rows = db_all("SELECT seq_id FROM tasks WHERE parent_task_id = ? AND seq_id IS NOT NULL AND seq_id != ''", (parent_task_id,))
    max_seq = 0
    for row in existing_rows:
        sid = (row["seq_id"] or "").strip() # seq_id 格式: ID001
        if sid.startswith("ID"):
            try:
                seq = int(sid[2:])
                if seq > max_seq:
                    max_seq = seq
            except ValueError:
                pass
    existing_count = max_seq
    created_sub_tasks = []
    db_begin()
    try:
        for i, group_files in enumerate(file_groups):
            if not group_files:
                continue
            # id = existing_count + i + 1
            id = existing_count +len(file_groups)-i
            seq_id = f"ID{id:03d}"
            base_name = (sub_name or "").strip() or main_task_name
            sub_name_full = f"{base_name}-{seq_id}"
            default_members = json.dumps([user["id"]])
            result = db_run_tx(
                "INSERT INTO tasks (name, type, status, members, created_by, created_at, total_items, completed_items, parent_task_id, assigned_to, seq_id) "
                "VALUES (?, ?, 'pending', ?, ?, ?, 0, 0, ?, ?, ?)",
                (sub_name_full, main_task_type, default_members, user["id"], created_at, parent_task_id, assigned_to, seq_id),
            )
            sub_task_id = result["lastID"]

            sub_dir = f"{seq_id}-{created_at}"
            upload_dir = main_upload_dir / sub_dir
            upload_dir.mkdir(parents=True, exist_ok=True)

            uploaded_files = []
            seen_names = set()
            for original_name, src_path in group_files:
                if original_name in seen_names:
                    continue
                seen_names.add(original_name)
                file_name = original_name
                file_path = upload_dir / file_name
                relative_path = str(Path(main_dir) / sub_dir / file_name).replace("\\", "/")

                if file_type == "video":
                    video_meta = await asyncio.to_thread(_save_video_source, src_path, file_path, convert)
                else:
                    shutil.copyfile(src_path, file_path)
                    video_meta = {}
                item_result = db_run_tx(
                    "INSERT INTO items (task_id, file_path, file_name, file_type, status, annotation_data, fps, total_frames) "
                    "VALUES (?, ?, ?, ?, 'pending', NULL, ?, ?)",
                    (sub_task_id, relative_path, original_name, file_type,
                     video_meta.get("fps"), video_meta.get("total_frames")),
                )
                uploaded_files.append({
                    "id": item_result["lastID"],
                    "file_name": original_name,
                    "file_path": relative_path,
                    "file_type": file_type,
                    "url": build_file_url(relative_path),
                })

            db_run_tx(
                "UPDATE tasks SET total_items = ?, completed_items = 0 WHERE id = ?",
                (len(uploaded_files), sub_task_id),
            )

            created_sub_tasks.append({
                "id": sub_task_id,
                "name": sub_name_full,
                "seq_id": seq_id,
                "type": main_task_type,
                "parent_task_id": parent_task_id,
                "assigned_to": assigned_to,
                "created_at": created_at,
                "createdAt": created_at,
                "totalCount": len(uploaded_files),
                "annotatedCount": 0,
                "progress": 0,
                "files": uploaded_files,
            })

        db_commit()
    except Exception:
        db_rollback()
        if cleanup_dir:
            shutil.rmtree(cleanup_dir, ignore_errors=True)
        return error("创建子任务失败", 500)

    if cleanup_dir:
        shutil.rmtree(cleanup_dir, ignore_errors=True)

    _refresh_main_task_from_sub(parent_task_id)

    return success({
        "sub_tasks": created_sub_tasks,
        "subTasks": created_sub_tasks,
        "fileType": file_type,
        "totalFiles": len(sources),
    }, "子任务创建成功", 201)


@router.get("")
def get_tasks(
        name: str = Query(None), type: str = Query(None),
        parent_task_id: int = Query(None),
        page: int = Query(1), pageSize: int = Query(20),
        user: dict = Depends(authenticate_token),
):
    current_page = max(1, page)
    limit = max(1, pageSize)
    offset = (current_page - 1) * limit
    normalized_type = normalize_task_type(type) if type else None

    conditions = ["1 = 1"]
    params = []

    if parent_task_id is not None:
        conditions.append("parent_task_id = ?")
        params.append(parent_task_id)

    if name:
        conditions.append("name LIKE ?")
        params.append(f"%{str(name).strip()}%")
    if type:
        if not normalized_type:
            return success({"items": [], "list": [], "total": 0, "page": current_page, "pageSize": limit},
                           "获取任务列表成功")
        conditions.append("type = ?")
        params.append(normalized_type)

    where = " AND ".join(conditions)
    count_row = db_get(f"SELECT COUNT(*) AS total FROM tasks WHERE {where}", params)
    total = int(count_row["total"] or 0)
    rows = db_all(
        f"SELECT t.*, u.username as assigned_username, u.name as assigned_name "
        f"FROM tasks t LEFT JOIN users u ON t.assigned_to = u.id "
        f"WHERE {where} ORDER BY t.created_at DESC LIMIT ? OFFSET ?",
        params + [limit, offset],
    )
    items = [_enrich_task_row(r) for r in rows]

    return success({
        "items": items,
        "list": items,
        "total": total,
        "page": current_page,
        "pageSize": limit,
        "pagination": {
            "page": current_page,
            "pageSize": limit,
            "total": total,
            "totalPages": math.ceil(total / limit) if limit > 0 else 1,
        },
    }, "获取任务列表成功")


@router.post("/upload")
async def upload_files(
        task_id: int = Form(...),
        files: list[UploadFile] = File(None),
        temp_token: str = Form(None),
        convert: bool = Form(False),
        user: dict = Depends(authenticate_token),
):
    if not task_id:
        return error("任务ID不能为空", 400)

    sub_task = db_get("SELECT id, created_at, parent_task_id, seq_id FROM tasks WHERE id = ?", (task_id,))
    if not sub_task:
        return error("任务不存在", 404)

    sources, cleanup_dir = await _materialize_sources(files, temp_token)
    if sources is None:
        return error("临时文件不存在或已过期", 400)
    if not sources:
        return error("没有上传文件", 400)

    has_image = False
    has_video = False
    for name, _ in sources:
        ext = Path(name or "").suffix.lower()
        if ext in IMAGE_EXTS:
            has_image = True
        if ext in VIDEO_EXTS:
            has_video = True

    if has_image and has_video:
        if cleanup_dir:
            shutil.rmtree(cleanup_dir, ignore_errors=True)
        return error("同一批次不能同时上传图片和视频", 400)

    file_type = "image" if has_image else "video"

    # 优先从已有文件路径推导存储目录，确保与创建任务时的路径一致
    existing_items = db_all(
        "SELECT file_path FROM items WHERE task_id = ? AND file_path IS NOT NULL LIMIT 1",
        (task_id,),
    )
    if existing_items and existing_items[0].get("file_path"):
        existing_path = existing_items[0]["file_path"]
        path_parts = Path(existing_path).parts
        if len(path_parts) >= 2:
            main_dir = path_parts[0]
            sub_dir = path_parts[1]
        else:
            main_dir = f"{user['username']}-{format_date()}"
            sub_dir = f"ID{task_id:03d}-{sub_task['created_at']}"
    else:
        # 没有已有文件时，构造存储路径（与 /batch 端点保持一致）
        if sub_task.get("parent_task_id"):
            main_task = db_get("SELECT created_by, created_at FROM main_tasks WHERE id = ?", (sub_task["parent_task_id"],))
            if main_task:
                creator_row = db_get("SELECT username FROM users WHERE id = ?", (main_task["created_by"],))
                creator_username = creator_row["username"] if creator_row else user["username"]
                main_dir = f"{creator_username}-{main_task['created_at']}"
            else:
                main_dir = f"{user['username']}-{format_date()}"
        else:
            main_dir = f"{user['username']}-{format_date()}"

        seq_id = (sub_task.get("seq_id") or "").strip()
        if seq_id:
            sub_dir = f"{seq_id}-{sub_task['created_at']}"
        else:
            sub_dir = f"ID{task_id:03d}-{sub_task['created_at']}"

    upload_dir = image_dir / main_dir / sub_dir
    upload_dir.mkdir(parents=True, exist_ok=True)

    uploaded_files = []
    skipped_files = []
    seen_names = set()
    for original_name, src_path in sources:
        if original_name in seen_names:
            skipped_files.append(original_name)
            continue
        seen_names.add(original_name)
        file_name = original_name
        relative_path = str(Path(main_dir) / sub_dir / file_name).replace("\\", "/")

        # 先检查是否已存在，避免覆盖已有文件
        existing = db_get(
            "SELECT id FROM items WHERE task_id = ? AND file_path = ?",
            (task_id, relative_path),
        )
        if existing:
            skipped_files.append(original_name)
            continue

        file_path = upload_dir / file_name
        if file_type == "video":
            video_meta = await asyncio.to_thread(_save_video_source, src_path, file_path, convert)
        else:
            shutil.copyfile(src_path, file_path)
            video_meta = {}
        result = db_run(
            "INSERT INTO items (task_id, file_path, file_name, file_type, status, annotation_data, fps, total_frames) "
            "VALUES (?, ?, ?, ?, 'pending', NULL, ?, ?)",
            (task_id, relative_path, original_name, file_type,
             video_meta.get("fps"), video_meta.get("total_frames")),
        )
        uploaded_files.append({
            "id": result["lastID"],
            "file_name": original_name,
            "file_path": relative_path,
            "file_type": file_type,
            "url": build_file_url(relative_path),
        })

    if cleanup_dir:
        shutil.rmtree(cleanup_dir, ignore_errors=True)

    _refresh_task_progress(task_id)
    _touch_task(task_id)

    sub_task = db_get("SELECT parent_task_id FROM tasks WHERE id = ?", (task_id,))
    if sub_task and sub_task.get("parent_task_id"):
        _refresh_main_task_from_sub(sub_task["parent_task_id"])

    return success({
        "uploaded": len(uploaded_files),
        "skipped": len(skipped_files),
        "skippedFiles": skipped_files,
        "fileType": file_type,
        "files": uploaded_files,
    }, "文件上传成功")


@router.post("/video/check")
async def check_video_files(
        files: list[UploadFile] = File(None),
        user: dict = Depends(authenticate_token),
):
    if not files:
        return error("没有上传文件", 400)

    _cleanup_stale_temp()

    tmp_dir = TMP_UPLOAD_DIR / uuid.uuid4().hex
    tmp_dir.mkdir(parents=True, exist_ok=True)

    infos = []
    manifest = []
    needs_convert = False
    try:
        seen = set()
        for f in files:
            name = repair_file_name_encoding(f.filename or "")
            if not name or name in seen:
                continue
            seen.add(name)
            path = tmp_dir / name
            with open(path, "wb") as out:
                while chunk := await f.read(1024 * 1024):
                    out.write(chunk)
            manifest.append(name)

            codec = ""
            if Path(name).suffix.lower() in VIDEO_EXTS:
                meta = probe_video_metadata(path)
                codec = (meta.get("codec_name") or "").lower()
            this_needs = codec in HEVC_CODECS
            needs_convert = needs_convert or this_needs
            infos.append({"name": name, "codec": codec, "needs_convert": this_needs})

        (tmp_dir / MANIFEST_NAME).write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return error("视频检测失败", 500)

    return success({
        "temp_token": tmp_dir.name,
        "needs_convert": needs_convert,
        "files": infos,
    }, "检测完成")


@router.delete("/video/check/{token}")
def cleanup_video_check(token: str, user: dict = Depends(authenticate_token)):
    token = _sanitize_temp_token(token)
    if not token:
        return error("无效的临时令牌", 400)
    tmp_dir = TMP_UPLOAD_DIR / token
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return success(None, "已清理")


@router.get("/{task_id}")
def get_task_by_id(task_id: int, user: dict = Depends(authenticate_token)):
    task = db_get("SELECT * FROM tasks WHERE id = ?", (task_id,))
    if not task:
        return error("任务不存在", 404)

    _refresh_task_progress(task_id)
    refreshed = db_get("SELECT * FROM tasks WHERE id = ?", (task_id,))
    items = db_all("SELECT * FROM items WHERE task_id = ? ORDER BY id ASC", (task_id,))
    annotations = db_all(
        "SELECT * FROM annotations WHERE item_id IN (SELECT id FROM items WHERE task_id = ?)",
        (task_id,),
    )
    amap = {a["item_id"]: a for a in annotations}
    enriched = _enrich_task_row(refreshed)

    return success({
        **enriched,
        "items": [_map_item_row(item, amap.get(item["id"])) for item in items],
    }, "获取任务详情成功")


@router.get("/{task_id}/stats")
def get_task_stats(task_id: int, user: dict = Depends(authenticate_token)):
    task = db_get("SELECT id FROM tasks WHERE id = ?", (task_id,))
    if not task:
        return error("任务不存在", 404)

    anns = db_all(
        "SELECT regions, categories FROM annotations WHERE item_id IN (SELECT id FROM items WHERE task_id = ?)",
        (task_id,),
    )

    # 先收集该任务下所有标注项中定义过的类别（去重）
    all_category_names = set()
    for ann in anns:
        cats = parse_json(ann.get("categories"), [])
        for cat in cats:
            cat_name = (cat.get("name") or "").strip()
            if cat_name:
                all_category_names.add(cat_name)

    # 统计每个类别在 regions 中的数量
    category_counts = {name: 0 for name in all_category_names}
    for ann in anns:
        regions = parse_json(ann.get("regions"), [])
        for region in regions:
            cat_name = (region.get("category") or "").strip()
            if not cat_name:
                continue
            category_counts[cat_name] = category_counts.get(cat_name, 0) + 1

    stats_list = [
        {"category": k, "count": category_counts[k]}
        for k in sorted(all_category_names, key=lambda x: -category_counts[x])
    ]
    total = sum(v for v in category_counts.values())

    return success({
        "categories": stats_list,
        "total": total,
    }, "获取标注统计成功")


@router.get("/{task_id}/items")
def get_task_items(task_id: int,
                   page: int = Query(1), pageSize: int = Query(20),
                   user: dict = Depends(authenticate_token)):
    current_page = max(1, page)
    limit = max(1, pageSize)
    offset = (current_page - 1) * limit

    task = db_get("SELECT id FROM tasks WHERE id = ?", (task_id,))
    if not task:
        return error("任务不存在", 404)

    count_row = db_get("SELECT COUNT(*) AS total FROM items WHERE task_id = ?", (task_id,))
    rows = db_all(
        "SELECT * FROM items WHERE task_id = ? ORDER BY id ASC LIMIT ? OFFSET ?",
        (task_id, limit, offset),
    )
    item_ids = [r["id"] for r in rows]
    amap = {}
    if item_ids:
        placeholders = ",".join("?" for _ in item_ids)
        anns = db_all(f"SELECT * FROM annotations WHERE item_id IN ({placeholders})", item_ids)
        amap = {a["item_id"]: a for a in anns}

    return success({
        "items": [_map_item_row(r, amap.get(r["id"])) for r in rows],
        "total": int(count_row["total"] or 0),
        "page": current_page,
        "pageSize": limit,
    }, "获取任务项列表成功")


@router.put("/{task_id}")
def update_task(task_id: int, request: dict, user: dict = Depends(authenticate_token)):
    fields = []
    values = []

    name = request.get("name")
    tp = request.get("type")
    status = request.get("status")
    members = request.get("members")
    assigned_to = request.get("assigned_to")

    if name is not None:
        trimmed = str(name).strip()
        if not trimmed:
            return error("任务名称不能为空", 400)
        fields.append("name = ?")
        values.append(trimmed)

    if tp is not None:
        nt = normalize_task_type(tp)
        if not nt:
            return error("无效的任务类型", 400)
        fields.append("type = ?")
        values.append(nt)

    if status is not None:
        fields.append("status = ?")
        values.append(status)

    if members is not None:
        fields.append("members = ?")
        values.append(json.dumps(normalize_member_ids(members)))

    if assigned_to is not None:
        fields.append("assigned_to = ?")
        values.append(int(assigned_to) if assigned_to else None)

    if not fields:
        return error("没有要更新的字段", 400)

    fields.append("updated_at = ?")
    values.append(format_date())

    result = db_run(
        f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?",
        values + [task_id],
    )
    if not result["changes"]:
        return error("任务不存在", 404)

    task = db_get("SELECT * FROM tasks WHERE id = ?", (task_id,))
    return success(_enrich_task_row(task), "任务更新成功")


@router.delete("/{task_id}")
def delete_task(task_id: int, user: dict = Depends(authenticate_token)):
    task = db_get("SELECT * FROM tasks WHERE id = ?", (task_id,))
    if not task:
        return error("任务不存在", 404)

    parent_task_id = task.get("parent_task_id")

    items = db_all("SELECT file_path FROM items WHERE task_id = ?", (task_id,))

    dirs = {image_dir / Path(it["file_path"]).parent for it in items if it.get("file_path")}
    parent_dirs = {d.parent for d in dirs}

    db_begin()
    try:
        db_run_tx("DELETE FROM annotations WHERE item_id IN (SELECT id FROM items WHERE task_id = ?)", (task_id,))
        db_run_tx("DELETE FROM items WHERE task_id = ?", (task_id,))
        db_run_tx("DELETE FROM tasks WHERE id = ?", (task_id,))
        db_commit()
    except Exception:
        db_rollback()
        return error("删除任务失败", 500)

    for d in dirs:
        if d.exists():
            shutil.rmtree(d)

    for p in parent_dirs:
        if p.exists() and p != image_dir and not any(p.iterdir()):
            p.rmdir()

    if parent_task_id:
        _refresh_main_task_from_sub(parent_task_id)

    return success(None, "任务删除成功")


@router.get("/{task_id}/export")
def export_task(task_id: int, user: dict = Depends(authenticate_token)):
    task = db_get("SELECT * FROM tasks WHERE id = ?", (task_id,))
    if not task:
        return error("任务不存在", 404)

    items = db_all("SELECT * FROM items WHERE task_id = ? ORDER BY id ASC", (task_id,))
    annotations = db_all(
        "SELECT * FROM annotations WHERE item_id IN (SELECT id FROM items WHERE task_id = ?)",
        (task_id,),
    )
    item_map = {item["id"]: item for item in items}
    amap = {a["item_id"]: _map_annotation_row(a, item_map.get(a["item_id"])) for a in annotations}

    safe_name = repair_file_name_encoding(task["name"]).replace("/", "_").replace("\\", "_")
    safe_name = "".join(c if c not in r'\/:*?"<>|' else "_" for c in safe_name)

    export_data = {
        "task": {
            "id": task["id"],
            "name": repair_file_name_encoding(task["name"]),
            "type": normalize_task_type(task["type"]) or task["type"],
            "status": task["status"],
            "created_at": task["created_at"],
            "total_items": task["total_items"],
            "completed_items": task["completed_items"],
        },
        "items": [
            {
                "id": item["id"],
                "file_name": repair_file_name_encoding(item["file_name"]),
                "file_path": item["file_path"],
                "file_type": item["file_type"],
                "status": item["status"],
                "annotation": amap.get(item["id"]),
            }
            for item in items
        ],
    }

    content = json.dumps(export_data, ensure_ascii=False, indent=2).encode("utf-8")
    filename = f"task-{task_id}-{safe_name}-export.json"
    encoded = encode_download_filename(filename)

    return StreamingResponse(
        iter([content]),
        media_type="application/json; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="task-{task_id}-export.json"; filename*=UTF-8\'\'{encoded}',
        },
    )


@router.post("/{task_id}/import")
async def import_task(task_id: int, file: UploadFile = File(...),
                      user: dict = Depends(authenticate_token)):
    if not file or not file.filename:
        return error("请上传文件", 400)

    task = db_get("SELECT id FROM tasks WHERE id = ?", (task_id,))
    if not task:
        return error("任务不存在", 404)

    content = await file.read()
    try:
        data = json.loads(content.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return error("无效的JSON文件", 400)

    imported_items = data.get("items", [])
    if not isinstance(imported_items, list):
        return error("无效的导入数据格式", 400)

    local_items = db_all("SELECT * FROM items WHERE task_id = ?", (task_id,))
    item_id_map = {item["id"]: item for item in local_items}
    item_name_map = {}
    for item in local_items:
        for candidate in build_file_name_candidates(item["file_name"]):
            if candidate not in item_name_map:
                item_name_map[candidate] = item

    imported = 0
    failed = 0

    db_begin()
    try:
        for imp_item in imported_items:
            candidates = build_file_name_candidates(imp_item.get("file_name", ""))
            local_item = item_id_map.get(imp_item.get("id"))
            if not local_item:
                for c in candidates:
                    if c in item_name_map:
                        local_item = item_name_map[c]
                        break
            if not local_item:
                failed += 1
                continue

            next_status = (imp_item.get("annotation") or {}).get("status") or imp_item.get("status", "pending")
            db_run_tx("UPDATE items SET status = ? WHERE id = ?", (next_status, local_item["id"]))

            ann = imp_item.get("annotation")
            if ann:
                jev = ann.get("jev")
                db_run_tx(
                    "INSERT INTO annotations (item_id, tool_type, regions, frames, categories, messages, jev, image_width, image_height, status, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now')) "
                    "ON CONFLICT(item_id) DO UPDATE SET "
                    "tool_type = excluded.tool_type, regions = excluded.regions, frames = excluded.frames, "
                    "categories = excluded.categories, messages = excluded.messages, jev = excluded.jev, "
                    "image_width = excluded.image_width, image_height = excluded.image_height, "
                    "status = excluded.status, updated_at = datetime('now')",
                    (local_item["id"], ann.get("tool_type"),
                     json.dumps(ann.get("regions", [])),
                     json.dumps(ann.get("frames", [])),
                     json.dumps(ann.get("categories", [])),
                     json.dumps(ann.get("messages", [])),
                     json.dumps(jev, ensure_ascii=False) if isinstance(jev, (dict, list)) else None,
                     int(ann.get("image_width") or 0),
                     int(ann.get("image_height") or 0),
                     next_status),
                )
            imported += 1
        db_commit()
    except Exception:
        db_rollback()
        return error("导入失败", 500)

    _refresh_task_progress(task_id)
    _touch_task(task_id)

    sub_task = db_get("SELECT parent_task_id FROM tasks WHERE id = ?", (task_id,))
    if sub_task and sub_task.get("parent_task_id"):
        _refresh_main_task_from_sub(sub_task["parent_task_id"])

    return success({"imported": imported, "failed": failed}, "导入成功")
