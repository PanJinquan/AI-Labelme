import json
import mimetypes
from fastapi import APIRouter, Depends
from config.config import logger
from config.database import db_get, db_all, db_run, db_run_tx, db_begin, db_commit, db_rollback
from middleware.auth import authenticate_token
from utils.response import success, error
from utils.helpers import parse_json, normalize_member_ids, format_date
from fastapi.responses import FileResponse, Response
from pathlib import Path
from config import config

image_dir = Path(config.image_dir)

router = APIRouter(redirect_slashes=False)

DEFAULT_SYSTEM_PROMPTS = [
    '你是一名专业的图像/视频问答标注助手，负责根据内容回答用户问题。',
    '你是一名专业的视觉问答标注助手。请严格依据图像中可见内容回答，不推测不可见信息；若无法确认，请明确说明\u201c图中无法确定\u201d。',
    '请使用简洁、准确、客观的中文回答问题，优先描述图像中的主体、属性、位置、数量和关系，避免主观臆测与重复表述。',
    '当问题涉及数量、颜色、动作、场景或相对位置时，请先识别关键目标，再给出直接答案；若图像模糊或遮挡严重，请说明存在不确定性。',
]

DEFAULT_FAQS = [
    "请详细这张图片",
    "请详细这个视频",
    "请描述这个视频片段的关键过程",
    "该视频片段中的目标在做什么？",
    "图中主要物体是什么？",
    "图中人物或物体正在做什么？",
    "图中目标位于画面的什么位置？",
]

DEFAULT_CATEGORY_TEMPLATES = [
    {
        "id": "tpl_default_vqa",
        "name": "通用类别",
        "categories": [
            {"id": "cat_person", "name": "人物", "color": "#E6194B", "lineWidth": 2},
            {"id": "cat_vehicle", "name": "车辆", "color": "#4363D8", "lineWidth": 2},
            {"id": "cat_animal", "name": "动物", "color": "#3CB44B", "lineWidth": 2},
            {"id": "cat_object", "name": "物体", "color": "#F58231", "lineWidth": 2},
            {"id": "cat_scene", "name": "场景", "color": "#911EB4", "lineWidth": 2},
        ],
    },
    {
        "id": "tpl_coco",
        "name": "COCO",
        "categories": [
            {"id": "coco_person", "name": "person", "color": "#E6194B", "lineWidth": 2},
            {"id": "coco_bicycle", "name": "bicycle", "color": "#3CB44B", "lineWidth": 2},
            {"id": "coco_car", "name": "car", "color": "#4363D8", "lineWidth": 2},
            {"id": "coco_motorcycle", "name": "motorcycle", "color": "#F58231", "lineWidth": 2},
            {"id": "coco_airplane", "name": "airplane", "color": "#911EB4", "lineWidth": 2},
            {"id": "coco_bus", "name": "bus", "color": "#42D4F4", "lineWidth": 2},
            {"id": "coco_train", "name": "train", "color": "#F032E6", "lineWidth": 2},
            {"id": "coco_truck", "name": "truck", "color": "#BFEF45", "lineWidth": 2},
            {"id": "coco_boat", "name": "boat", "color": "#FABED4", "lineWidth": 2},
            {"id": "coco_traffic_light", "name": "traffic light", "color": "#469990", "lineWidth": 2},
            {"id": "coco_fire_hydrant", "name": "fire hydrant", "color": "#DCBEFF", "lineWidth": 2},
            {"id": "coco_stop_sign", "name": "stop sign", "color": "#9A6324", "lineWidth": 2},
            {"id": "coco_parking_meter", "name": "parking meter", "color": "#800000", "lineWidth": 2},
            {"id": "coco_bench", "name": "bench", "color": "#AAFFC3", "lineWidth": 2},
            {"id": "coco_bird", "name": "bird", "color": "#808000", "lineWidth": 2},
            {"id": "coco_cat", "name": "cat", "color": "#FFD8B1", "lineWidth": 2},
            {"id": "coco_dog", "name": "dog", "color": "#000075", "lineWidth": 2},
            {"id": "coco_horse", "name": "horse", "color": "#A9A9A9", "lineWidth": 2},
            {"id": "coco_sheep", "name": "sheep", "color": "#FFE119", "lineWidth": 2},
            {"id": "coco_cow", "name": "cow", "color": "#C0C0C0", "lineWidth": 2},
            {"id": "coco_elephant", "name": "elephant", "color": "#E6BEFF", "lineWidth": 2},
            {"id": "coco_bear", "name": "bear", "color": "#8B4513", "lineWidth": 2},
            {"id": "coco_zebra", "name": "zebra", "color": "#1A1A1A", "lineWidth": 2},
            {"id": "coco_giraffe", "name": "giraffe", "color": "#FFD700", "lineWidth": 2},
            {"id": "coco_backpack", "name": "backpack", "color": "#00CED1", "lineWidth": 2},
            {"id": "coco_umbrella", "name": "umbrella", "color": "#FF6347", "lineWidth": 2},
            {"id": "coco_handbag", "name": "handbag", "color": "#9370DB", "lineWidth": 2},
            {"id": "coco_tie", "name": "tie", "color": "#2E8B57", "lineWidth": 2},
            {"id": "coco_suitcase", "name": "suitcase", "color": "#CD853F", "lineWidth": 2},
            {"id": "coco_frisbee", "name": "frisbee", "color": "#4682B4", "lineWidth": 2},
            {"id": "coco_skis", "name": "skis", "color": "#8FBC8F", "lineWidth": 2},
            {"id": "coco_snowboard", "name": "snowboard", "color": "#DDA0DD", "lineWidth": 2},
            {"id": "coco_sports_ball", "name": "sports ball", "color": "#FF8C00", "lineWidth": 2},
            {"id": "coco_kite", "name": "kite", "color": "#20B2AA", "lineWidth": 2},
            {"id": "coco_baseball_bat", "name": "baseball bat", "color": "#A0522D", "lineWidth": 2},
            {"id": "coco_baseball_glove", "name": "baseball glove", "color": "#778899", "lineWidth": 2},
            {"id": "coco_skateboard", "name": "skateboard", "color": "#BDB76B", "lineWidth": 2},
            {"id": "coco_surfboard", "name": "surfboard", "color": "#6495ED", "lineWidth": 2},
            {"id": "coco_tennis_racket", "name": "tennis racket", "color": "#D2691E", "lineWidth": 2},
            {"id": "coco_bottle", "name": "bottle", "color": "#66CDAA", "lineWidth": 2},
            {"id": "coco_wine_glass", "name": "wine glass", "color": "#BA55D3", "lineWidth": 2},
            {"id": "coco_cup", "name": "cup", "color": "#F4A460", "lineWidth": 2},
            {"id": "coco_fork", "name": "fork", "color": "#5F9EA0", "lineWidth": 2},
            {"id": "coco_knife", "name": "knife", "color": "#DB7093", "lineWidth": 2},
            {"id": "coco_spoon", "name": "spoon", "color": "#3CB371", "lineWidth": 2},
            {"id": "coco_bowl", "name": "bowl", "color": "#CD5C5C", "lineWidth": 2},
            {"id": "coco_banana", "name": "banana", "color": "#FFE135", "lineWidth": 2},
            {"id": "coco_apple", "name": "apple", "color": "#FF3030", "lineWidth": 2},
            {"id": "coco_sandwich", "name": "sandwich", "color": "#DEB887", "lineWidth": 2},
            {"id": "coco_orange", "name": "orange", "color": "#FFA500", "lineWidth": 2},
            {"id": "coco_broccoli", "name": "broccoli", "color": "#228B22", "lineWidth": 2},
            {"id": "coco_carrot", "name": "carrot", "color": "#FF7F50", "lineWidth": 2},
            {"id": "coco_hot_dog", "name": "hot dog", "color": "#B22222", "lineWidth": 2},
            {"id": "coco_pizza", "name": "pizza", "color": "#DAA520", "lineWidth": 2},
            {"id": "coco_donut", "name": "donut", "color": "#C71585", "lineWidth": 2},
            {"id": "coco_cake", "name": "cake", "color": "#FF69B4", "lineWidth": 2},
            {"id": "coco_chair", "name": "chair", "color": "#8B008B", "lineWidth": 2},
            {"id": "coco_couch", "name": "couch", "color": "#556B2F", "lineWidth": 2},
            {"id": "coco_potted_plant", "name": "potted plant", "color": "#32CD32", "lineWidth": 2},
            {"id": "coco_bed", "name": "bed", "color": "#9932CC", "lineWidth": 2},
            {"id": "coco_dining_table", "name": "dining table", "color": "#8B0000", "lineWidth": 2},
            {"id": "coco_toilet", "name": "toilet", "color": "#00FA9A", "lineWidth": 2},
            {"id": "coco_tv", "name": "tv", "color": "#4B0082", "lineWidth": 2},
            {"id": "coco_laptop", "name": "laptop", "color": "#2F4F4F", "lineWidth": 2},
            {"id": "coco_mouse", "name": "mouse", "color": "#6A5ACD", "lineWidth": 2},
            {"id": "coco_remote", "name": "remote", "color": "#708090", "lineWidth": 2},
            {"id": "coco_keyboard", "name": "keyboard", "color": "#B0C4DE", "lineWidth": 2},
            {"id": "coco_cell_phone", "name": "cell phone", "color": "#FF4500", "lineWidth": 2},
            {"id": "coco_microwave", "name": "microwave", "color": "#98FB98", "lineWidth": 2},
            {"id": "coco_oven", "name": "oven", "color": "#D3D3D3", "lineWidth": 2},
            {"id": "coco_toaster", "name": "toaster", "color": "#FFC0CB", "lineWidth": 2},
            {"id": "coco_sink", "name": "sink", "color": "#ADD8E6", "lineWidth": 2},
            {"id": "coco_refrigerator", "name": "refrigerator", "color": "#F0E68C", "lineWidth": 2},
            {"id": "coco_book", "name": "book", "color": "#87CEEB", "lineWidth": 2},
            {"id": "coco_clock", "name": "clock", "color": "#BC8F8F", "lineWidth": 2},
            {"id": "coco_vase", "name": "vase", "color": "#DA70D6", "lineWidth": 2},
            {"id": "coco_scissors", "name": "scissors", "color": "#B8860B", "lineWidth": 2},
            {"id": "coco_teddy_bear", "name": "teddy bear", "color": "#FFB6C1", "lineWidth": 2},
            {"id": "coco_hair_drier", "name": "hair drier", "color": "#7B68EE", "lineWidth": 2},
            {"id": "coco_toothbrush", "name": "toothbrush", "color": "#48D1CC", "lineWidth": 2}
        ]
    }
]

FALLBACK_VQA_PRESETS = [
    {"name": "qwen3-vl-plus", "label": "qwen3-vl-plus", "default_api_url": "https://dashscope.aliyuncs.com/compatible-mode/v1"},
    {"name": "qwen-vl-max", "label": "qwen-vl-max", "default_api_url": "https://dashscope.aliyuncs.com/compatible-mode/v1"},
    {"name": "qwen-vl-plus", "label": "qwen-vl-plus", "default_api_url": "https://dashscope.aliyuncs.com/compatible-mode/v1"},
    {"name": "kimi-k2.6", "label": "kimi-k2.6", "default_api_url": "https://api.moonshot.cn/v1"},
]

DEFAULT_JEV_TEMPLATES = []

DEFAULT_ANNOTATION_SETTINGS = {
    "system_prompts": DEFAULT_SYSTEM_PROMPTS,
    "faqs": DEFAULT_FAQS,
    "category_templates": DEFAULT_CATEGORY_TEMPLATES,
    "jev_templates": DEFAULT_JEV_TEMPLATES,
    "video_step": 5,
    "playback_speed": 1,
    "video_fps": 2,
    "sam_epsilon": 0.001,
    "vqa_preset_models": FALLBACK_VQA_PRESETS,
}


@router.get("/image/{file_path:path}")
def serve_upload(file_path: str):
    full_path = image_dir / file_path
    full_path = full_path.resolve()
    if not str(full_path).startswith(str(image_dir.resolve())):
        return Response(status_code=403)

    if not full_path.exists() or not full_path.is_file():
        return Response(status_code=404)

    media_type, _ = mimetypes.guess_type(str(full_path))
    return FileResponse(str(full_path), media_type=media_type)


@router.get("/tasks/{task_id}/items")
def get_items_by_task_id(task_id: int, user: dict = Depends(authenticate_token)):
    logger.info(f"call api")
    items = db_all("SELECT * FROM items WHERE task_id = ? ORDER BY id ASC", (task_id,))
    annotations = db_all(
        "SELECT * FROM annotations WHERE item_id IN (SELECT id FROM items WHERE task_id = ?)",
        (task_id,),
    )
    amap = {a["item_id"]: a for a in annotations}
    result = []
    for item in items:
        ann = amap.get(item["id"])
        result.append({
            **item,
            "annotation": map_annotation_row(ann, item),
            "annotation_data": map_annotation_row(ann, item),
        })
    return success(result, "获取标注项列表成功")


@router.get("/items/{item_id}")
def get_item_detail(item_id: int, user: dict = Depends(authenticate_token)):
    logger.info(f"call api")
    item = db_get("SELECT * FROM items WHERE id = ?", (item_id,))
    if not item:
        return error("标注项不存在", 404)
    ann = db_get("SELECT * FROM annotations WHERE item_id = ?", (item_id,))
    return success({
        **item,
        "annotation": map_annotation_row(ann, item),
        "annotation_data": map_annotation_row(ann, item),
    }, "获取标注项详情成功")


@router.get("/tasks/{task_id}/items/{item_id}/annotation")
def get_task_item_annotation(task_id: int, item_id: int, user: dict = Depends(authenticate_token)):
    item = db_get("SELECT id, task_id, file_name FROM items WHERE id = ? AND task_id = ?", (item_id, task_id))
    if not item:
        return error("标注项不存在", 404)
    logger.info(f"call api,file_name: {item.get('file_name', '')}")
    ann = db_get("SELECT * FROM annotations WHERE item_id = ?", (item_id,))
    result = map_annotation_row(ann, item)
    task = db_get("SELECT categories FROM tasks WHERE id = ?", (item["task_id"],))
    tc = parse_json(task.get("categories") if task else None, None)
    if isinstance(tc, list):
        result["categories"] = tc
    return success(result, "获取标注数据成功")


@router.post("/tasks/{task_id}/items/{item_id}/annotation")
@router.post("/save")
def save_annotation(task_id: int = 0, item_id: int = 0,
                    user: dict = Depends(authenticate_token),
                    request: dict = None):
    logger.info(f"call api")
    if request is None:
        request = {}
    item_id = item_id or request.get("item_id", 0)
    task_id = task_id or request.get("taskId", 0)
    tool_type = request.get("tool_type")
    regions = request.get("regions", [])
    messages = request.get("messages", [])
    jev = request.get("jev")
    categories = request.get("categories", [])
    status = request.get("status", "")
    frames = request.get("frames", [])
    image_width = request.get("image_width", 0)
    image_height = request.get("image_height", 0)

    if not item_id:
        return error("item_id 不能为空", 400)

    params = (item_id, task_id) if task_id else (item_id,)
    task_filter = " AND task_id = ?" if task_id else ""
    item = db_get(f"SELECT id, task_id, file_name FROM items WHERE id = ?{task_filter}", params)
    if not item:
        return error("标注项不存在", 404)

    next_status = _normalize_status(status, regions, messages, jev)
    cats_json = json.dumps(categories if isinstance(categories, list) else [], ensure_ascii=False)
    msgs_json = json.dumps(messages if isinstance(messages, list) else [], ensure_ascii=False)
    jev_json = json.dumps(jev, ensure_ascii=False) if isinstance(jev, (dict, list)) else None

    db_run(
        "INSERT INTO annotations (item_id, tool_type, regions, frames, categories, messages, jev, image_width, image_height, status, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), datetime('now')) "
        "ON CONFLICT(item_id) DO UPDATE SET "
        "tool_type = excluded.tool_type, regions = excluded.regions, frames = excluded.frames, "
        "categories = excluded.categories, messages = excluded.messages, jev = excluded.jev, "
        "image_width = excluded.image_width, image_height = excluded.image_height, "
        "status = excluded.status, updated_at = datetime('now')",
        (item_id, tool_type, json.dumps(regions), json.dumps(_normalize_frames(frames)),
         cats_json, msgs_json, jev_json, int(image_width or 0), int(image_height or 0), next_status),
    )
    db_run("UPDATE items SET status = ? WHERE id = ?", (next_status, item_id))
    _refresh_task_progress(item["task_id"])
    db_run("UPDATE tasks SET categories = ? WHERE id = ?", (cats_json, item["task_id"]))
    _touch_task(item["task_id"])

    ann = db_get("SELECT * FROM annotations WHERE item_id = ?", (item_id,))
    return success(map_annotation_row(ann, item), "保存标注成功")


@router.delete("/tasks/{task_id}/items/{item_id}/annotation")
@router.delete("/items/{item_id}")
def delete_annotation(task_id: int = 0, item_id: int = 0, user: dict = Depends(authenticate_token)):
    logger.info(f"call api")
    params = (item_id, task_id) if task_id else (item_id,)
    task_filter = " AND task_id = ?" if task_id else ""
    item = db_get(f"SELECT id, task_id FROM items WHERE id = ?{task_filter}", params)
    if not item:
        return error("标注项不存在", 404)
    db_run("DELETE FROM annotations WHERE item_id = ?", (item_id,))
    db_run("UPDATE items SET status = 'pending' WHERE id = ?", (item_id,))
    _refresh_task_progress(item["task_id"])
    _touch_task(item["task_id"])
    return success(None, "标注数据删除成功")


@router.delete("/tasks/{task_id}/items/{item_id}")
def delete_item(task_id: int, item_id: int, user: dict = Depends(authenticate_token)):
    logger.info(f"call api")
    import os
    item = db_get("SELECT id, task_id, file_path FROM items WHERE id = ? AND task_id = ?",
                  (item_id, task_id))
    if not item:
        return error("标注项不存在", 404)

    db_begin()
    try:
        db_run_tx("DELETE FROM annotations WHERE item_id = ?", (item_id,))
        db_run_tx("DELETE FROM items WHERE id = ?", (item_id,))
        db_commit()
    except Exception:
        db_rollback()
        return error("删除标注项失败", 500)

    if item.get("file_path"):
        file_path = image_dir / item["file_path"]
        if file_path.exists():
            file_path.unlink()
        sub_dir = file_path.parent
        if sub_dir.exists() and not any(sub_dir.iterdir()):
            sub_dir.rmdir()
        main_dir = sub_dir.parent
        if main_dir != image_dir and main_dir.exists() and not any(main_dir.iterdir()):
            main_dir.rmdir()

    _refresh_task_progress(item["task_id"])
    _touch_task(item["task_id"])
    return success(None, "标注项及其数据删除成功")


@router.post("/tasks/{task_id}/categories")
async def save_task_categories(request: dict, task_id: int, user: dict = Depends(authenticate_token)):
    """保存任务级别的标注类别到数据库"""
    logger.info(f"save_task_categories: task_id={task_id}")

    task = db_get("SELECT id FROM tasks WHERE id = ?", (task_id,))
    if not task:
        return error("任务不存在", 404)

    categories = request.get("categories", []) if request else []
    cats_json = json.dumps(categories if isinstance(categories, list) else [], ensure_ascii=False)

    db_run("UPDATE tasks SET categories = ? WHERE id = ?", (cats_json, task_id))
    _touch_task(task_id)
    return success(None, "类别保存成功")


@router.put("/tasks/{task_id}/categories/sync")
def sync_task_categories(request: dict, task_id: int, user: dict = Depends(authenticate_token)):
    """批量同步类别修改：将任务中所有标注项的旧类别名替换为新类别名、颜色和线宽"""
    logger.info(f"sync_task_categories: task_id={task_id}")

    task = db_get("SELECT id, categories FROM tasks WHERE id = ?", (task_id,))
    if not task:
        return error("任务不存在", 404)

    old_name = request.get("oldName", "")
    new_category = request.get("newCategory", {})
    new_name = new_category.get("name", "")
    new_color = new_category.get("color", "")
    new_line_width = new_category.get("lineWidth", 2)
    categories = request.get("categories", [])

    if not old_name:
        return error("oldName 不能为空", 400)

    annotations = db_all(
        "SELECT a.id, a.item_id, a.regions FROM annotations a "
        "INNER JOIN items i ON a.item_id = i.id WHERE i.task_id = ?",
        (task_id,),
    )

    affected_count = 0

    for ann in annotations:
        regions = parse_json(ann.get("regions"), [])
        modified = False

        if isinstance(regions, dict):
            # 视频帧存储格式: { frame: [region, ...], ... }
            for frame_key, frame_regions in regions.items():
                if isinstance(frame_regions, list):
                    if _apply_category_edit(frame_regions, old_name, new_name, new_color, new_line_width):
                        modified = True
        elif isinstance(regions, list):
            if _apply_category_edit(regions, old_name, new_name, new_color, new_line_width):
                modified = True

        if modified:
            db_run(
                "UPDATE annotations SET regions = ?, updated_at = datetime('now') WHERE id = ?",
                (json.dumps(regions), ann["id"]),
            )
            affected_count += 1

    # 更新任务级别类别
    cats_updated = False
    if isinstance(categories, list) and len(categories) > 0:
        cats_json = json.dumps(categories, ensure_ascii=False)
        db_run("UPDATE tasks SET categories = ? WHERE id = ?", (cats_json, task_id))
        cats_updated = True

    if affected_count > 0 or cats_updated:
        _touch_task(task_id)

    logger.info(f"sync_task_categories: {affected_count} annotations updated")
    return success({"affectedCount": affected_count}, f"已同步 {affected_count} 个标注项")


def _apply_category_edit(region_list, old_name, new_name, new_color, new_line_width):
    """对 region 列表应用类别修改，返回是否有变更"""
    if not isinstance(region_list, list):
        return False
    modified = False
    for region in region_list:
        if not isinstance(region, dict):
            continue
        if region.get("category") == old_name:
            region["category"] = new_name
            modified = True
        if region.get("category") == new_name:
            if region.get("color") != new_color:
                region["color"] = new_color
                modified = True
            if region.get("lineWidth") != new_line_width:
                region["lineWidth"] = new_line_width
                modified = True
    return modified


@router.post("/items/{item_id}/complete")
def complete_annotation(item_id: int, user: dict = Depends(authenticate_token)):
    logger.info(f"call api")
    item = db_get("SELECT id, task_id FROM items WHERE id = ?", (item_id,))
    if not item:
        return error("标注项不存在", 404)
    db_run("UPDATE annotations SET status = 'completed', updated_at = datetime('now') WHERE item_id = ?", (item_id,))
    db_run("UPDATE items SET status = 'completed' WHERE id = ?", (item_id,))
    _refresh_task_progress(item["task_id"])
    _touch_task(item["task_id"])
    return success({"item_id": item_id}, "标注项标记为已完成")


@router.get("/settings")
def get_annotation_settings(user: dict = Depends(authenticate_token)):
    logger.info(f"call api")
    user_id = user["id"]
    rows = db_all(
        "SELECT key, value FROM settings WHERE user_id = ? AND key IN (?, ?, ?, ?, ?, ?, ?, ?)",
        (user_id, "system_prompts", "faqs", "category_templates", "jev_templates", "video_step", "playback_speed",
         "video_fps", "sam_epsilon"),
    )
    settings = {**DEFAULT_ANNOTATION_SETTINGS}
    existing_keys = {r["key"] for r in rows}

    for row in rows:
        k = row["key"]
        if k == "video_step":
            settings[k] = int(row["value"] or DEFAULT_ANNOTATION_SETTINGS["video_step"])
        elif k == "playback_speed":
            settings[k] = float(row["value"] or DEFAULT_ANNOTATION_SETTINGS["playback_speed"])
        elif k == "video_fps":
            settings[k] = float(row["value"] or DEFAULT_ANNOTATION_SETTINGS["video_fps"])
        elif k == "sam_epsilon":
            settings[k] = float(row["value"] or DEFAULT_ANNOTATION_SETTINGS["sam_epsilon"])
        elif k in ("system_prompts", "faqs"):
            settings[k] = _normalize_string_array(
                parse_json(row["value"], DEFAULT_ANNOTATION_SETTINGS[k]),
                DEFAULT_ANNOTATION_SETTINGS[k],
            )
        elif k == "category_templates":
            settings[k] = parse_json(row["value"], DEFAULT_ANNOTATION_SETTINGS[k])
        elif k == "jev_templates":
            jev_templates = parse_json(row["value"], DEFAULT_JEV_TEMPLATES)
            settings[k] = jev_templates if isinstance(jev_templates, list) else DEFAULT_JEV_TEMPLATES

    for k, v in settings.items():
        if k not in existing_keys:
            saved = json.dumps(v) if isinstance(v, list) else str(v)
            _upsert_setting(user_id, k, saved)

    return success(settings, "获取标注设置成功")


@router.post("/settings")
def save_annotation_settings(user: dict = Depends(authenticate_token), request: dict = None):
    logger.info(f"call api")
    if request is None:
        request = {}
    user_id = user["id"]

    system_prompts = request.get("system_prompts", DEFAULT_SYSTEM_PROMPTS)
    faqs = request.get("faqs", DEFAULT_FAQS)
    category_templates = request.get("category_templates", DEFAULT_CATEGORY_TEMPLATES)
    jev_templates = request.get("jev_templates", DEFAULT_JEV_TEMPLATES)
    video_step = request.get("video_step", DEFAULT_ANNOTATION_SETTINGS["video_step"])
    playback_speed = request.get("playback_speed", DEFAULT_ANNOTATION_SETTINGS["playback_speed"])
    video_fps = request.get("video_fps", DEFAULT_ANNOTATION_SETTINGS["video_fps"])
    sam_epsilon = request.get("sam_epsilon", DEFAULT_ANNOTATION_SETTINGS["sam_epsilon"])

    settings = [
        ("system_prompts",
         json.dumps(_normalize_string_array(system_prompts, DEFAULT_SYSTEM_PROMPTS), ensure_ascii=False)),
        ("faqs", json.dumps(_normalize_string_array(faqs, DEFAULT_FAQS), ensure_ascii=False)),
        ("category_templates",
         json.dumps(category_templates if isinstance(category_templates, list) else DEFAULT_CATEGORY_TEMPLATES,
                    ensure_ascii=False)),
        ("jev_templates",
         json.dumps(jev_templates if isinstance(jev_templates, list) else DEFAULT_JEV_TEMPLATES,
                    ensure_ascii=False)),
        ("video_step", str(max(1, int(video_step or DEFAULT_ANNOTATION_SETTINGS["video_step"])))),
        ("playback_speed", str(float(playback_speed or DEFAULT_ANNOTATION_SETTINGS["playback_speed"]))),
        ("video_fps", str(float(video_fps or DEFAULT_ANNOTATION_SETTINGS["video_fps"]))),
        ("sam_epsilon", str(float(sam_epsilon or DEFAULT_ANNOTATION_SETTINGS["sam_epsilon"]))),
    ]
    for k, v in settings:
        _upsert_setting(user_id, k, v)
    return success(None, "标注设置保存成功")


@router.get("/settings/defaults")
def get_annotation_settings_defaults():
    """返回所有默认配置常量，供前端恢复默认使用"""
    return success({
        "system_prompts": DEFAULT_SYSTEM_PROMPTS,
        "faqs": DEFAULT_FAQS,
        "category_templates": DEFAULT_CATEGORY_TEMPLATES,
        "jev_templates": DEFAULT_JEV_TEMPLATES,
        "video_step": DEFAULT_ANNOTATION_SETTINGS["video_step"],
        "playback_speed": DEFAULT_ANNOTATION_SETTINGS["playback_speed"],
        "video_fps": DEFAULT_ANNOTATION_SETTINGS["video_fps"],
        "sam_epsilon": DEFAULT_ANNOTATION_SETTINGS["sam_epsilon"],
        "vqa_preset_models": FALLBACK_VQA_PRESETS,
    }, "获取默认配置成功")


def map_annotation_row(row, item=None):
    if not row:
        return {
            "regions": [],
            "frames": [],
            "categories": [],
            "messages": [],
            "jev": None,
            "image_width": 0,
            "image_height": 0,
            "file_name": "",
            "status": "pending",
        }
    return {
        "id": row["id"],
        "item_id": row["item_id"],
        "file_name": item.get("file_name", "") if item else "",
        "tool_type": row.get("tool_type"),
        "regions": parse_json(row.get("regions"), []),
        "frames": _normalize_frames(parse_json(row.get("frames"), [])),
        "categories": parse_json(row.get("categories"), []),
        "messages": parse_json(row.get("messages"), []),
        "jev": parse_json(row.get("jev"), None),
        "image_width": int(row.get("image_width") or 0),
        "image_height": int(row.get("image_height") or 0),
        "status": row.get("status", "pending"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def _normalize_frames(frames):
    if not isinstance(frames, list):
        return []
    result = []
    seen = set()
    for f in frames:
        try:
            v = int(f)
        except (TypeError, ValueError):
            continue
        if v >= 0 and v not in seen:
            result.append(v)
            seen.add(v)
    result.sort()
    return result


def _normalize_status(status, regions, messages, jev=None):
    if status == "completed":
        return "completed"
    if status == "annotated":
        return "annotated"
    if (regions and len(regions)) or (messages and len(messages) > 1) or _has_jev_content(jev):
        return "annotated"
    return "pending"


def _has_jev_content(jev):
    if not isinstance(jev, (dict, list)):
        return False
    if isinstance(jev, list):
        return len(jev) > 0
    state = jev.get("state") if isinstance(jev.get("state"), dict) else {}
    has_state = any(str(value).strip() for value in state.values() if value is not None)
    questions = jev.get("question")
    return has_state or (isinstance(questions, list) and len(questions) > 0)


def _normalize_string_array(lst, fallback):
    if not isinstance(lst, list):
        lst = fallback
    result = []
    seen = set()
    for item in lst:
        s = str(item or "").strip()
        if s and s not in seen:
            result.append(s)
            seen.add(s)
    return result if result else fallback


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


def _upsert_setting(user_id, key, value):
    db_run(
        "INSERT INTO settings (user_id, key, value, created_at, updated_at) "
        "VALUES (?, ?, ?, datetime('now'), datetime('now')) "
        "ON CONFLICT(user_id, key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')",
        (user_id, key, value),
    )
