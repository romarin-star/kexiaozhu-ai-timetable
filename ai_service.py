"""
AI 智能服务层：
- 支持 OpenAI 兼容接口（DeepSeek / 通义千问 / 智谱 GLM / Kimi / OpenAI）
- 支持多模态识图导课（Vision API）与自然语言解析导课
- 内置离线智能推理与中文 NLP 解析引擎，无 API Key 时也能流畅演示全部功能
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any

from storage import (
    COLOR_THEMES,
    WEEKDAYS,
    clock_to_minutes,
    course_active_in_week,
    get_course_time_range,
    get_day_courses,
    new_course_id,
)

API_PRESETS: dict[str, dict[str, str]] = {
    "本地智能引擎（免Key演示）": {
        "base_url": "",
        "model": "local-rule-engine",
        "vision_model": "local-demo",
    },
    "DeepSeek（深度求索）": {
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "vision_model": "deepseek-chat",
    },
    "通义千问（阿里云百炼）": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
        "vision_model": "qwen-vl-plus",
    },
    "智谱 GLM": {
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",
        "vision_model": "glm-4v-flash",
    },
    "Kimi（月之暗面）": {
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-8k",
        "vision_model": "moonshot-v1-8k-vision-preview",
    },
    "自定义 OpenAI 兼容 API": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "vision_model": "gpt-4o-mini",
    },
}

PERSONA_PROMPTS: dict[str, str] = {
    "温柔学姐": "温柔体贴、像大学直系学姐一样关心作息与饮食，语气自然温暖，适当用简短表情。",
    "严厉督学": "像严格负责的班主任/学霸督导，干脆利落、强调绝不迟到与课堂效率，自带紧迫感。",
    "幽默搭子": "像关系超好的大学室友，轻松幽默带一点校园梗（如早八续命、抢后排），让人会心一笑。",
    "极简效率": "极致精炼、条目化、零废话，直接给出时间、地点、物品和行动建议。",
}

COLOR_KEYS = list(COLOR_THEMES.keys())


def is_api_ready(settings: dict[str, Any]) -> bool:
    provider = settings.get("api_provider", "")
    api_key = str(settings.get("api_key", "")).strip()
    base_url = str(settings.get("api_base_url", "")).strip()
    return provider != "本地智能引擎（免Key演示）" and bool(api_key) and bool(base_url)


def _call_chat_api(
    settings: dict[str, Any],
    messages: list[dict[str, Any]],
    model_override: str | None = None,
    temperature: float = 0.7,
) -> tuple[str | None, str | None]:
    """调用 OpenAI 兼容接口，返回 (content, error_message)"""
    if not is_api_ready(settings):
        return None, None
    try:
        from openai import OpenAI

        client = OpenAI(
            api_key=str(settings.get("api_key", "")).strip(),
            base_url=str(settings.get("api_base_url", "")).strip(),
            timeout=25.0,
        )
        model = model_override or str(settings.get("api_model", "deepseek-chat")).strip()
        resp = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
        )
        content = resp.choices[0].message.content or ""
        return content.strip(), None
    except Exception as exc:
        return None, f"API 调用失败（已自动回退本地智能引擎）：{exc}"


def _infer_items_for_course(course: dict[str, Any]) -> list[str]:
    name = str(course.get("name", ""))
    loc = str(course.get("location", ""))
    notes = str(course.get("notes", ""))
    text = f"{name} {loc} {notes}"

    items = ["校园卡 / 手机（扫码签到）"]
    if any(k in text for k in ["Python", "编程", "机房", "上机", "算法", "数据", "人工智能", "实验", "设计"]):
        items.append("笔记本电脑 + 充电器")
    if any(k in text for k in ["高数", "数学", "线代", "代数", "物理", "概率"]):
        items.append("教材、草稿本与计算器")
    if any(k in text for k in ["英语", "外语", "听力"]):
        items.append("英语教材与听力耳机")
    if any(k in text for k in ["体育", "羽毛球", "篮球", "足球", "网球", "操场", "体育馆"]):
        items.append("运动鞋、运动服、水杯与器材")
    if any(k in text for k in ["政治", "马克思", "思政", "毛概", "近代史"]):
        items.append("思政教材与水笔")
    if len(items) == 1:
        items.append("课本、笔记本与水杯")
    return items[:4]


def generate_smart_reminder(
    course: dict[str, Any],
    status: dict[str, Any],
    settings: dict[str, Any],
    prev_course: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """生成针对下一节/当前课程的个性化 AI 提醒语和携带清单"""
    persona = settings.get("persona", "温柔学姐")
    items = _infer_items_for_course(course)
    start_str, end_str = get_course_time_range(course)

    # 检测跨楼赶课与早八
    cross_building = False
    if prev_course:
        b1 = str(prev_course.get("location", "")).split(" ")[0]
        b2 = str(course.get("location", "")).split(" ")[0]
        if b1 and b2 and b1 != b2:
            cross_building = True

    is_early_8 = int(course.get("start_period", 1)) == 1

    if is_api_ready(settings):
        prompt = (
            f"请扮演【{persona}】风格（{PERSONA_PROMPTS.get(persona, '')}），"
            f"为大学生写一条 55 字以内的课前智能提醒。\n"
            f"课程：{course['name']}，时间：{start_str}-{end_str}，地点：{course['location']}，"
            f"教师：{course.get('teacher', '任课教师')}，状态：{status['label']}，"
            f"备注：{course.get('notes', '无')}，是否早八：{'是' if is_early_8 else '否'}，"
            f"是否跨教学楼：{'是' if cross_building else '否'}。\n"
            f"直接输出提醒正文，不要加标题或引号。"
        )
        content, err = _call_chat_api(
            settings,
            [
                {"role": "system", "content": "你是校园智能课表提醒助手“课小助”。"},
                {"role": "user", "content": prompt},
            ],
        )
        if content:
            return {
                "message": content,
                "items": items,
                "cross_building": cross_building,
                "is_early_8": is_early_8,
                "source": f"AI API ({settings.get('api_model', '')})",
                "warning": err,
            }

    # 本地智能推理模板（结合真实课程与状态动态生成）
    diff = status.get("diff", 15)
    state = status.get("state", "upcoming")
    name = course["name"]
    loc = course["location"]
    notes = course.get("notes", "")

    extra_tip = ""
    if cross_building:
        extra_tip = f"需要换教学楼去{loc}，建议提前 10 分钟出发。"
    elif is_early_8:
        extra_tip = "早八人别忘带份热早餐，出门前检查门禁卡！"
    elif notes:
        extra_tip = f"小贴士：{notes[:26]}{'…' if len(notes) > 26 else ''}"

    if state == "ongoing":
        templates = {
            "温柔学姐": f"正在上《{name}》啦，专注听讲的同时记得记下重点哦，离下课还有 {diff} 分钟～",
            "严厉督学": f"《{name}》进行中！收起手机专注课堂，还有 {diff} 分钟下课，坚持住！",
            "幽默搭子": f"《{name}》正在热映，还有 {diff} 分钟片尾曲响起，撑住别在教室打瞌睡哈哈！",
            "极简效率": f"进行中：{name}｜{loc}｜距下课 {diff} 分钟。",
        }
    elif state == "soon":
        templates = {
            "温柔学姐": f"还有 {diff} 分钟就要上《{name}》啦，快动身去 {loc} 吧～{extra_tip}",
            "严厉督学": f"紧急提醒！距《{name}》仅剩 {diff} 分钟，立刻前往 {loc}，严禁迟到！{extra_tip}",
            "幽默搭子": f"警报拉响！{diff} 分钟后《{name}》在 {loc} 开场，快飞奔占个黄金座位！{extra_tip}",
            "极简效率": f"即将开始（{diff}m）：{name} @ {loc}。{extra_tip}",
        }
    else:
        templates = {
            "温柔学姐": f"下一节是 {start_str} 的《{name}》（{loc}），现在还有充裕时间预习或歇口气哦～{extra_tip}",
            "严厉督学": f"下一节《{name}》将于 {start_str} 在 {loc} 开始，请提前做好课前预习准备。{extra_tip}",
            "幽默搭子": f"距离 {start_str} 的《{name}》还有一阵子，摸完这波鱼记得准时去 {loc} 集合！{extra_tip}",
            "极简效率": f"待上课 {start_str}：{name} @ {loc}。{extra_tip}",
        }

    return {
        "message": templates.get(persona, templates["温柔学姐"]),
        "items": items,
        "cross_building": cross_building,
        "is_early_8": is_early_8,
        "source": "本地智能引擎",
        "warning": None,
    }


def generate_daily_briefing(
    day_courses: list[dict[str, Any]],
    weekday: int,
    week: int,
    settings: dict[str, Any],
) -> tuple[str, str]:
    """生成今日课程总结、空闲时间与自习规划，返回 (markdown_text, source_label)"""
    wd_name = WEEKDAYS[weekday - 1]
    persona = settings.get("persona", "温柔学姐")

    if not day_courses:
        return (
            f"**第 {week} 周 · {wd_name} 无课日**\n\n"
            f"今天没有安排必修课程，你可以按节奏自由支配：\n"
            f"- **上午**：整理本周课堂笔记或攻克一项重点作业\n"
            f"- **下午**：前往图书馆专注学习 2 小时，或适度运动放松\n"
            f"- **晚间**：确认明日第一节课的时间与地点，早些休息",
            "本地智能引擎",
        )

    course_summary_lines = []
    for c in day_courses:
        s, e = get_course_time_range(c)
        course_summary_lines.append(
            f"- {s}-{e}（第{c['start_period']}-{c['end_period']}节）《{c['name']}》 @ {c['location']}（{c.get('teacher', '')}）备注：{c.get('notes', '')}"
        )

    if is_api_ready(settings):
        prompt = (
            f"你是校园效率助手“课小助”，风格：【{persona}】。\n"
            f"以下是学生第 {week} 周 {wd_name} 的全部课程：\n"
            + "\n".join(course_summary_lines)
            + "\n\n请用简洁美观的手机端 Markdown 输出今日简报（总字数 180 字内），包含：\n"
            "1. 今日课业强度一句话点评\n"
            "2. 关键提醒（早八/跨教学楼/晚课/必带物品）\n"
            "3. 课间或空闲时段高效自习建议"
        )
        content, err = _call_chat_api(
            settings,
            [
                {"role": "system", "content": "你擅长为大学生做精炼的移动端每日日程规划。"},
                {"role": "user", "content": prompt},
            ],
        )
        if content:
            return content, f"AI API ({settings.get('api_model', '')})"
        if err:
            # 回退本地并附带提示
            local_text = _build_local_daily_briefing(day_courses, wd_name, week)
            return f"> ⚠️ {err}\n\n{local_text}", "本地智能引擎（自动回退）"

    return _build_local_daily_briefing(day_courses, wd_name, week), "本地智能引擎"


def _build_local_daily_briefing(
    day_courses: list[dict[str, Any]], wd_name: str, week: int
) -> str:
    total_classes = len(day_courses)
    total_periods = sum(int(c["end_period"]) - int(c["start_period"]) + 1 for c in day_courses)
    has_early_8 = any(int(c["start_period"]) == 1 for c in day_courses)
    has_night = any(int(c["start_period"]) >= 9 for c in day_courses)

    # 检测跨楼
    moves = []
    for i in range(len(day_courses) - 1):
        c1, c2 = day_courses[i], day_courses[i + 1]
        b1 = str(c1.get("location", "")).split(" ")[0]
        b2 = str(c2.get("location", "")).split(" ")[0]
        gap = int(c2["start_period"]) - int(c1["end_period"])
        if b1 and b2 and b1 != b2 and gap <= 1:
            moves.append(f"第{c1['end_period']}节后从 **{b1}** 赶往 **{b2}**")

    # 寻找空闲窗口
    occupied = set()
    for c in day_courses:
        for p in range(int(c["start_period"]), int(c["end_period"]) + 1):
            occupied.add(p)
    free_slots = []
    if not ({1, 2} & occupied):
        free_slots.append("上午 08:00-09:40")
    if not ({3, 4} & occupied):
        free_slots.append("上午 10:00-11:40")
    if not ({5, 6} & occupied):
        free_slots.append("下午 14:00-15:40")
    if not ({7, 8} & occupied):
        free_slots.append("下午 16:00-17:40")
    if not ({9, 10} & occupied):
        free_slots.append("晚间 19:00-21:00")

    intensity = "轻松" if total_classes <= 2 else ("适中" if total_classes == 3 else "紧凑")
    lines = [
        f"**第 {week} 周 · {wd_name} 日程概览（{intensity}）**",
        f"今日共 **{total_classes} 门课**，合计 {total_periods} 小节。",
        "",
        "**关键提醒**",
    ]
    if has_early_8:
        lines.append("- **早八提醒**：第一节 08:00 开课，建议提前 25 分钟出门并备好早餐。")
    if moves:
        lines.append(f"- **跨楼衔接**：{'；'.join(moves)}，下课后建议直接前往。")
    if has_night:
        lines.append("- **晚间课程**：今晚有晚课，记得提前用餐并携带校园卡。")
    if not (has_early_8 or moves or has_night):
        lines.append("- 今日节奏较为从容，没有早八或紧凑跨楼安排。")

    if free_slots:
        lines.extend(
            [
                "",
                "**建议自习窗口**",
                f"- 可优先利用 **{' / '.join(free_slots[:2])}** 完成当日作业或提前预习。",
            ]
        )
    return "\n".join(lines)


def _extract_json_array(raw_text: str) -> list[dict[str, Any]]:
    """从大模型返回文本中健壮提取 JSON 数组"""
    text = raw_text.strip()
    match = re.search(r"\[[\s\S]*\]", text)
    if match:
        text = match.group(0)
    data = json.loads(text)
    if isinstance(data, dict) and "courses" in data:
        data = data["courses"]
    if not isinstance(data, list):
        return []
    return data


def _normalize_parsed_course(item: dict[str, Any], idx: int = 0) -> dict[str, Any]:
    wd = max(1, min(7, int(item.get("weekday", 1))))
    sp = max(1, min(12, int(item.get("start_period", 1))))
    ep = max(sp, min(12, int(item.get("end_period", min(sp + 1, 12)))))
    sw = max(1, min(20, int(item.get("start_week", 1))))
    ew = max(sw, min(20, int(item.get("end_week", 16))))
    wtype = item.get("week_type", "all")
    if wtype not in ("all", "odd", "even"):
        wtype = "all"
    color = item.get("color")
    if color not in COLOR_THEMES:
        color = COLOR_KEYS[idx % len(COLOR_KEYS)]
    return {
        "id": new_course_id(),
        "name": str(item.get("name", "未命名课程")).strip() or "未命名课程",
        "teacher": str(item.get("teacher", "待补充")).strip() or "待补充",
        "location": str(item.get("location", "待定教室")).strip() or "待定教室",
        "weekday": wd,
        "start_period": sp,
        "end_period": ep,
        "start_week": sw,
        "end_week": ew,
        "week_type": wtype,
        "color": color,
        "remind": True,
        "notes": str(item.get("notes", "由 AI 智能导课识别生成")).strip(),
    }


def _local_parse_text_courses(raw_text: str) -> list[dict[str, Any]]:
    """本地中文自然语言课表解析器（支持多行自然语言/教务文本）"""
    wd_map = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "日": 7, "天": 7}
    parsed: list[dict[str, Any]] = []
    lines = [ln.strip() for ln in re.split(r"[\n;；]+", raw_text) if ln.strip()]

    for idx, line in enumerate(lines):
        # 星期
        wd = 1
        m_wd = re.search(r"(?:周|星期)([一二三四五六日天1-7])", line)
        if m_wd:
            ch = m_wd.group(1)
            wd = int(ch) if ch.isdigit() else wd_map.get(ch, 1)

        # 节次
        sp, ep = 1, 2
        m_p = re.search(r"第?(\d{1,2})\s*[-~到至]\s*(\d{1,2})\s*节", line)
        if m_p:
            sp, ep = int(m_p.group(1)), int(m_p.group(2))
        elif "早八" in line or "上午1" in line:
            sp, ep = 1, 2
        elif "上午" in line:
            sp, ep = 3, 4
        elif "下午" in line:
            sp, ep = 5, 6
        elif "晚上" in line or "晚课" in line:
            sp, ep = 9, 10

        # 周次与单双周
        sw, ew = 1, 16
        m_w = re.search(r"(\d{1,2})\s*[-~到至]\s*(\d{1,2})\s*周", line)
        if m_w:
            sw, ew = int(m_w.group(1)), int(m_w.group(2))
        wtype = "odd" if "单周" in line else ("even" if "双周" in line else "all")

        # 教师
        teacher = "待补充"
        m_t = re.search(r"([\u4e00-\u9fa5]{1,3})(?:老师|教授|副教授|讲师)", line)
        if m_t:
            teacher = m_t.group(1) + "老师"

        # 地点（先去掉节次/周次/星期干扰，再精准提取建筑+教室号）
        loc_source = re.sub(r"(?:周|星期)[一二三四五六日天1-7]", " ", line)
        loc_source = re.sub(r"第?\d{1,2}\s*[-~到至]\s*\d{1,2}\s*节", " ", loc_source)
        loc_source = re.sub(r"\d{1,2}\s*[-~到至]\s*\d{1,2}\s*周", " ", loc_source)
        loc_source = re.sub(r"上午|下午|晚上|早八|单周|双周", " ", loc_source)
        location = "待定教室"
        m_loc = re.search(
            r"(?:在|地点[:：]?\s*|@)?([\u4e00-\u9fa5]{1,5}(?:教学楼|实验楼|综合楼|楼|馆|中心|空间|机房|实验室)\s*[A-Za-z]?\d{2,4}|教[A-Za-z]?\d{2,4}|[A-Za-z]\d{3})",
            loc_source,
        )
        if m_loc:
            location = m_loc.group(1).strip()

        # 课程名（去掉已识别字段后的剩余核心词，或引号/书名号中的名称）
        m_book = re.search(r"[《「\"]([^》」\"]+)[》」\"]", line)
        if m_book:
            name = m_book.group(1).strip()
        else:
            cleaned = loc_source
            if location != "待定教室":
                cleaned = cleaned.replace(location, " ")
            for pat in [
                r"[\u4e00-\u9fa5]{1,3}(?:老师|教授|副教授|讲师)",
                r"地点[:：]?|课前|在|上",
            ]:
                cleaned = re.sub(pat, " ", cleaned)
            tokens = [t.strip("，,。：:()（）@ ") for t in re.split(r"[\s，,、]+", cleaned)]
            tokens = [t for t in tokens if len(t) >= 2]
            name = tokens[0] if tokens else f"新课程 {idx + 1}"

        parsed.append(
            _normalize_parsed_course(
                {
                    "name": name,
                    "teacher": teacher,
                    "location": location,
                    "weekday": wd,
                    "start_period": sp,
                    "end_period": ep,
                    "start_week": sw,
                    "end_week": ew,
                    "week_type": wtype,
                    "notes": f"原句解析：{line[:40]}",
                },
                idx=idx,
            )
        )
    return parsed


def parse_schedule_from_text(
    raw_text: str, settings: dict[str, Any]
) -> tuple[list[dict[str, Any]], str]:
    """解析自然语言或教务粘贴文本为课程列表，返回 (courses, source_label)"""
    if not raw_text.strip():
        return [], "无输入内容"

    if is_api_ready(settings):
        prompt = (
            "请从下面的课程描述中提取全部课程信息，严格返回一个 JSON 数组，不要输出任何额外解释。\n"
            "每个对象包含字段：name(字符串), teacher(字符串), location(字符串), weekday(1-7整数), "
            "start_period(1-12整数), end_period(1-12整数), start_week(1-20整数), end_week(1-20整数), "
            "week_type('all'|'odd'|'even'), notes(简短备注)。\n\n"
            f"用户输入：\n{raw_text}"
        )
        content, err = _call_chat_api(
            settings,
            [
                {"role": "system", "content": "你是精准的教务课表结构化解析引擎，只输出合法 JSON 数组。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )
        if content:
            try:
                raw_list = _extract_json_array(content)
                normalized = [_normalize_parsed_course(it, i) for i, it in enumerate(raw_list)]
                if normalized:
                    return normalized, f"AI API ({settings.get('api_model', '')})"
            except Exception:
                pass

    return _local_parse_text_courses(raw_text), "本地 NLP 解析引擎"


def parse_schedule_from_image(
    image_bytes: bytes, mime_type: str, settings: dict[str, Any]
) -> tuple[list[dict[str, Any]], str]:
    """多模态 Vision API 识别课表截图；无 API Key 时返回演示识别结果并明确标注"""
    if is_api_ready(settings):
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        provider = settings.get("api_provider", "")
        vision_model = API_PRESETS.get(provider, {}).get("vision_model") or settings.get("api_model")
        prompt = (
            "这是一张大学教务系统课程表截图。请识别其中所有课程，严格输出 JSON 数组，不要附加说明。\n"
            "字段：name, teacher, location, weekday(1-7), start_period(1-12), end_period(1-12), "
            "start_week(1-20), end_week(1-20), week_type('all'|'odd'|'even'), notes。"
        )
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                ],
            }
        ]
        content, err = _call_chat_api(
            settings, messages=messages, model_override=vision_model, temperature=0.1
        )
        if content:
            try:
                raw_list = _extract_json_array(content)
                normalized = [_normalize_parsed_course(it, i) for i, it in enumerate(raw_list)]
                if normalized:
                    return normalized, f"AI Vision API ({vision_model})"
            except Exception:
                pass
        if err:
            return _demo_ocr_courses(), f"演示识别结果（{err}）"

    return (
        _demo_ocr_courses(),
        "本地演练模式（填写通义千问 Qwen-VL / GPT-4o / GLM-4V API Key 后可识别真实截图）",
    )


def _demo_ocr_courses() -> list[dict[str, Any]]:
    return [
        _normalize_parsed_course(
            {
                "name": "大学物理（下）",
                "teacher": "郑明",
                "location": "理学楼 B202",
                "weekday": 2,
                "start_period": 3,
                "end_period": 4,
                "start_week": 1,
                "end_week": 16,
                "week_type": "all",
                "color": "sky",
                "notes": "识图导课示例：带实验报告本",
            },
            0,
        ),
        _normalize_parsed_course(
            {
                "name": "概率论与数理统计",
                "teacher": "林芳",
                "location": "明德楼 A305",
                "weekday": 4,
                "start_period": 3,
                "end_period": 4,
                "start_week": 1,
                "end_week": 16,
                "week_type": "all",
                "color": "peach",
                "notes": "识图导课示例：课后习题第 3 章",
            },
            1,
        ),
    ]


def ask_schedule_assistant(
    question: str,
    courses: list[dict[str, Any]],
    current_week: int,
    current_weekday: int,
    settings: dict[str, Any],
) -> tuple[str, str]:
    """课表自然语言问答"""
    active_courses = [c for c in courses if course_active_in_week(c, current_week)]
    persona = settings.get("persona", "温柔学姐")

    if is_api_ready(settings):
        schedule_json = json.dumps(
            [
                {
                    "name": c["name"],
                    "weekday": WEEKDAYS[int(c["weekday"]) - 1],
                    "periods": f"{c['start_period']}-{c['end_period']}节",
                    "time": "-".join(get_course_time_range(c)),
                    "location": c["location"],
                    "teacher": c.get("teacher", ""),
                    "notes": c.get("notes", ""),
                }
                for c in active_courses
            ],
            ensure_ascii=False,
        )
        content, err = _call_chat_api(
            settings,
            [
                {
                    "role": "system",
                    "content": (
                        f"你是校园课表 AI 助手“课小助”，风格：{persona}。"
                        f"当前为第 {current_week} 周，今天是 {WEEKDAYS[current_weekday - 1]}。"
                        "请严格依据用户提供的课表 JSON 回答，简明友好，适合手机阅读。"
                    ),
                },
                {
                    "role": "user",
                    "content": f"我的本周课表：{schedule_json}\n\n我的问题：{question}",
                },
            ],
        )
        if content:
            return content, f"AI API ({settings.get('api_model', '')})"

    # 本地智能问答引擎
    q = question.strip()
    today_list = get_day_courses(courses, current_weekday, current_week)
    tomorrow_wd = (current_weekday % 7) + 1
    tomorrow_list = get_day_courses(courses, tomorrow_wd, current_week)

    if "早八" in q:
        early_days = []
        for wd in range(1, 8):
            for c in get_day_courses(courses, wd, current_week):
                if int(c["start_period"]) == 1:
                    early_days.append(f"- **{WEEKDAYS[wd - 1]} 08:00**：《{c['name']}》 @ {c['location']}")
        if early_days:
            return (
                f"第 {current_week} 周共有 **{len(early_days)} 节早八**，请提前定好闹钟：\n"
                + "\n".join(early_days),
                "本地智能引擎",
            )
        return f"好消息！第 {current_week} 周一节早八都没有，可以安心睡个好觉啦～", "本地智能引擎"

    if "明天" in q:
        if not tomorrow_list:
            return f"明天（{WEEKDAYS[tomorrow_wd - 1]}）没有安排课程，全天空闲！", "本地智能引擎"
        lines = [f"明天（{WEEKDAYS[tomorrow_wd - 1]}）共有 **{len(tomorrow_list)} 门课**："]
        for c in tomorrow_list:
            s, e = get_course_time_range(c)
            lines.append(f"- **{s}-{e}** 《{c['name']}》 · {c['location']}")
        return "\n".join(lines), "本地智能引擎"

    if "今天" in q or "今日" in q:
        if not today_list:
            return f"今天（{WEEKDAYS[current_weekday - 1]}）全天无课，非常适合图书馆充电或休息！", "本地智能引擎"
        lines = [f"今天（{WEEKDAYS[current_weekday - 1]}）共有 **{len(today_list)} 门课**："]
        for c in today_list:
            s, e = get_course_time_range(c)
            lines.append(f"- **{s}-{e}** 《{c['name']}》 · {c['location']}")
        return "\n".join(lines), "本地智能引擎"

    if "空闲" in q or "自习" in q or "复习" in q or "规划" in q:
        free_report = []
        for wd in range(1, 6):
            dc = get_day_courses(courses, wd, current_week)
            if len(dc) <= 2:
                free_report.append(f"- **{WEEKDAYS[wd - 1]}**：仅 {len(dc)} 门课，最适合安排整块自习/做项目")
        if not free_report:
            free_report.append("- 本周工作日课表较满，建议优先利用晚间 19:00-21:30 或周末复习。")
        return (
            f"根据你第 {current_week} 周的课表，推荐以下**高效自习时段**：\n"
            + "\n".join(free_report)
            + "\n\n💡 建议：每天选 1 个 90 分钟番茄块，专攻高数或编程作业！",
            "本地智能引擎",
        )

    # 关键词检索具体课程
    matched = [c for c in active_courses if any(tok in c["name"] for tok in re.findall(r"[\u4e00-\u9fa5A-Za-z]{2,}", q))]
    if matched:
        lines = ["为你查到相关课程安排："]
        for c in matched:
            s, e = get_course_time_range(c)
            lines.append(
                f"- **{WEEKDAYS[int(c['weekday']) - 1]} {s}-{e}** 《{c['name']}》｜{c['location']}｜{c.get('teacher', '')}"
            )
        return "\n".join(lines), "本地智能引擎"

    # 默认周总览
    total_periods = sum(int(c["end_period"]) - int(c["start_period"]) + 1 for c in active_courses)
    return (
        f"第 {current_week} 周你共有 **{len(active_courses)} 门课**（{total_periods} 节）。\n"
        f"今天（{WEEKDAYS[current_weekday - 1]}）有 **{len(today_list)} 门课**，明天有 **{len(tomorrow_list)} 门课**。\n\n"
        "你可以试试问我：\n"
        "- 「这周哪几天有早八？」\n"
        "- 「明天有哪些课？」\n"
        "- 「帮我规划本周自习时间」\n"
        "- 「高等数学在哪里上课？」",
        "本地智能引擎",
    )
