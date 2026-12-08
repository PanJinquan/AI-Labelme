import json
import math
import shutil
from pathlib import Path
from fastapi import APIRouter, Depends, UploadFile, File, Query
from fastapi.responses import StreamingResponse
from config import config
from config.database import db_get, db_all, db_run, db_run_tx, db_begin, db_commit, db_rollback
from middleware.auth import authenticate_token
from utils.response import success, error
from utils.helpers import (format_date, parse_json, normalize_task_type, normalize_member_ids,
                           repair_file_name_encoding, build_file_url, build_file_name_candidates,
                           encode_download_filename
                           )

router = APIRouter(redirect_slashes=False)

image_dir = Path(config.image_dir)
image_dir.mkdir(parents=True, exist_ok=True)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO_EXTS = {".mp4", ".avi"}


def _enrich_main_task_row(row):
    total = int(row.get("total_items") or 0)
    annotated = int(row.get("completed_items") or 0)
    return {
        **row,
        "type": normalize_task_type(row["type"]) or row["type"],
        "created_at": row["created_at"],
        "createdAt": row["created_at"],
        "totalCount": total,
        "annotatedCount": annotated,
        "progress": round((annotated / total) * 100) if total > 0 else 0,
    }


def _refresh_main_task_progress(main_task_id):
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


@router.post("")
def create_main_task(request: dict, user: dict = Depends(authenticate_token)):
    name = request.get("name", "")
    tp = request.get("type", "")
    description = request.get("description", "")
    created_by = user["id"]
    created_at = format_date()
    normalized_type = normalize_task_type(tp)

    if not name or not str(name).strip():
        return error("任务名称不能为空", 400)
    if not normalized_type:
        return error("无效的任务类型", 400)

    result = db_run(
        "INSERT INTO main_tasks (name, type, description, created_by, created_at, total_items, completed_items) "
        "VALUES (?, ?, ?, ?, ?, 0, 0)",
        (str(name).strip(), normalized_type, str(description).strip(), created_by, created_at),
    )
    return success({
        "id": result["lastID"],
        "name": str(name).strip(),
        "type": normalized_type,
        "description": str(description).strip(),
        "created_by": created_by,
        "created_at": created_at,
        "createdAt": created_at,
    }, "主任务创建成功", 201)


@router.get("")
def get_main_tasks(
        name: str = Query(None), type: str = Query(None),
        page: int = Query(1), pageSize: int = Query(20),
        user: dict = Depends(authenticate_token),
):
    current_page = max(1, page)
    limit = max(1, pageSize)
    offset = (current_page - 1) * limit
    normalized_type = normalize_task_type(type) if type else None

    conditions = ["1 = 1"]
    params = []

    if name:
        conditions.append("name LIKE ?")
        params.append(f"%{str(name).strip()}%")
    if type:
        if not normalized_type:
            return success({"items": [], "list": [], "total": 0, "page": current_page, "pageSize": limit},
                           "获取主任务列表成功")
        conditions.append("type = ?")
        params.append(normalized_type)

    where = " AND ".join(conditions)
    count_row = db_get(f"SELECT COUNT(*) AS total FROM main_tasks WHERE {where}", params)
    total = int(count_row["total"] or 0)
    rows = db_all(
        f"SELECT * FROM main_tasks WHERE {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
        params + [limit, offset],
    )
    items = [_enrich_main_task_row(r) for r in rows]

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
    }, "获取主任务列表成功")


@router.get("/{main_task_id}")
def get_main_task_by_id(main_task_id: int, user: dict = Depends(authenticate_token)):
    main_task = db_get("SELECT * FROM main_tasks WHERE id = ?", (main_task_id,))
    if not main_task:
        return error("主任务不存在", 404)

    _refresh_main_task_progress(main_task_id)
    refreshed = db_get("SELECT * FROM main_tasks WHERE id = ?", (main_task_id,))

    sub_tasks = db_all(
        "SELECT t.*, u.username as assigned_username, u.name as assigned_name "
        "FROM tasks t LEFT JOIN users u ON t.assigned_to = u.id "
        "WHERE t.parent_task_id = ? ORDER BY t.id ASC",
        (main_task_id,),
    )

    enriched_sub_tasks = []
    for st in sub_tasks:
        st = dict(st)
        st_total = int(st.get("total_items") or 0)
        st_annotated = int(st.get("completed_items") or 0)
        enriched_sub_tasks.append({
            "id": st["id"],
            "name": st["name"],
            "type": normalize_task_type(st["type"]) or st["type"],
            "status": st.get("status", "pending"),
            "assigned_to": st.get("assigned_to"),
            "assigned_username": st.get("assigned_username"),
            "assigned_name": st.get("assigned_name"),
            "created_at": st["created_at"],
            "createdAt": st["created_at"],
            "totalCount": st_total,
            "annotatedCount": st_annotated,
            "progress": round((st_annotated / st_total) * 100) if st_total > 0 else 0,
        })

    return success({
        **_enrich_main_task_row(refreshed),
        "sub_tasks": enriched_sub_tasks,
        "subTasks": enriched_sub_tasks,
    }, "获取主任务详情成功")


@router.put("/{main_task_id}")
def update_main_task(main_task_id: int, request: dict, user: dict = Depends(authenticate_token)):
    fields = []
    values = []

    name = request.get("name")
    tp = request.get("type")
    description = request.get("description")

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

    if description is not None:
        fields.append("description = ?")
        values.append(str(description).strip())

    if not fields:
        return error("没有要更新的字段", 400)

    result = db_run(
        f"UPDATE main_tasks SET {', '.join(fields)} WHERE id = ?",
        values + [main_task_id],
    )
    if not result["changes"]:
        return error("主任务不存在", 404)

    main_task = db_get("SELECT * FROM main_tasks WHERE id = ?", (main_task_id,))
    return success(_enrich_main_task_row(main_task), "主任务更新成功")


@router.delete("/{main_task_id}")
def delete_main_task(main_task_id: int, user: dict = Depends(authenticate_token)):
    main_task = db_get("SELECT id FROM main_tasks WHERE id = ?", (main_task_id,))
    if not main_task:
        return error("主任务不存在", 404)

    items = db_all(
        "SELECT i.file_path FROM items i "
        "INNER JOIN tasks t ON i.task_id = t.id "
        "WHERE t.parent_task_id = ?",
        (main_task_id,),
    )
    dirs = {image_dir / Path(it["file_path"]).parent for it in items if it.get("file_path")}
    parent_dirs = {d.parent for d in dirs}

    db_begin()
    try:
        db_run_tx(
            "DELETE FROM annotations WHERE item_id IN "
            "(SELECT i.id FROM items i INNER JOIN tasks t ON i.task_id = t.id WHERE t.parent_task_id = ?)",
            (main_task_id,),
        )
        db_run_tx(
            "DELETE FROM items WHERE task_id IN (SELECT id FROM tasks WHERE parent_task_id = ?)",
            (main_task_id,),
        )
        db_run_tx("DELETE FROM tasks WHERE parent_task_id = ?", (main_task_id,))
        db_run_tx("DELETE FROM main_tasks WHERE id = ?", (main_task_id,))
        db_commit()
    except Exception:
        db_rollback()
        return error("删除主任务失败", 500)

    for d in dirs:
        if d.exists():
            shutil.rmtree(d)

    for p in parent_dirs:
        if p.exists() and p != image_dir and not any(p.iterdir()):
            p.rmdir()

    return success(None, "主任务删除成功")


@router.get("/{main_task_id}/export")
def export_main_task(main_task_id: int, user: dict = Depends(authenticate_token)):
    main_task = db_get("SELECT * FROM main_tasks WHERE id = ?", (main_task_id,))
    if not main_task:
        return error("主任务不存在", 404)

    sub_tasks = db_all("SELECT id, name FROM tasks WHERE parent_task_id = ?", (main_task_id,))
    if not sub_tasks:
        return error("该主任务下没有子任务", 400)

    sub_task_ids = [st["id"] for st in sub_tasks]
    placeholders = ",".join("?" for _ in sub_task_ids)
    items = db_all(
        f"SELECT * FROM items WHERE task_id IN ({placeholders}) ORDER BY id ASC",
        sub_task_ids,
    )
    item_ids = [it["id"] for it in items]
    amap = {}
    if item_ids:
        ann_placeholders = ",".join("?" for _ in item_ids)
        annotations = db_all(
            f"SELECT * FROM annotations WHERE item_id IN ({ann_placeholders})",
            item_ids,
        )
        item_map = {it["id"]: it for it in items}
        amap = {a["item_id"]: _map_annotation_row(a, item_map.get(a["item_id"])) for a in annotations}

    safe_name = repair_file_name_encoding(main_task["name"]).replace("/", "_").replace("\\", "_")
    safe_name = "".join(c if c not in r'\/:*?"<>|' else "_" for c in safe_name)

    export_data = {
        "main_task": {
            "id": main_task["id"],
            "name": repair_file_name_encoding(main_task["name"]),
            "type": normalize_task_type(main_task["type"]) or main_task["type"],
            "description": main_task.get("description", ""),
            "created_at": main_task["created_at"],
            "total_items": main_task["total_items"],
            "completed_items": main_task["completed_items"],
        },
        "sub_tasks": [
            {"id": st["id"], "name": st["name"]}
            for st in sub_tasks
        ],
        "items": [
            {
                "id": item["id"],
                "task_id": item["task_id"],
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
    encoded = encode_download_filename(f"main-task-{main_task_id}-{safe_name}-export.json")

    return StreamingResponse(
        iter([content]),
        media_type="application/json; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="main-task-{main_task_id}-export.json"; filename*=UTF-8\'\'{encoded}',
        },
    )


@router.post("/{main_task_id}/import")
async def import_main_task(main_task_id: int, file: UploadFile = File(...),
                           user: dict = Depends(authenticate_token)):
    if not file or not file.filename:
        return error("请上传文件", 400)

    main_task = db_get("SELECT id FROM main_tasks WHERE id = ?", (main_task_id,))
    if not main_task:
        return error("主任务不存在", 404)

    content = await file.read()
    try:
        data = json.loads(content.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return error("无效的JSON文件", 400)

    imported_items = data.get("items", [])
    if not isinstance(imported_items, list):
        return error("无效的导入数据格式", 400)

    sub_task_ids = [st["id"] for st in db_all("SELECT id FROM tasks WHERE parent_task_id = ?", (main_task_id,))]
    if not sub_task_ids:
        return error("该主任务下没有子任务", 400)

    placeholders = ",".join("?" for _ in sub_task_ids)
    local_items = db_all(f"SELECT * FROM items WHERE task_id IN ({placeholders})", sub_task_ids)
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

    _refresh_main_task_progress(main_task_id)
    return success({"imported": imported, "failed": failed}, "导入成功")
