"""
课表数据模型、本地 JSON 持久化、作息时间表、课程冲突检测与 ICS 日历导出。
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).parent / "data"
SCHEDULE_FILE = DATA_DIR / "schedule.json"
SETTINGS_FILE = DATA_DIR / "settings.json"

WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

# 高校常用作息时间（1~12节）
PERIOD_TIMES: dict[int, tuple[str, str]] = {
    1: ("08:00", "08:45"),
    2: ("08:55", "09:40"),
    3: ("10:00", "10:45"),
    4: ("10:55", "11:40"),
    5: ("14:00", "14:45"),
    6: ("14:55", "15:40"),
    7: ("16:00", "16:45"),
    8: ("16:55", "17:40"),
    9: ("19:00", "19:45"),
    10: ("19:55", "20:40"),
    11: ("20:50", "21:35"),
    12: ("21:45", "22:30"),
}

# 莫兰迪 / 矿物纸感色板（低饱和高质感，适配暖白纸面）
COLOR_THEMES: dict[str, dict[str, str]] = {
    "indigo": {"bg": "#FBF0EB", "border": "#D97757", "text": "#7C3620", "name": "陶土暖橙"},
    "mint": {"bg": "#EDF5F0", "border": "#4F8267", "text": "#234734", "name": "鼠尾草绿"},
    "sky": {"bg": "#EEF3F8", "border": "#4B6E99", "text": "#233C5C", "name": "石板灰蓝"},
    "violet": {"bg": "#F4EFF6", "border": "#825B8C", "text": "#492D51", "name": "烟熏藕紫"},
    "peach": {"bg": "#FAF3E6", "border": "#C28533", "text": "#6E4814", "name": "暖麦赭黄"},
    "teal": {"bg": "#F1F4EA", "border": "#6C7D47", "text": "#3A4520", "name": "青苔橄榄"},
    "rose": {"bg": "#F9EFEF", "border": "#B85C65", "text": "#6B2A31", "name": "干枯玫瑰"},
    "amber": {"bg": "#F3F1EB", "border": "#7A756B", "text": "#38352F", "name": "暖石雅灰"},
}

DEFAULT_SETTINGS: dict[str, Any] = {
    "current_week": 10,
    "semester_start": "2026-09-07",  # 周一
    "remind_minutes": 15,
    "persona": "温柔学姐",
    "enable_sound": True,
    "enable_live_island": True,
    "show_weekend": False,
    "period_times": {str(k): [v[0], v[1]] for k, v in PERIOD_TIMES.items()},
    "api_provider": "本地智能引擎（免Key演示）",
    "api_base_url": "https://api.deepseek.com/v1",
    "api_model": "deepseek-chat",
    "api_key": "",
}

DEFAULT_COURSES: list[dict[str, Any]] = [
    {
        "id": "c-001",
        "name": "高等数学（上）",
        "teacher": "王明远",
        "location": "明德楼 A204",
        "weekday": 1,
        "start_period": 1,
        "end_period": 2,
        "start_week": 1,
        "end_week": 16,
        "week_type": "all",
        "color": "indigo",
        "remind": True,
        "notes": "带高数教材、习题册和草稿本，提前预习微分中值定理。",
    },
    {
        "id": "c-002",
        "name": "Python 程序设计",
        "teacher": "李思琪",
        "location": "信息楼 机房402",
        "weekday": 1,
        "start_period": 3,
        "end_period": 4,
        "start_week": 1,
        "end_week": 16,
        "week_type": "all",
        "color": "mint",
        "remind": True,
        "notes": "带笔记本电脑和充电器，课堂提交实验四代码。",
    },
    {
        "id": "c-003",
        "name": "人工智能导论",
        "teacher": "陈志强",
        "location": "博学楼 B301",
        "weekday": 1,
        "start_period": 5,
        "end_period": 6,
        "start_week": 1,
        "end_week": 16,
        "week_type": "all",
        "color": "violet",
        "remind": True,
        "notes": "小组展示 AI 校园应用原型，准备 3 分钟演讲提纲。",
    },
    {
        "id": "c-004",
        "name": "大学英语（三）",
        "teacher": "周晓彤",
        "location": "外语楼 208",
        "weekday": 2,
        "start_period": 1,
        "end_period": 2,
        "start_week": 1,
        "end_week": 16,
        "week_type": "all",
        "color": "sky",
        "remind": True,
        "notes": "带听力耳机，课前抽查 Unit 5 核心词汇。",
    },
    {
        "id": "c-005",
        "name": "数据结构与算法",
        "teacher": "张伟",
        "location": "信息楼 305",
        "weekday": 2,
        "start_period": 5,
        "end_period": 6,
        "start_week": 1,
        "end_week": 16,
        "week_type": "all",
        "color": "peach",
        "remind": True,
        "notes": "二叉树遍历章节，带好平板记笔记。",
    },
    {
        "id": "c-006",
        "name": "大学体育（羽毛球）",
        "teacher": "刘刚",
        "location": "综合体育馆 二楼",
        "weekday": 3,
        "start_period": 3,
        "end_period": 4,
        "start_week": 1,
        "end_week": 16,
        "week_type": "all",
        "color": "teal",
        "remind": True,
        "notes": "穿运动鞋和宽松运动服，带羽毛球拍与水杯。",
    },
    {
        "id": "c-007",
        "name": "高等数学（上）",
        "teacher": "王明远",
        "location": "明德楼 A204",
        "weekday": 3,
        "start_period": 5,
        "end_period": 6,
        "start_week": 1,
        "end_week": 16,
        "week_type": "all",
        "color": "indigo",
        "remind": True,
        "notes": "随堂小测，复习不定积分常用公式。",
    },
    {
        "id": "c-008",
        "name": "数字媒体与交互设计",
        "teacher": "林悦",
        "location": "艺术楼 105",
        "weekday": 3,
        "start_period": 9,
        "end_period": 10,
        "start_week": 1,
        "end_week": 14,
        "week_type": "all",
        "color": "rose",
        "remind": True,
        "notes": "晚间选修课，记得带校园卡刷门禁。",
    },
    {
        "id": "c-009",
        "name": "马克思主义基本原理",
        "teacher": "赵建国",
        "location": "明德楼 C102",
        "weekday": 4,
        "start_period": 1,
        "end_period": 2,
        "start_week": 1,
        "end_week": 16,
        "week_type": "all",
        "color": "amber",
        "remind": True,
        "notes": "早八大课，提前 10 分钟占位，雨课堂签到。",
    },
    {
        "id": "c-010",
        "name": "Python 程序设计（上机）",
        "teacher": "李思琪",
        "location": "信息楼 机房402",
        "weekday": 4,
        "start_period": 7,
        "end_period": 8,
        "start_week": 2,
        "end_week": 16,
        "week_type": "even",
        "color": "mint",
        "remind": True,
        "notes": "双周上机实验，提前把作业上传到 Git 仓库。",
    },
    {
        "id": "c-011",
        "name": "线性代数",
        "teacher": "孙丽",
        "location": "博学楼 A108",
        "weekday": 5,
        "start_period": 3,
        "end_period": 4,
        "start_week": 1,
        "end_week": 16,
        "week_type": "all",
        "color": "sky",
        "remind": True,
        "notes": "矩阵特征值与特征向量，带计算器。",
    },
    {
        "id": "c-012",
        "name": "创新创业实践",
        "teacher": "吴浩",
        "location": "创客空间 201",
        "weekday": 5,
        "start_period": 5,
        "end_period": 6,
        "start_week": 1,
        "end_week": 12,
        "week_type": "all",
        "color": "violet",
        "remind": True,
        "notes": "团队路演打磨，带上 PPT U盘备份。",
    },
]


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_courses() -> list[dict[str, Any]]:
    ensure_data_dir()
    if not SCHEDULE_FILE.exists():
        save_courses(DEFAULT_COURSES)
        return [dict(c) for c in DEFAULT_COURSES]
    try:
        data = json.loads(SCHEDULE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
    except Exception:
        pass
    return [dict(c) for c in DEFAULT_COURSES]


def save_courses(courses: list[dict[str, Any]]) -> None:
    ensure_data_dir()
    SCHEDULE_FILE.write_text(
        json.dumps(courses, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_settings() -> dict[str, Any]:
    ensure_data_dir()
    if not SETTINGS_FILE.exists():
        save_settings(DEFAULT_SETTINGS)
        return dict(DEFAULT_SETTINGS)
    try:
        saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        merged = dict(DEFAULT_SETTINGS)
        if isinstance(saved, dict):
            merged.update(saved)
        return merged
    except Exception:
        return dict(DEFAULT_SETTINGS)


def save_settings(settings: dict[str, Any]) -> None:
    ensure_data_dir()
    SETTINGS_FILE.write_text(
        json.dumps(settings, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def reset_demo_courses() -> list[dict[str, Any]]:
    courses = [dict(c) for c in DEFAULT_COURSES]
    save_courses(courses)
    return courses


def course_active_in_week(course: dict[str, Any], week: int) -> bool:
    if week < int(course.get("start_week", 1)) or week > int(course.get("end_week", 20)):
        return False
    wtype = course.get("week_type", "all")
    if wtype == "odd" and week % 2 == 0:
        return False
    if wtype == "even" and week % 2 != 0:
        return False
    return True


def get_course_time_range(
    course: dict[str, Any], period_times: dict[str, Any] | None = None
) -> tuple[str, str]:
    pt = period_times or {str(k): list(v) for k, v in PERIOD_TIMES.items()}
    sp = str(int(course.get("start_period", 1)))
    ep = str(int(course.get("end_period", int(sp))))
    s_pair = pt.get(sp) or list(PERIOD_TIMES.get(int(sp), ("08:00", "08:45")))
    e_pair = pt.get(ep) or list(PERIOD_TIMES.get(int(ep), ("08:00", "08:45")))
    return str(s_pair[0]), str(e_pair[1])


def parse_clock(clock_str: str) -> time:
    h, m = clock_str.split(":")
    return time(int(h), int(m))


def clock_to_minutes(clock_str: str) -> int:
    t = parse_clock(clock_str)
    return t.hour * 60 + t.minute


def get_effective_now(settings: dict[str, Any]) -> tuple[int, str, int, bool]:
    """始终返回真实系统时间：(weekday 1..7, HH:MM, minutes_of_day, is_simulated=False)"""
    now = datetime.now()
    wd = now.isoweekday()
    clk = now.strftime("%H:%M")
    return wd, clk, now.hour * 60 + now.minute, False


def get_day_courses(
    courses: list[dict[str, Any]], weekday: int, week: int
) -> list[dict[str, Any]]:
    result = [
        c
        for c in courses
        if int(c.get("weekday", 1)) == weekday and course_active_in_week(c, week)
    ]
    result.sort(key=lambda x: (int(x.get("start_period", 1)), int(x.get("end_period", 1))))
    return result


def get_course_status(
    course: dict[str, Any],
    now_minutes: int,
    remind_minutes: int,
    period_times: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """计算课程相对当前分钟的状态：ongoing / soon / upcoming / finished"""
    start_str, end_str = get_course_time_range(course, period_times)
    s_min = clock_to_minutes(start_str)
    e_min = clock_to_minutes(end_str)

    if now_minutes >= e_min:
        return {
            "state": "finished",
            "label": "已下课",
            "diff": now_minutes - e_min,
            "start_str": start_str,
            "end_str": end_str,
        }
    if s_min <= now_minutes < e_min:
        return {
            "state": "ongoing",
            "label": f"上课中 · 剩余 {e_min - now_minutes} 分钟",
            "diff": e_min - now_minutes,
            "start_str": start_str,
            "end_str": end_str,
        }
    diff = s_min - now_minutes
    if diff <= remind_minutes:
        return {
            "state": "soon",
            "label": f"即将上课 · 还有 {diff} 分钟",
            "diff": diff,
            "start_str": start_str,
            "end_str": end_str,
        }
    hours, mins = divmod(diff, 60)
    desc = f"{hours}小时{mins}分后" if hours else f"{mins}分钟后"
    return {
        "state": "upcoming",
        "label": f"待上课 · {desc}",
        "diff": diff,
        "start_str": start_str,
        "end_str": end_str,
    }


def detect_conflicts(
    courses: list[dict[str, Any]], candidate: dict[str, Any], exclude_id: str | None = None
) -> list[dict[str, Any]]:
    conflicts = []
    c_wd = int(candidate["weekday"])
    c_sp, c_ep = int(candidate["start_period"]), int(candidate["end_period"])
    c_sw, c_ew = int(candidate["start_week"]), int(candidate["end_week"])
    c_wt = candidate.get("week_type", "all")

    for existing in courses:
        if exclude_id and existing.get("id") == exclude_id:
            continue
        if int(existing["weekday"]) != c_wd:
            continue
        # 节次重叠
        if c_ep < int(existing["start_period"]) or c_sp > int(existing["end_period"]):
            continue
        # 周次重叠
        if c_ew < int(existing["start_week"]) or c_sw > int(existing["end_week"]):
            continue
        e_wt = existing.get("week_type", "all")
        if c_wt != "all" and e_wt != "all" and c_wt != e_wt:
            continue
        conflicts.append(existing)
    return conflicts


def new_course_id() -> str:
    return f"c-{uuid.uuid4().hex[:6]}"


def export_courses_to_ics(
    courses: list[dict[str, Any]],
    semester_start_str: str = "2026-09-07",
    remind_minutes: int = 15,
) -> str:
    """导出标准 iCalendar (.ics)，可直接导入 iOS / Android / 鸿蒙系统日历实现原生闹钟提醒。"""
    try:
        base_monday = datetime.strptime(semester_start_str, "%Y-%m-%d").date()
    except ValueError:
        base_monday = date(2026, 9, 7)

    # 对齐到该周周一
    base_monday = base_monday - timedelta(days=base_monday.weekday())

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ClassMate AI//Smart Campus Timetable//CN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:课小助 AI 课程表",
        "X-WR-TIMEZONE:Asia/Shanghai",
    ]

    now_stamp = datetime.now().strftime("%Y%m%dT%H%M%S")

    for c in courses:
        sw = int(c.get("start_week", 1))
        ew = int(c.get("end_week", 16))
        wd = int(c.get("weekday", 1))
        wt = c.get("week_type", "all")
        start_str, end_str = get_course_time_range(c)
        sh, sm = map(int, start_str.split(":"))
        eh, em = map(int, end_str.split(":"))

        for wk in range(sw, ew + 1):
            if wt == "odd" and wk % 2 == 0:
                continue
            if wt == "even" and wk % 2 != 0:
                continue
            class_date = base_monday + timedelta(days=(wk - 1) * 7 + (wd - 1))
            dt_start = datetime(class_date.year, class_date.month, class_date.day, sh, sm)
            dt_end = datetime(class_date.year, class_date.month, class_date.day, eh, em)

            summary = c.get("name", "未命名课程")
            location = c.get("location", "")
            teacher = c.get("teacher", "")
            notes = c.get("notes", "")
            desc = f"教师：{teacher}\\n节次：第{c['start_period']}-{c['end_period']}节\\n备注：{notes}"

            lines.extend(
                [
                    "BEGIN:VEVENT",
                    f"UID:{c.get('id', 'course')}-w{wk}@classmate-ai",
                    f"DTSTAMP:{now_stamp}",
                    f"DTSTART;TZID=Asia/Shanghai:{dt_start.strftime('%Y%m%dT%H%M%S')}",
                    f"DTEND;TZID=Asia/Shanghai:{dt_end.strftime('%Y%m%dT%H%M%S')}",
                    f"SUMMARY:{summary}",
                    f"LOCATION:{location}",
                    f"DESCRIPTION:{desc}",
                ]
            )
            if c.get("remind", True):
                lines.extend(
                    [
                        "BEGIN:VALARM",
                        "ACTION:DISPLAY",
                        f"DESCRIPTION:还有{remind_minutes}分钟上课：{summary}（{location}）",
                        f"TRIGGER:-PT{remind_minutes}M",
                        "END:VALARM",
                    ]
                )
            lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)
