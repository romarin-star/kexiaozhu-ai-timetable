"""
课小助 · Claude 极简美学手机端 AI 智能课表提醒（FastAPI 后端 + 静态移动端 SPA）
启动方式：python server.py
"""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ai_service import (
    API_PRESETS,
    PERSONA_PROMPTS,
    ask_schedule_assistant,
    generate_daily_briefing,
    generate_smart_reminder,
    is_api_ready,
    parse_schedule_from_image,
    parse_schedule_from_text,
)
from storage import (
    COLOR_THEMES,
    PERIOD_TIMES,
    WEEKDAYS,
    course_active_in_week,
    detect_conflicts,
    export_courses_to_ics,
    get_course_status,
    get_day_courses,
    get_effective_now,
    load_courses,
    load_settings,
    new_course_id,
    reset_demo_courses,
    save_courses,
    save_settings,
)

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="课小助 · AI 智能课表提醒")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class CoursePayload(BaseModel):
    name: str
    teacher: str = "待补充"
    location: str = "待定教室"
    weekday: int = 1
    start_period: int = 1
    end_period: int = 2
    start_week: int = 1
    end_week: int = 16
    week_type: str = "all"
    color: str = "indigo"
    remind: bool = True
    notes: str = ""


class BatchImportPayload(BaseModel):
    courses: list[dict[str, Any]]


class SettingsPayload(BaseModel):
    updates: dict[str, Any]


class ChatPayload(BaseModel):
    question: str


class ParseTextPayload(BaseModel):
    text: str


class ParseImagePayload(BaseModel):
    data_url: str


def _get_greeting(clock_str: str) -> str:
    hour = int(clock_str.split(":")[0])
    if hour < 6:
        return "夜深了"
    if hour < 11:
        return "早上好"
    if hour < 14:
        return "中午好"
    if hour < 18:
        return "下午好"
    return "晚上好"


def _build_state_payload() -> dict[str, Any]:
    courses = load_courses()
    settings = load_settings()
    period_times = settings.get("period_times") or {str(k): list(v) for k, v in PERIOD_TIMES.items()}
    weekday, clock_str, now_minutes, is_simulated = get_effective_now(settings)
    week = int(settings.get("current_week", 10))
    remind_minutes = int(settings.get("remind_minutes", 15))

    day_courses = get_day_courses(courses, weekday, week)
    week_courses = [c for c in courses if course_active_in_week(c, week)]

    today_items = []
    focus_idx: int | None = None
    for idx, c in enumerate(day_courses):
        st_info = get_course_status(c, now_minutes, remind_minutes, period_times)
        today_items.append({"course": c, "status": st_info})
        if focus_idx is None and st_info["state"] in ("ongoing", "soon", "upcoming"):
            focus_idx = idx

    focus_item = today_items[focus_idx] if focus_idx is not None else None
    prev_course = (
        today_items[focus_idx - 1]["course"]
        if (focus_idx is not None and focus_idx > 0)
        else None
    )

    ai_reminder = None
    if focus_item:
        ai_reminder = generate_smart_reminder(
            focus_item["course"],
            focus_item["status"],
            settings,
            prev_course=prev_course,
        )

    safe_settings = dict(settings)
    safe_settings["period_times"] = period_times
    safe_settings["has_api_key"] = bool(str(settings.get("api_key", "")).strip())

    return {
        "courses": courses,
        "week_courses": week_courses,
        "settings": safe_settings,
        "meta": {
            "week": week,
            "weekday": weekday,
            "weekday_name": WEEKDAYS[weekday - 1],
            "clock_str": clock_str,
            "now_minutes": now_minutes,
            "is_simulated": False,
            "api_ready": is_api_ready(settings),
            "greeting": _get_greeting(clock_str),
            "total_today": len(today_items),
            "remaining_today": sum(
                1 for it in today_items if it["status"]["state"] != "finished"
            ),
            "total_week": len(week_courses),
        },
        "today_items": today_items,
        "focus": focus_item,
        "ai_reminder": ai_reminder,
        "color_themes": COLOR_THEMES,
        "period_times": period_times,
        "weekdays": WEEKDAYS,
        "api_presets": API_PRESETS,
        "personas": list(PERSONA_PROMPTS.keys()),
    }


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/download/apk")
def download_apk() -> FileResponse:
    apk_path = BASE_DIR / "课小助.apk"
    if not apk_path.exists():
        raise HTTPException(status_code=404, detail="APK 尚未构建")
    return FileResponse(
        apk_path,
        media_type="application/vnd.android.package-archive",
        filename="课小助.apk",
    )


@app.get("/api/state")
def get_state() -> dict[str, Any]:
    return _build_state_payload()


@app.post("/api/courses")
def create_course(payload: CoursePayload) -> dict[str, Any]:
    if not payload.name.strip():
        raise HTTPException(status_code=400, detail="请填写课程名称")
    if payload.end_period < payload.start_period:
        raise HTTPException(status_code=400, detail="结束节次不能小于开始节次")
    if payload.end_week < payload.start_week:
        raise HTTPException(status_code=400, detail="结束周不能小于起始周")

    courses = load_courses()
    item = payload.model_dump()
    item["id"] = new_course_id()
    item["name"] = item["name"].strip()
    item["teacher"] = item["teacher"].strip() or "待补充"
    item["location"] = item["location"].strip() or "待定教室"
    item["notes"] = item["notes"].strip()

    conflicts = detect_conflicts(courses, item)
    if conflicts:
        names = "、".join(c["name"] for c in conflicts)
        raise HTTPException(status_code=409, detail=f"与《{names}》时间冲突")

    courses.append(item)
    save_courses(courses)
    return {"ok": True, "course": item, "state": _build_state_payload()}


@app.put("/api/courses/{course_id}")
def update_course(course_id: str, payload: CoursePayload) -> dict[str, Any]:
    courses = load_courses()
    idx = next((i for i, c in enumerate(courses) if c.get("id") == course_id), None)
    if idx is None:
        raise HTTPException(status_code=404, detail="课程不存在")
    if payload.end_period < payload.start_period:
        raise HTTPException(status_code=400, detail="结束节次不能小于开始节次")
    if payload.end_week < payload.start_week:
        raise HTTPException(status_code=400, detail="结束周不能小于起始周")

    updated = payload.model_dump()
    updated["id"] = course_id
    updated["name"] = updated["name"].strip() or courses[idx]["name"]
    updated["teacher"] = updated["teacher"].strip() or "待补充"
    updated["location"] = updated["location"].strip() or "待定教室"
    updated["notes"] = updated["notes"].strip()

    conflicts = detect_conflicts(courses, updated, exclude_id=course_id)
    if conflicts:
        names = "、".join(c["name"] for c in conflicts)
        raise HTTPException(status_code=409, detail=f"与《{names}》时间冲突")

    courses[idx] = updated
    save_courses(courses)
    return {"ok": True, "course": updated, "state": _build_state_payload()}


@app.delete("/api/courses/{course_id}")
def delete_course(course_id: str) -> dict[str, Any]:
    courses = load_courses()
    new_list = [c for c in courses if c.get("id") != course_id]
    save_courses(new_list)
    return {"ok": True, "state": _build_state_payload()}


@app.post("/api/courses/batch")
def batch_import(payload: BatchImportPayload) -> dict[str, Any]:
    courses = load_courses()
    added = 0
    skipped = 0
    for item in payload.courses:
        item = dict(item)
        item["id"] = new_course_id()
        if detect_conflicts(courses, item):
            skipped += 1
        else:
            courses.append(item)
            added += 1
    save_courses(courses)
    return {"ok": True, "added": added, "skipped": skipped, "state": _build_state_payload()}


@app.post("/api/courses/reset")
def reset_courses() -> dict[str, Any]:
    reset_demo_courses()
    return {"ok": True, "state": _build_state_payload()}


@app.post("/api/courses/clear")
def clear_courses() -> dict[str, Any]:
    save_courses([])
    return {"ok": True, "state": _build_state_payload()}


@app.put("/api/settings")
def update_settings(payload: SettingsPayload) -> dict[str, Any]:
    settings = load_settings()
    for k, v in payload.updates.items():
        if k == "has_api_key":
            continue
        settings[k] = v
    save_settings(settings)
    return {"ok": True, "state": _build_state_payload()}


@app.post("/api/ai/chat")
def ai_chat(payload: ChatPayload) -> dict[str, Any]:
    q = payload.question.strip()
    if not q:
        raise HTTPException(status_code=400, detail="请输入问题")
    courses = load_courses()
    settings = load_settings()
    weekday, _, _, _ = get_effective_now(settings)
    week = int(settings.get("current_week", 10))

    if any(k in q for k in ["简报", "日程诊断", "今日规划"]):
        day_courses = get_day_courses(courses, weekday, week)
        ans, src = generate_daily_briefing(day_courses, weekday, week, settings)
    else:
        ans, src = ask_schedule_assistant(q, courses, week, weekday, settings)
    return {"answer": ans, "source": src}


@app.post("/api/ai/briefing")
def ai_briefing() -> dict[str, Any]:
    courses = load_courses()
    settings = load_settings()
    weekday, _, _, _ = get_effective_now(settings)
    week = int(settings.get("current_week", 10))
    day_courses = get_day_courses(courses, weekday, week)
    ans, src = generate_daily_briefing(day_courses, weekday, week, settings)
    return {"answer": ans, "source": src}


@app.post("/api/ai/parse-text")
def ai_parse_text(payload: ParseTextPayload) -> dict[str, Any]:
    courses = load_courses()
    settings = load_settings()
    parsed, src = parse_schedule_from_text(payload.text, settings)
    for item in parsed:
        conflicts = detect_conflicts(courses, item)
        item["conflict_with"] = conflicts[0]["name"] if conflicts else ""
    return {"courses": parsed, "source": src}


@app.post("/api/ai/parse-image")
def ai_parse_image(payload: ParseImagePayload) -> dict[str, Any]:
    data_url = payload.data_url.strip()
    if "," not in data_url:
        raise HTTPException(status_code=400, detail="无效的图片数据")
    header, b64_part = data_url.split(",", 1)
    mime = "image/png"
    if "image/jpeg" in header or "image/jpg" in header:
        mime = "image/jpeg"
    elif "image/webp" in header:
        mime = "image/webp"
    try:
        image_bytes = base64.b64decode(b64_part)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"图片解码失败：{exc}")

    courses = load_courses()
    settings = load_settings()
    parsed, src = parse_schedule_from_image(image_bytes, mime, settings)
    for item in parsed:
        conflicts = detect_conflicts(courses, item)
        item["conflict_with"] = conflicts[0]["name"] if conflicts else ""
    return {"courses": parsed, "source": src}


@app.get("/api/export.ics")
def export_ics() -> PlainTextResponse:
    courses = load_courses()
    settings = load_settings()
    ics = export_courses_to_ics(
        courses,
        semester_start_str=str(settings.get("semester_start", "2026-09-07")),
        remind_minutes=int(settings.get("remind_minutes", 15)),
    )
    return PlainTextResponse(
        content=ics,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="classnote_schedule.ics"'},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8501)
