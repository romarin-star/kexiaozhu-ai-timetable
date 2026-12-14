/* ==========================================================================
   课小助 v3.0 · 正式版核心引擎
   - 精确多段/离散周次模型 weeks: number[]（支持任意非连续周次组合）
   - 基于真实日期与开学周一自动推算当前教学周与跨周日程
   - 自定义 1-12 节上课/下课作息时间表
   - 原生 Android HttpURLConnection 无跨域直连大模型 API
   - Android 16 原生实况通知 + vivo 原生日历同步 + 后台精准闹钟
   ========================================================================== */

window.ClassEngine = (function () {
  const LS_COURSES = "classnote_courses_v3";
  const LS_SETTINGS = "classnote_settings_v4";
  const MAX_WEEK = 20;

  const WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"];

  const DEFAULT_PERIOD_TIMES = {
    "1": ["08:00", "08:45"],
    "2": ["08:55", "09:40"],
    "3": ["10:00", "10:45"],
    "4": ["10:55", "11:40"],
    "5": ["14:00", "14:45"],
    "6": ["14:55", "15:40"],
    "7": ["16:00", "16:45"],
    "8": ["16:55", "17:40"],
    "9": ["19:00", "19:45"],
    "10": ["19:55", "20:40"],
    "11": ["20:50", "21:35"],
    "12": ["21:45", "22:30"],
  };

  const LATE_PERIOD_TIMES = {
    "1": ["08:30", "09:15"],
    "2": ["09:25", "10:10"],
    "3": ["10:30", "11:15"],
    "4": ["11:25", "12:10"],
    "5": ["14:30", "15:15"],
    "6": ["15:25", "16:10"],
    "7": ["16:30", "17:15"],
    "8": ["17:25", "18:10"],
    "9": ["19:30", "20:15"],
    "10": ["20:25", "21:10"],
    "11": ["21:20", "22:05"],
    "12": ["22:15", "23:00"],
  };

  const COLOR_THEMES = {
    indigo: { bg: "#FBF0EB", border: "#D97757", text: "#7C3620", name: "陶土暖橙" },
    mint: { bg: "#EDF5F0", border: "#4F8267", text: "#234734", name: "鼠尾草绿" },
    sky: { bg: "#EEF3F8", border: "#4B6E99", text: "#233C5C", name: "石板灰蓝" },
    violet: { bg: "#F4EFF6", border: "#825B8C", text: "#492D51", name: "烟熏藕紫" },
    peach: { bg: "#FAF3E6", border: "#C28533", text: "#6E4814", name: "暖麦赭黄" },
    teal: { bg: "#F1F4EA", border: "#6C7D47", text: "#3A4520", name: "青苔橄榄" },
    rose: { bg: "#F9EFEF", border: "#B85C65", text: "#6B2A31", name: "干枯玫瑰" },
    amber: { bg: "#F3F1EB", border: "#7A756B", text: "#38352F", name: "暖石雅灰" },
  };

  const API_PRESETS = {
    "未配置": { base_url: "", model: "", vision_model: "" },
    "DeepSeek": { base_url: "https://api.deepseek.com/v1", model: "deepseek-chat", vision_model: "deepseek-chat" },
    "通义千问（阿里云百炼）": { base_url: "https://dashscope.aliyuncs.com/compatible-mode/v1", model: "qwen-plus", vision_model: "qwen-vl-plus" },
    "智谱 GLM": { base_url: "https://open.bigmodel.cn/api/paas/v4", model: "glm-4-flash", vision_model: "glm-4v-flash" },
    "Kimi（月之暗面）": { base_url: "https://api.moonshot.cn/v1", model: "moonshot-v1-8k", vision_model: "moonshot-v1-8k-vision-preview" },
    "硅基流动（SiliconFlow）": { base_url: "https://api.siliconflow.cn/v1", model: "Qwen/Qwen2.5-7B-Instruct", vision_model: "Qwen/Qwen2.5-VL-72B-Instruct" },
    "自定义服务": { base_url: "https://api.openai.com/v1", model: "gpt-4o-mini", vision_model: "gpt-4o-mini" },
  };

  const PERSONA_PROMPTS = {
    "温和提醒": "语气自然温和，简洁贴心，像靠谱的同学一样提醒上课与必带物品。",
    "简洁干练": "极致精炼、零废话，直接给出时间、地点与必带物品。",
    "严格督学": "认真督促准时出勤与课前准备，简短有力。",
    "轻松幽默": "轻松友好、略带校园日常幽默感，不浮夸。",
  };

  const COLOR_KEYS = Object.keys(COLOR_THEMES);

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function newId() {
    return "c-" + Math.random().toString(36).slice(2, 8);
  }

  function defaultSemesterStart() {
    const now = new Date();
    const y = now.getFullYear();
    const m = now.getMonth() + 1;
    // 秋季学期默认 9 月第一个周一；春季学期默认 2 月最后一个周一
    const target = m >= 8 || m === 1 ? new Date(m === 1 ? y - 1 : y, 8, 1) : new Date(y, 1, 24);
    const dow = target.getDay() === 0 ? 7 : target.getDay();
    const diffToMonday = dow === 1 ? 0 : 8 - dow;
    target.setDate(target.getDate() + diffToMonday);
    const pad = (n) => String(n).padStart(2, "0");
    return `${target.getFullYear()}-${pad(target.getMonth() + 1)}-${pad(target.getDate())}`;
  }

  const DEFAULT_SETTINGS = {
    semester_start: defaultSemesterStart(),
    remind_minutes: 15,
    persona: "温和提醒",
    enable_sound: true,
    enable_live_notification: true,
    show_weekend: false,
    show_non_current_week: true,
    period_times: clone(DEFAULT_PERIOD_TIMES),
    api_provider: "未配置",
    api_base_url: "",
    api_model: "",
    api_key: "",
  };

  /* ==========================================================================
     周次模型工具（核心：任意非连续、多段、单双周精确数组）
     ========================================================================== */
  function normalizeWeeks(courseOrWeeks) {
    if (Array.isArray(courseOrWeeks)) {
      const set = new Set();
      courseOrWeeks.forEach((n) => {
        const w = Math.round(Number(n));
        if (w >= 1 && w <= MAX_WEEK) set.add(w);
      });
      return Array.from(set).sort((a, b) => a - b);
    }
    if (courseOrWeeks && Array.isArray(courseOrWeeks.weeks) && courseOrWeeks.weeks.length) {
      return normalizeWeeks(courseOrWeeks.weeks);
    }
    const sw = Math.max(1, Math.min(MAX_WEEK, Number(courseOrWeeks?.start_week || 1)));
    const ew = Math.max(sw, Math.min(MAX_WEEK, Number(courseOrWeeks?.end_week || 16)));
    const wt = courseOrWeeks?.week_type || "all";
    const arr = [];
    for (let w = sw; w <= ew; w++) {
      if (wt === "odd" && w % 2 === 0) continue;
      if (wt === "even" && w % 2 !== 0) continue;
      arr.push(w);
    }
    return arr.length ? arr : [1];
  }

  function formatWeeksSummary(weeksInput) {
    const weeks = normalizeWeeks(weeksInput);
    if (!weeks.length) return "未设周次";
    if (weeks.length === 1) return `第 ${weeks[0]} 周`;

    // 检查是否整体为连续单周或连续双周
    const allOdd = weeks.every((w) => w % 2 === 1);
    const allEven = weeks.every((w) => w % 2 === 0);
    const step2 = weeks.length >= 3 && weeks.every((w, i) => i === 0 || w - weeks[i - 1] === 2);
    if (step2 && allOdd) return `${weeks[0]}-${weeks[weeks.length - 1]}周(单)`;
    if (step2 && allEven) return `${weeks[0]}-${weeks[weeks.length - 1]}周(双)`;

    // 合并连续区间，如 [1,2,3,4,7,8,12] -> "1-4, 7-8, 12周"
    const ranges = [];
    let start = weeks[0];
    let prev = weeks[0];
    for (let i = 1; i < weeks.length; i++) {
      if (weeks[i] === prev + 1) {
        prev = weeks[i];
      } else {
        ranges.push(start === prev ? `${start}` : `${start}-${prev}`);
        start = weeks[i];
        prev = weeks[i];
      }
    }
    ranges.push(start === prev ? `${start}` : `${start}-${prev}`);
    return `${ranges.join(", ")}周`;
  }

  /**
   * 解析任意中文课表周次表达：
   * 支持 "1-4, 7-12周"、"第2,5,8周"、"1-16周(单)"、"2-14双周"、"1-4周单, 6-10周"、"第6周"
   */
  function parseWeeksExpression(line) {
    const text = String(line || "");
    const set = new Set();

    // 1. 匹配所有明确带“周”的片段（可能含多段逗号分隔，如 "1-4,7-12周(单)" 或 "第2、5、8周"）
    const exprRegex = /第?\s*((?:\d{1,2}\s*[-~到至]\s*\d{1,2}|\d{1,2})(?:\s*[,，、]\s*(?:\d{1,2}\s*[-~到至]\s*\d{1,2}|\d{1,2}))*)\s*周(?:\s*[（(]?(单|双)周?[）)]?)?/g;
    let m;
    while ((m = exprRegex.exec(text)) !== null) {
      const body = m[1];
      const parity = m[2] || "";
      const parts = body.split(/[,，、]/).map((s) => s.trim()).filter(Boolean);
      for (const part of parts) {
        const rm = part.match(/^(\d{1,2})\s*[-~到至]\s*(\d{1,2})$/);
        if (rm) {
          const a = Math.max(1, Math.min(MAX_WEEK, Number(rm[1])));
          const b = Math.max(a, Math.min(MAX_WEEK, Number(rm[2])));
          for (let w = a; w <= b; w++) {
            if (parity === "单" && w % 2 === 0) continue;
            if (parity === "双" && w % 2 !== 0) continue;
            set.add(w);
          }
        } else {
          const single = Number(part);
          if (single >= 1 && single <= MAX_WEEK) set.add(single);
        }
      }
    }

    // 2. 处理 "1-16单周" / "2-14双周" 写法
    const compactParity = /(\d{1,2})\s*[-~到至]\s*(\d{1,2})\s*(单|双)周/g;
    while ((m = compactParity.exec(text)) !== null) {
      const a = Math.max(1, Math.min(MAX_WEEK, Number(m[1])));
      const b = Math.max(a, Math.min(MAX_WEEK, Number(m[2])));
      const parity = m[3];
      for (let w = a; w <= b; w++) {
        if (parity === "单" && w % 2 === 0) continue;
        if (parity === "双" && w % 2 !== 0) continue;
        set.add(w);
      }
    }

    if (set.size > 0) {
      // 如果整句单独提了单周/双周且只匹配到一个区间未带括号单双，做二次过滤
      const arr = Array.from(set).sort((a, b) => a - b);
      if (/单周/.test(text) && !/双周/.test(text) && arr.every((w, i) => i === 0 || w - arr[i - 1] === 1) && arr.length > 2) {
        return arr.filter((w) => w % 2 === 1);
      }
      if (/双周/.test(text) && !/单周/.test(text) && arr.every((w, i) => i === 0 || w - arr[i - 1] === 1) && arr.length > 2) {
        return arr.filter((w) => w % 2 === 0);
      }
      return arr;
    }

    // 默认 1-16 周
    const fallback = [];
    const wantOdd = /单周/.test(text);
    const wantEven = /双周/.test(text);
    for (let w = 1; w <= 16; w++) {
      if (wantOdd && w % 2 === 0) continue;
      if (wantEven && w % 2 !== 0) continue;
      fallback.push(w);
    }
    return fallback;
  }

  function parseSemesterMonday(semesterStartStr) {
    const parts = String(semesterStartStr || "").split("-").map(Number);
    const d = parts.length === 3 && parts[0] > 2000
      ? new Date(parts[0], parts[1] - 1, parts[2], 0, 0, 0, 0)
      : new Date();
    const dow = d.getDay() === 0 ? 7 : d.getDay();
    d.setDate(d.getDate() - (dow - 1));
    d.setHours(0, 0, 0, 0);
    return d;
  }

  /** 根据真实日期与开学第 1 周周一精准计算所属教学周（未截断，方便准确判断学期内外） */
  function getRawWeekForDate(dateObj, semesterStartStr) {
    const base = parseSemesterMonday(semesterStartStr);
    const cur = new Date(dateObj.getFullYear(), dateObj.getMonth(), dateObj.getDate(), 0, 0, 0, 0);
    const diffDays = Math.round((cur.getTime() - base.getTime()) / 86400000);
    return Math.floor(diffDays / 7) + 1;
  }

  function getClampedCurrentWeek(dateObj, semesterStartStr) {
    const raw = getRawWeekForDate(dateObj, semesterStartStr);
    return Math.max(1, Math.min(MAX_WEEK, raw));
  }

  function normalizeCourse(raw, idx = 0) {
    const weeks = normalizeWeeks(raw);
    const sp = Math.max(1, Math.min(12, Number(raw.start_period || 1)));
    const ep = Math.max(sp, Math.min(12, Number(raw.end_period || sp)));
    return {
      id: raw.id || newId(),
      name: String(raw.name || "未命名课程").trim() || "未命名课程",
      teacher: String(raw.teacher || "").trim(),
      location: String(raw.location || "").trim(),
      weekday: Math.max(1, Math.min(7, Number(raw.weekday || 1))),
      start_period: sp,
      end_period: ep,
      weeks,
      color: COLOR_THEMES[raw.color] ? raw.color : COLOR_KEYS[idx % COLOR_KEYS.length],
      remind: raw.remind !== false,
      notes: String(raw.notes || "").trim(),
    };
  }

  /* ==========================================================================
     原生 Android HttpURLConnection 异步代理
     ========================================================================== */
  const pendingHttp = {};
  window.__onNativeHttpResult = function (reqId, payloadStr) {
    const resolver = pendingHttp[reqId];
    if (!resolver) return;
    delete pendingHttp[reqId];
    try {
      resolver(JSON.parse(payloadStr));
    } catch (e) {
      resolver({ ok: false, status: 0, error: "响应解析失败：" + e.message });
    }
  };

  function nativeHttpPostJson(url, apiKey, bodyObj) {
    const jsonBody = JSON.stringify(bodyObj);
    if (window.AndroidBridge?.httpPostJsonAsync) {
      return new Promise((resolve) => {
        const reqId = "req_" + Date.now() + "_" + Math.random().toString(36).slice(2, 7);
        const timer = setTimeout(() => {
          if (pendingHttp[reqId]) {
            delete pendingHttp[reqId];
            resolve({ ok: false, status: 0, error: "请求超时，请检查网络连接或接口地址" });
          }
        }, 46000);
        pendingHttp[reqId] = (res) => {
          clearTimeout(timer);
          resolve(res);
        };
        window.AndroidBridge.httpPostJsonAsync(reqId, url, apiKey || "", jsonBody);
      });
    }

    const start = performance.now();
    return fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(apiKey ? { Authorization: `Bearer ${apiKey}` } : {}),
      },
      body: jsonBody,
    })
      .then(async (resp) => ({
        ok: resp.ok,
        status: resp.status,
        ms: Math.round(performance.now() - start),
        body: await resp.text(),
      }))
      .catch((err) => ({ ok: false, status: 0, error: String(err.message || err) }));
  }

  function normalizeChatEndpoint(baseUrl) {
    let url = String(baseUrl || "").trim().replace(/\/+$/, "");
    if (!url) return "";
    if (/\/chat\/completions$/i.test(url)) return url;
    if (/\/v\d+$/i.test(url) || /\/compatible-mode\/v1$/i.test(url) || /\/paas\/v4$/i.test(url)) {
      return `${url}/chat/completions`;
    }
    return `${url}/v1/chat/completions`;
  }

  /* ==========================================================================
     本地存储与迁移
     ========================================================================== */
  function loadCourses() {
    try {
      const raw = localStorage.getItem(LS_COURSES);
      if (raw !== null) {
        const arr = JSON.parse(raw);
        if (Array.isArray(arr)) return arr.map((c, i) => normalizeCourse(c, i));
      }
    } catch (_) {}
    // 正式版首次安装保持干净空课表，不注入假课程
    return [];
  }

  function saveCourses(courses) {
    const clean = courses.map((c, i) => normalizeCourse(c, i));
    localStorage.setItem(LS_COURSES, JSON.stringify(clean));
  }

  function loadSettings() {
    try {
      const raw = localStorage.getItem(LS_SETTINGS);
      if (raw) {
        const parsed = JSON.parse(raw);
        const merged = { ...clone(DEFAULT_SETTINGS), ...parsed };
        merged.period_times = { ...clone(DEFAULT_PERIOD_TIMES), ...(parsed.period_times || {}) };
        return merged;
      }
    } catch (_) {}
    const init = clone(DEFAULT_SETTINGS);
    saveSettings(init);
    return init;
  }

  function saveSettings(settings) {
    localStorage.setItem(LS_SETTINGS, JSON.stringify(settings));
  }

  function courseActiveInWeek(c, week) {
    return normalizeWeeks(c).includes(Number(week));
  }

  function getPeriodPair(periodTimes, periodNum) {
    const k = String(periodNum);
    return (periodTimes && periodTimes[k]) || DEFAULT_PERIOD_TIMES[k] || ["08:00", "08:45"];
  }

  function getCourseTimeRange(c, periodTimes) {
    const sp = Number(c.start_period || 1);
    const ep = Number(c.end_period || sp);
    return [getPeriodPair(periodTimes, sp)[0], getPeriodPair(periodTimes, ep)[1]];
  }

  function getRealNow() {
    const d = new Date();
    const weekday = d.getDay() === 0 ? 7 : d.getDay();
    const hh = String(d.getHours()).padStart(2, "0");
    const mm = String(d.getMinutes()).padStart(2, "0");
    return {
      date: d,
      weekday,
      clock_str: `${hh}:${mm}`,
      now_ms: d.getTime(),
    };
  }

  function getDayCourses(courses, weekday, week) {
    return courses
      .filter((c) => Number(c.weekday) === Number(weekday) && courseActiveInWeek(c, week))
      .sort((a, b) => Number(a.start_period) - Number(b.start_period));
  }

  function makeDateAtClock(baseDate, dayOffset, clkStr) {
    const [h, m] = String(clkStr).split(":").map(Number);
    return new Date(baseDate.getFullYear(), baseDate.getMonth(), baseDate.getDate() + dayOffset, h || 0, m || 0, 0, 0).getTime();
  }

  function getCourseStatus(c, now, remindMinutes, periodTimes, dayOffset = 0) {
    const [start_str, end_str] = getCourseTimeRange(c, periodTimes);
    const startMs = makeDateAtClock(now.date, dayOffset, start_str);
    const endMs = makeDateAtClock(now.date, dayOffset, end_str);
    const durationSec = Math.max(60, Math.round((endMs - startMs) / 1000));

    if (dayOffset === 0 && now.now_ms >= endMs) {
      return {
        state: "finished",
        label: "已下课",
        diff: Math.round((now.now_ms - endMs) / 60000),
        start_str,
        end_str,
        target_ms: endMs,
        duration_sec: durationSec,
        day_offset: 0,
        day_prefix: "",
      };
    }
    if (dayOffset === 0 && now.now_ms >= startMs && now.now_ms < endMs) {
      const remMin = Math.max(1, Math.ceil((endMs - now.now_ms) / 60000));
      return {
        state: "ongoing",
        label: `上课中 · 剩余 ${remMin} 分钟`,
        diff: remMin,
        start_str,
        end_str,
        target_ms: endMs,
        duration_sec: durationSec,
        day_offset: 0,
        day_prefix: "",
      };
    }

    const diffMin = Math.max(1, Math.ceil((startMs - now.now_ms) / 60000));
    if (dayOffset === 0 && diffMin <= remindMinutes) {
      return {
        state: "soon",
        label: `即将上课 · 还有 ${diffMin} 分钟`,
        diff: diffMin,
        start_str,
        end_str,
        target_ms: startMs,
        duration_sec: Math.max(60, remindMinutes * 60),
        day_offset: 0,
        day_prefix: "",
      };
    }

    const dayPrefix = dayOffset === 0 ? "" : dayOffset === 1 ? "明天" : WEEKDAYS[(now.weekday - 1 + dayOffset) % 7];
    const hrs = Math.floor(diffMin / 60);
    const mins = diffMin % 60;
    const desc = dayOffset === 0
      ? (hrs ? `${hrs}小时${mins}分后` : `${mins}分钟后`)
      : `${dayPrefix} ${start_str}`;

    return {
      state: "upcoming",
      label: dayOffset === 0 ? `待上课 · ${desc}` : `下节课程 · ${desc}`,
      diff: diffMin,
      start_str,
      end_str,
      target_ms: startMs,
      duration_sec: Math.max(3600, diffMin * 60),
      day_offset: dayOffset,
      day_prefix: dayPrefix,
    };
  }

  /** 精确周次集合交集冲突检测：允许同时间段不同周次排不同课程 */
  function detectConflicts(courses, cand, excludeId = null) {
    const candWeeks = new Set(normalizeWeeks(cand));
    return courses.filter((ex) => {
      if (excludeId && ex.id === excludeId) return false;
      if (Number(ex.weekday) !== Number(cand.weekday)) return false;
      if (Number(cand.end_period) < Number(ex.start_period) || Number(cand.start_period) > Number(ex.end_period)) return false;
      const exWeeks = normalizeWeeks(ex);
      const overlap = exWeeks.filter((w) => candWeeks.has(w));
      return overlap.length > 0;
    });
  }

  function isApiReady(settings) {
    return (
      settings.api_provider !== "未配置" &&
      Boolean((settings.api_key || "").trim()) &&
      Boolean((settings.api_base_url || "").trim()) &&
      Boolean((settings.api_model || "").trim())
    );
  }

  async function callOpenAICompat(settings, messages, modelOverride = null, temperature = 0.7, maxTokens = null) {
    if (!isApiReady(settings)) return { content: null, error: null, ms: 0 };
    const endpoint = normalizeChatEndpoint(settings.api_base_url);
    const model = (modelOverride || settings.api_model || "").trim();
    const payload = { model, messages, temperature };
    if (maxTokens) payload.max_tokens = maxTokens;

    const res = await nativeHttpPostJson(endpoint, settings.api_key.trim(), payload);
    if (!res.ok) {
      let detail = res.error || "";
      if (!detail && res.body) {
        try {
          const parsed = JSON.parse(res.body);
          detail = parsed?.error?.message || parsed?.message || res.body.slice(0, 160);
        } catch (_) {
          detail = res.body.slice(0, 160);
        }
      }
      return {
        content: null,
        error: `请求失败 (${res.status || "网络异常"}): ${detail || "请检查接口地址、模型名与密钥"}`,
        ms: res.ms || 0,
      };
    }

    try {
      const data = JSON.parse(res.body);
      const content = (data.choices?.[0]?.message?.content || "").trim();
      if (!content) return { content: null, error: "模型返回为空，请检查模型名称是否正确", ms: res.ms || 0 };
      return { content, error: null, ms: res.ms || 0 };
    } catch (_) {
      return { content: null, error: `接口返回格式异常：${String(res.body || "").slice(0, 100)}`, ms: res.ms || 0 };
    }
  }

  async function verifyAndSaveApi(formVals) {
    const nextSettings = { ...loadSettings(), ...formVals };
    if (formVals.api_provider === "未配置") {
      saveSettings({ ...nextSettings, api_base_url: "", api_model: "", api_key: "" });
      heroAiCache = { key: "", data: null };
      const st = buildState();
      syncAndroidNative(st);
      return { ok: true, state: st, message: "已关闭外部 AI 服务" };
    }
    if (!isApiReady(nextSettings)) {
      return { ok: false, error: "请完整填写接口地址、模型名称与 API Key" };
    }
    const { error, ms } = await callOpenAICompat(
      nextSettings,
      [{ role: "user", content: "hi" }],
      null,
      0.1,
      8
    );
    if (error) {
      return { ok: false, error };
    }
    saveSettings(nextSettings);
    heroAiCache = { key: "", data: null };
    const st = buildState();
    syncAndroidNative(st);
    return { ok: true, state: st, message: `AI 服务已就绪（${nextSettings.api_model} · ${ms}ms）` };
  }

  function inferItems(c) {
    const text = `${c.name || ""} ${c.location || ""} ${c.notes || ""}`;
    const items = ["校园卡 / 手机"];
    if (/Python|编程|机房|上机|算法|数据|人工智能|实验|设计|代码/i.test(text)) items.push("电脑与充电器");
    if (/高数|数学|线代|代数|物理|概率|微积分/.test(text)) items.push("教材与草稿本");
    if (/英语|外语|听力/.test(text)) items.push("教材与耳机");
    if (/体育|羽毛球|篮球|足球|网球|体育馆/.test(text)) items.push("运动装备与水杯");
    if (items.length === 1) items.push("课本与水杯");
    return items.slice(0, 3);
  }

  function buildLocalReminder(course, status, settings, prevCourse) {
    const persona = settings.persona || "温和提醒";
    const items = inferItems(course);
    const [start_str] = getCourseTimeRange(course, settings.period_times);
    const b1 = prevCourse ? String(prevCourse.location || "").split(" ")[0] : "";
    const b2 = String(course.location || "").split(" ")[0];
    const crossBuilding = Boolean(b1 && b2 && b1 !== b2 && status.day_offset === 0);

    let extra = "";
    if (crossBuilding) extra = `需换教学楼前往 ${course.location}，建议提前出发。`;
    else if (course.notes) extra = `${course.notes.slice(0, 34)}${course.notes.length > 34 ? "…" : ""}`;

    const diff = status.diff;
    const name = course.name;
    const loc = course.location || "教室";
    const prefix = status.day_offset > 0 ? `${status.day_prefix} ` : "";

    const ongoingMap = {
      "温和提醒": `正在上《${name}》，专注听讲，距下课还有 ${diff} 分钟。`,
      "简洁干练": `进行中：${name} · ${loc} · 剩 ${diff} 分钟。`,
      "严格督学": `《${name}》进行中，保持专注，距下课 ${diff} 分钟。`,
      "轻松幽默": `《${name}》上课中，还有 ${diff} 分钟下课，稳住别走神。`,
    };
    const soonMap = {
      "温和提醒": `还有 ${diff} 分钟上课，请前往 ${loc}。${extra}`,
      "简洁干练": `${diff} 分钟后开课：${name} · ${loc}。${extra}`,
      "严格督学": `距《${name}》仅剩 ${diff} 分钟，请立即前往 ${loc}。${extra}`,
      "轻松幽默": `${diff} 分钟后《${name}》在 ${loc} 开课，快出发吧。${extra}`,
    };
    const upcomingMap = {
      "温和提醒": `下一节是 ${prefix}${start_str} 的《${name}》（${loc}）。${extra}`,
      "简洁干练": `下一节 ${prefix}${start_str}：${name} · ${loc}。${extra}`,
      "严格督学": `下一节《${name}》将于 ${prefix}${start_str} 在 ${loc} 开始，请提前准备。${extra}`,
      "轻松幽默": `下一节是 ${prefix}${start_str} 的《${name}》，记得准时去 ${loc}。${extra}`,
    };
    const pool = status.state === "ongoing" ? ongoingMap : status.state === "soon" ? soonMap : upcomingMap;
    return {
      message: pool[persona] || pool["温和提醒"],
      items,
      aiGenerated: false,
    };
  }

  let heroAiCache = { key: "", data: null };

  async function fetchAiHeroReminder(state) {
    const { focus, settings } = state;
    if (!focus || !isApiReady(settings)) return null;
    const c = focus.course;
    const st = focus.status;
    const key = `${c.id}|${st.state}|${st.start_str}|${settings.persona}|${settings.api_model}`;
    if (heroAiCache.key === key && heroAiCache.data) return heroAiCache.data;

    const prompt = `请用【${settings.persona}】语气（${PERSONA_PROMPTS[settings.persona] || ""}）写一句 42 字以内的课前提醒，直接输出正文，不要标题和引号。\n课程：${c.name}，时间：${st.day_prefix ? st.day_prefix + " " : ""}${st.start_str}-${st.end_str}，地点：${c.location || "未填"}，状态：${st.label}，备注：${c.notes || "无"}。`;
    const { content } = await callOpenAICompat(
      settings,
      [
        { role: "system", content: "你是简洁优雅的校园课表提醒助手“课小助”。" },
        { role: "user", content: prompt },
      ],
      null,
      0.7,
      110
    );
    if (content) {
      const data = { message: content, items: inferItems(c), aiGenerated: true };
      heroAiCache = { key, data };
      return data;
    }
    return null;
  }

  function buildLocalBriefing(dayCourses, wdName, week, periodTimes) {
    if (!dayCourses.length) {
      return `**第 ${week} 周 · ${wdName} 无课**\n\n今天没有排课，适合自主安排学习：\n- **上午**：整理本周课程笔记或完成作业\n- **下午**：安排 2 小时专注自习或适度运动\n- **晚间**：确认明日首节课的时间与教室`;
    }
    const totalPeriods = dayCourses.reduce((acc, c) => acc + (Number(c.end_period) - Number(c.start_period) + 1), 0);
    const hasEarly = dayCourses.some((c) => Number(c.start_period) === 1);
    const hasNight = dayCourses.some((c) => Number(c.start_period) >= 9);
    const moves = [];
    for (let i = 0; i < dayCourses.length - 1; i++) {
      const c1 = dayCourses[i], c2 = dayCourses[i + 1];
      const b1 = String(c1.location || "").split(" ")[0];
      const b2 = String(c2.location || "").split(" ")[0];
      if (b1 && b2 && b1 !== b2 && Number(c2.start_period) - Number(c1.end_period) <= 1) {
        moves.push(`第 ${c1.end_period} 节后从 **${b1}** 前往 **${b2}**`);
      }
    }
    const occ = new Set();
    dayCourses.forEach((c) => {
      for (let p = Number(c.start_period); p <= Number(c.end_period); p++) occ.add(p);
    });
    const free = [];
    if (!occ.has(1) && !occ.has(2)) free.push(`上午 ${getPeriodPair(periodTimes, 1)[0]}-${getPeriodPair(periodTimes, 2)[1]}`);
    if (!occ.has(3) && !occ.has(4)) free.push(`上午 ${getPeriodPair(periodTimes, 3)[0]}-${getPeriodPair(periodTimes, 4)[1]}`);
    if (!occ.has(5) && !occ.has(6)) free.push(`下午 ${getPeriodPair(periodTimes, 5)[0]}-${getPeriodPair(periodTimes, 6)[1]}`);
    if (!occ.has(7) && !occ.has(8)) free.push(`下午 ${getPeriodPair(periodTimes, 7)[0]}-${getPeriodPair(periodTimes, 8)[1]}`);
    if (!occ.has(9) && !occ.has(10)) free.push(`晚间 ${getPeriodPair(periodTimes, 9)[0]}-${getPeriodPair(periodTimes, 10)[1]}`);

    const lines = [
      `**第 ${week} 周 · ${wdName} 日程概览**`,
      `今日共 **${dayCourses.length} 门课**（${totalPeriods} 小节）。`,
      "",
      "**要点提醒**",
    ];
    if (hasEarly) lines.push(`- **首节早课**：${getPeriodPair(periodTimes, 1)[0]} 开课，建议提前 25 分钟出门。`);
    if (moves.length) lines.push(`- **跨楼衔接**：${moves.join("；")}。`);
    if (hasNight) lines.push("- **晚间课程**：今晚有晚课，记得提前用餐。");
    if (!hasEarly && !moves.length && !hasNight) lines.push("- 今日排课节奏较为从容。");
    if (free.length) lines.push("", "**空闲自习窗口**", `- 推荐利用 **${free.slice(0, 2).join(" / ")}** 完成作业或复习。`);
    return lines.join("\n");
  }

  function localParseText(rawText) {
    const wdMap = { 一: 1, 二: 2, 三: 3, 四: 4, 五: 5, 六: 6, 日: 7, 天: 7 };
    const lines = rawText.split(/[\n;；]+/).map((s) => s.trim()).filter(Boolean);
    return lines.map((line, idx) => {
      let wd = 1;
      const mWd = line.match(/(?:周|星期)([一二三四五六日天1-7])/);
      if (mWd) wd = /\d/.test(mWd[1]) ? Number(mWd[1]) : (wdMap[mWd[1]] || 1);

      let sp = 1, ep = 2;
      const mP = line.match(/第?(\d{1,2})\s*[-~到至]\s*(\d{1,2})\s*节/);
      if (mP) { sp = Number(mP[1]); ep = Number(mP[2]); }
      else if (/早八|上午1/.test(line)) { sp = 1; ep = 2; }
      else if (/上午/.test(line)) { sp = 3; ep = 4; }
      else if (/下午/.test(line)) { sp = 5; ep = 6; }
      else if (/晚上|晚课/.test(line)) { sp = 9; ep = 10; }

      const weeks = parseWeeksExpression(line);

      let teacher = "";
      const mT = line.match(/([\u4e00-\u9fa5]{1,3})(?:老师|教授|副教授|讲师)/);
      if (mT) teacher = mT[1] + "老师";

      let locSource = line
        .replace(/(?:周|星期)[一二三四五六日天1-7]/g, " ")
        .replace(/第?\d{1,2}\s*[-~到至]\s*\d{1,2}\s*节/g, " ")
        .replace(/第?\s*(?:\d{1,2}\s*[-~到至]\s*\d{1,2}|\d{1,2})(?:\s*[,，、]\s*(?:\d{1,2}\s*[-~到至]\s*\d{1,2}|\d{1,2}))*\s*周(?:\s*[（(]?(?:单|双)周?[）)]?)?/g, " ")
        .replace(/\d{1,2}\s*[-~到至]\s*\d{1,2}\s*(?:单|双)周/g, " ")
        .replace(/上午|下午|晚上|早八|单周|双周/g, " ");

      let location = "";
      const mLoc = locSource.match(/(?:在|地点[:：]?\s*|@)?([\u4e00-\u9fa5]{1,5}(?:教学楼|实验楼|综合楼|楼|馆|中心|空间|机房|实验室)\s*[A-Za-z]?\d{2,4}|教[A-Za-z]?\d{2,4}|[A-Za-z]\d{3})/);
      if (mLoc) location = mLoc[1].trim();

      let name = "";
      const mBook = line.match(/[《「"]([^》」"]+)[》」"]/);
      if (mBook) {
        name = mBook[1].trim();
      } else {
        let cleaned = locSource;
        if (location) cleaned = cleaned.replace(location, " ");
        cleaned = cleaned
          .replace(/[\u4e00-\u9fa5]{1,3}(?:老师|教授|副教授|讲师)/g, " ")
          .replace(/地点[:：]?|课前|在|上/g, " ");
        const tokens = cleaned
          .split(/[\s，,、]+/)
          .map((t) => t.replace(/^[，,。：:()（）@]+|[，,。：:()（）@]+$/g, ""))
          .filter((t) => t.length >= 2);
        name = tokens[0] || `新课程 ${idx + 1}`;
      }

      return normalizeCourse(
        {
          id: newId(),
          name,
          teacher,
          location,
          weekday: wd,
          start_period: sp,
          end_period: ep,
          weeks,
          remind: true,
          notes: "",
        },
        idx
      );
    });
  }

  function getGreeting(clk) {
    const h = Number(String(clk || "08:00").split(":")[0]);
    if (h < 6) return "夜深了";
    if (h < 11) return "早上好";
    if (h < 14) return "中午好";
    if (h < 18) return "下午好";
    return "晚上好";
  }

  function buildState(viewWeekOverride = null) {
    const courses = loadCourses();
    const settings = loadSettings();
    const periodTimes = settings.period_times || clone(DEFAULT_PERIOD_TIMES);
    const now = getRealNow();
    const currentWeek = getClampedCurrentWeek(now.date, settings.semester_start);
    const viewWeek = viewWeekOverride ? Math.max(1, Math.min(MAX_WEEK, Number(viewWeekOverride))) : currentWeek;
    const remindMinutes = Number(settings.remind_minutes || 15);

    const dayCourses = getDayCourses(courses, now.weekday, currentWeek);
    const weekCourses = courses.filter((c) => courseActiveInWeek(c, viewWeek));
    const nonWeekCourses = courses.filter((c) => !courseActiveInWeek(c, viewWeek));

    const today_items = [];
    let focus = null;
    let prevCourse = null;

    dayCourses.forEach((c, idx) => {
      const status = getCourseStatus(c, now, remindMinutes, periodTimes, 0);
      today_items.push({ course: c, status });
      if (!focus && ["ongoing", "soon", "upcoming"].includes(status.state)) {
        focus = { course: c, status };
        prevCourse = idx > 0 ? dayCourses[idx - 1] : null;
      }
    });

    // 今天无待上课时，按真实日期精确推算未来 14 天内下一节课程（自动跨周）
    if (!focus && courses.length) {
      for (let offset = 1; offset <= 14; offset++) {
        const targetDate = new Date(now.date.getFullYear(), now.date.getMonth(), now.date.getDate() + offset);
        const targetWd = targetDate.getDay() === 0 ? 7 : targetDate.getDay();
        const targetWeek = getRawWeekForDate(targetDate, settings.semester_start);
        const list = getDayCourses(courses, targetWd, targetWeek);
        if (list.length) {
          const c = list[0];
          const status = getCourseStatus(c, now, remindMinutes, periodTimes, offset);
          focus = { course: c, status };
          break;
        }
      }
    }

    const ai_reminder = focus ? buildLocalReminder(focus.course, focus.status, settings, prevCourse) : null;

    return {
      courses,
      week_courses: weekCourses,
      non_week_courses: nonWeekCourses,
      settings,
      meta: {
        current_week: currentWeek,
        view_week: viewWeek,
        weekday: now.weekday,
        weekday_name: WEEKDAYS[now.weekday - 1],
        clock_str: now.clock_str,
        api_ready: isApiReady(settings),
        greeting: getGreeting(now.clock_str),
        total_today: today_items.length,
        remaining_today: today_items.filter((i) => i.status.state !== "finished").length,
      },
      today_items,
      focus,
      ai_reminder,
      color_themes: COLOR_THEMES,
      period_times: periodTimes,
      weekdays: WEEKDAYS,
      api_presets: API_PRESETS,
      personas: Object.keys(PERSONA_PROMPTS),
    };
  }

  async function chat(question) {
    const courses = loadCourses();
    const settings = loadSettings();
    const periodTimes = settings.period_times || DEFAULT_PERIOD_TIMES;
    const now = getRealNow();
    const currentWeek = getClampedCurrentWeek(now.date, settings.semester_start);
    const q = question.trim();
    const dayCourses = getDayCourses(courses, now.weekday, currentWeek);

    if (isApiReady(settings)) {
      const scheduleSummary = JSON.stringify(
        courses.map((c) => ({
          name: c.name,
          day: WEEKDAYS[c.weekday - 1],
          periods: `${c.start_period}-${c.end_period}节`,
          time: getCourseTimeRange(c, periodTimes).join("-"),
          weeks: formatWeeksSummary(c.weeks),
          activeThisWeek: courseActiveInWeek(c, currentWeek),
          location: c.location,
          teacher: c.teacher,
          notes: c.notes || "",
        }))
      );
      const { content, error } = await callOpenAICompat(settings, [
        {
          role: "system",
          content: `你是校园课表助手“课小助”，风格：${settings.persona}（${PERSONA_PROMPTS[settings.persona] || ""}）。当前真实时间是第 ${currentWeek} 周 ${WEEKDAYS[now.weekday - 1]} ${now.clock_str}。请严格依据用户课表（注意区分每门课的具体上课周次）简明作答。`,
        },
        {
          role: "user",
          content: `我的完整课表：${scheduleSummary}\n\n问题：${q}`,
        },
      ]);
      if (content) return { answer: content, source: settings.api_model, apiError: null };
      const fallback = buildLocalChatAnswer(q, courses, dayCourses, currentWeek, now.date, settings.semester_start, periodTimes);
      return { answer: fallback, source: "离线规则回复", apiError: error };
    }

    return {
      answer: buildLocalChatAnswer(q, courses, dayCourses, currentWeek, now.date, settings.semester_start, periodTimes),
      source: "课小助",
      apiError: null,
    };
  }

  function buildLocalChatAnswer(q, courses, todayList, currentWeek, nowDate, semesterStart, periodTimes) {
    if (!courses.length) {
      return "当前还没有课程记录。可以先在「智能导课」粘贴文字/上传截图，或在「课表」手动添加课程。";
    }
    const todayWd = nowDate.getDay() === 0 ? 7 : nowDate.getDay();
    if (/简报|日程诊断|今日规划/.test(q)) {
      return buildLocalBriefing(todayList, WEEKDAYS[todayWd - 1], currentWeek, periodTimes);
    }
    const tmrDate = new Date(nowDate.getFullYear(), nowDate.getMonth(), nowDate.getDate() + 1);
    const tmrWd = tmrDate.getDay() === 0 ? 7 : tmrDate.getDay();
    const tmrWeek = getRawWeekForDate(tmrDate, semesterStart);
    const tmrList = getDayCourses(courses, tmrWd, tmrWeek);

    if (q.includes("早八") || q.includes("早课")) {
      const early = [];
      for (let wd = 1; wd <= 7; wd++) {
        getDayCourses(courses, wd, currentWeek).forEach((c) => {
          if (Number(c.start_period) === 1) {
            early.push(`- **${WEEKDAYS[wd - 1]} ${getPeriodPair(periodTimes, 1)[0]}**：《${c.name}》 · ${c.location || "未填教室"}`);
          }
        });
      }
      return early.length ? `第 ${currentWeek} 周共有 **${early.length} 节早课**：\n${early.join("\n")}` : `第 ${currentWeek} 周没有第一节早课。`;
    }
    if (q.includes("明天")) {
      return tmrList.length
        ? `明天（第 ${tmrWeek} 周 ${WEEKDAYS[tmrWd - 1]}）共有 **${tmrList.length} 门课**：\n` + tmrList.map((c) => `- **${getCourseTimeRange(c, periodTimes).join("-")}** 《${c.name}》 · ${c.location || "未填教室"}`).join("\n")
        : `明天（第 ${tmrWeek} 周 ${WEEKDAYS[tmrWd - 1]}）全天无课。`;
    }
    if (/今天|今日/.test(q)) {
      return todayList.length
        ? `今天（第 ${currentWeek} 周 ${WEEKDAYS[todayWd - 1]}）共有 **${todayList.length} 门课**：\n` + todayList.map((c) => `- **${getCourseTimeRange(c, periodTimes).join("-")}** 《${c.name}》 · ${c.location || "未填教室"}`).join("\n")
        : "今天全天无课。";
    }
    if (/空闲|自习|复习|规划/.test(q)) {
      const freeDays = [];
      for (let wd = 1; wd <= 5; wd++) {
        const dc = getDayCourses(courses, wd, currentWeek);
        if (dc.length <= 2) freeDays.push(`- **${WEEKDAYS[wd - 1]}**：仅 ${dc.length} 门课，适合安排整块自习`);
      }
      return `第 ${currentWeek} 周推荐自习时段：\n${freeDays.length ? freeDays.join("\n") : "- 本周工作日课程较满，建议利用晚间或周末复习。"}`;
    }

    const matched = courses.filter((c) => {
      const words = q.match(/[\u4e00-\u9fa5A-Za-z]{2,}/g) || [];
      return words.some((w) => c.name.includes(w));
    });
    if (matched.length) {
      return "为你查到以下课程：\n" + matched.map((c) => `- **${WEEKDAYS[c.weekday - 1]} ${getCourseTimeRange(c, periodTimes).join("-")}** 《${c.name}》（${formatWeeksSummary(c.weeks)}）· ${c.location || "未填教室"}`).join("\n");
    }

    const activeCount = courses.filter((c) => courseActiveInWeek(c, currentWeek)).length;
    return `当前为第 ${currentWeek} 周，本周共 **${activeCount} 门课**（总课表 ${courses.length} 门）。在「设置 → AI 服务」配置模型后可进行自由开放问答。`;
  }

  async function parseText(text) {
    const courses = loadCourses();
    const settings = loadSettings();
    let parsed = null;
    let source = "智能解析";
    let apiError = null;

    if (isApiReady(settings)) {
      const { content, error } = await callOpenAICompat(
        settings,
        [
          {
            role: "system",
            content: "你是大学教务课表结构化解析引擎，严格只输出合法 JSON 数组，不要任何额外解释。",
          },
          {
            role: "user",
            content:
              "提取全部课程为 JSON 数组。每项字段：name(字符串), teacher(字符串), location(字符串), weekday(1-7整数), start_period(1-12整数), end_period(1-12整数), weeks(1-20的整数数组，精确展开多段周次或单双周，如'1-4,7-8周'展开为[1,2,3,4,7,8]), notes(简短备注)。\n\n课程文本：\n" +
              text,
          },
        ],
        null,
        0.1
      );
      if (content) {
        try {
          const m = content.match(/\[[\s\S]*\]/);
          const arr = JSON.parse(m ? m[0] : content);
          if (Array.isArray(arr) && arr.length) {
            parsed = arr.map((it, idx) => normalizeCourse(it, idx));
            source = settings.api_model;
          }
        } catch (_) {
          apiError = "模型返回 JSON 解析异常，已使用本地规则解析";
        }
      } else if (error) {
        apiError = error;
      }
    }

    if (!parsed) parsed = localParseText(text);
    parsed.forEach((item) => {
      const conflicts = detectConflicts(courses, item);
      item.conflict_with = conflicts.length ? conflicts[0].name : "";
    });
    return { courses: parsed, source, apiError };
  }

  async function parseImage(dataUrl) {
    const courses = loadCourses();
    const settings = loadSettings();

    if (!isApiReady(settings)) {
      return {
        courses: [],
        source: "",
        needApi: true,
        apiError: "截图识课需要视觉大模型支持，请先前往「设置 → AI 服务」配置模型（推荐通义千问 VL、智谱 GLM-4V 或 GPT-4o）。",
      };
    }

    const vModel = API_PRESETS[settings.api_provider]?.vision_model || settings.api_model;
    const { content, error } = await callOpenAICompat(
      settings,
      [
        {
          role: "user",
          content: [
            {
              type: "text",
              text: "这是一张大学课程表截图。请识别图中所有课程，严格只输出 JSON 数组，不要任何解释。每项字段：name, teacher, location, weekday(1-7), start_period(1-12), end_period(1-12), weeks(1-20的整数数组，精确展开单双周和多段周次), notes。",
            },
            { type: "image_url", image_url: { url: dataUrl } },
          ],
        },
      ],
      vModel,
      0.1
    );

    if (error) {
      return { courses: [], source: vModel, apiError: error };
    }

    try {
      const m = content.match(/\[[\s\S]*\]/);
      const arr = JSON.parse(m ? m[0] : content);
      if (!Array.isArray(arr) || !arr.length) {
        return { courses: [], source: vModel, apiError: "未在图片中识别到有效课程，请尝试上传更清晰的课表截图。" };
      }
      const parsed = arr.map((it, idx) => normalizeCourse(it, idx));
      parsed.forEach((item) => {
        const conflicts = detectConflicts(courses, item);
        item.conflict_with = conflicts.length ? conflicts[0].name : "";
      });
      return { courses: parsed, source: vModel, apiError: null };
    } catch (_) {
      return { courses: [], source: vModel, apiError: "识别结果解析失败，请确认所选模型支持图片视觉理解。" };
    }
  }

  function buildCalendarEventsList() {
    const courses = loadCourses();
    const settings = loadSettings();
    const periodTimes = settings.period_times || DEFAULT_PERIOD_TIMES;
    const remind = Number(settings.remind_minutes || 15);
    const baseMonday = parseSemesterMonday(settings.semester_start);

    const events = [];
    for (const c of courses) {
      const [sStr, eStr] = getCourseTimeRange(c, periodTimes);
      const [sh, sm] = sStr.split(":").map(Number);
      const [eh, em] = eStr.split(":").map(Number);
      const weeks = normalizeWeeks(c);
      for (const wk of weeks) {
        const dayOffset = (wk - 1) * 7 + (Number(c.weekday) - 1);
        const startDt = new Date(baseMonday.getFullYear(), baseMonday.getMonth(), baseMonday.getDate() + dayOffset, sh, sm, 0);
        const endDt = new Date(baseMonday.getFullYear(), baseMonday.getMonth(), baseMonday.getDate() + dayOffset, eh, em, 0);
        events.push({
          title: c.name,
          location: c.location || "",
          description: `第 ${wk} 周 · 第 ${c.start_period}-${c.end_period} 节${c.teacher ? `\n教师：${c.teacher}` : ""}${c.notes ? `\n备注：${c.notes}` : ""}`,
          startMs: startDt.getTime(),
          endMs: endDt.getTime(),
          remindMinutes: c.remind === false ? 0 : remind,
        });
      }
    }
    return events;
  }

  function exportIcs() {
    const events = buildCalendarEventsList();
    const pad = (n) => String(n).padStart(2, "0");
    const fmt = (ms) => {
      const d = new Date(ms);
      return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}T${pad(d.getHours())}${pad(d.getMinutes())}00`;
    };
    const lines = [
      "BEGIN:VCALENDAR",
      "VERSION:2.0",
      "PRODID:-//ClassNote//Campus Timetable//CN",
      "X-WR-CALNAME:课小助课程表",
      "X-WR-TIMEZONE:Asia/Shanghai",
    ];
    events.forEach((ev, i) => {
      lines.push(
        "BEGIN:VEVENT",
        `UID:ev-${i}-${ev.startMs}@classnote`,
        `DTSTART;TZID=Asia/Shanghai:${fmt(ev.startMs)}`,
        `DTEND;TZID=Asia/Shanghai:${fmt(ev.endMs)}`,
        `SUMMARY:${ev.title}`,
        `LOCATION:${ev.location}`,
        `DESCRIPTION:${ev.description.replace(/\n/g, "\\n")}`
      );
      if (ev.remindMinutes > 0) {
        lines.push(
          "BEGIN:VALARM",
          "ACTION:DISPLAY",
          `DESCRIPTION:还有${ev.remindMinutes}分钟上课：${ev.title}（${ev.location}）`,
          `TRIGGER:-PT${ev.remindMinutes}M`,
          "END:VALARM"
        );
      }
      lines.push("END:VEVENT");
    });
    lines.push("END:VCALENDAR");
    return lines.join("\r\n");
  }

  function syncAndroidNative(state) {
    if (!window.AndroidBridge) return;
    try {
      const { courses, settings, focus, ai_reminder } = state;
      const periodTimes = settings.period_times || DEFAULT_PERIOD_TIMES;
      const remindMin = Number(settings.remind_minutes || 15);

      // 1. 仅在课前 2 小时内或正在上课时更新系统实况通知，避免闲时常驻打扰
      if (
        settings.enable_live_notification !== false &&
        focus &&
        focus.status.day_offset === 0 &&
        (focus.status.state === "ongoing" || focus.status.diff <= 120) &&
        window.AndroidBridge.updateLiveNotification
      ) {
        const c = focus.course;
        const st = focus.status;
        const shortChip = st.diff >= 60 ? `${Math.floor(st.diff / 60)}h${st.diff % 60}m` : `${Math.max(1, st.diff)}分`;
        const sub = `${st.start_str}-${st.end_str} · ${c.location || "未填教室"}${ai_reminder?.message ? ` · ${ai_reminder.message}` : ""}`;
        const pct = st.state === "ongoing" ? 50 : Math.max(10, Math.min(95, Math.round(((120 - st.diff) / 120) * 100)));
        window.AndroidBridge.updateLiveNotification(
          c.name,
          sub,
          shortChip,
          st.target_ms,
          pct,
          st.state === "ongoing"
        );
      } else if (window.AndroidBridge.cancelLiveNotification) {
        window.AndroidBridge.cancelLiveNotification();
      }

      // 2. 精确按每日真实所属教学周同步未来 14 天课前闹钟
      if (window.AndroidBridge.syncWeeklyAlarms) {
        const now = new Date();
        const alarms = [];
        let reqCode = 2000;
        for (let offset = 0; offset < 14; offset++) {
          const targetDate = new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset);
          const wd = targetDate.getDay() === 0 ? 7 : targetDate.getDay();
          const wk = getRawWeekForDate(targetDate, settings.semester_start);
          getDayCourses(courses, wd, wk).forEach((c) => {
            if (c.remind === false) return;
            const [sStr] = getCourseTimeRange(c, periodTimes);
            const [h, m] = sStr.split(":").map(Number);
            const classMs = new Date(targetDate.getFullYear(), targetDate.getMonth(), targetDate.getDate(), h, m, 0).getTime();
            const triggerAt = classMs - remindMin * 60 * 1000;
            if (triggerAt > Date.now() + 5000) {
              alarms.push({
                id: reqCode++,
                triggerAt,
                title: `还有 ${remindMin} 分钟上课 · ${c.name}`,
                body: `${c.location || "未填教室"}${c.teacher ? `（${c.teacher}）` : ""}${c.notes ? ` · ${c.notes}` : ""}`,
              });
            }
          });
        }
        window.AndroidBridge.syncWeeklyAlarms(JSON.stringify(alarms.slice(0, 50)));
      }
    } catch (_) {}
  }

  return {
    MAX_WEEK,
    DEFAULT_PERIOD_TIMES,
    LATE_PERIOD_TIMES,
    normalizeWeeks,
    formatWeeksSummary,
    parseWeeksExpression,
    getRawWeekForDate,
    getClampedCurrentWeek,
    detectConflicts,
    getState: async (viewWeekOverride = null) => {
      const st = buildState(viewWeekOverride);
      syncAndroidNative(st);
      return st;
    },
    createCourse: async (payload, viewWeekOverride = null) => {
      if (!payload.name?.trim()) throw new Error("请填写课程名称");
      const weeks = normalizeWeeks(payload.weeks);
      if (!weeks.length) throw new Error("请至少选择 1 个上课周次");
      if (Number(payload.end_period) < Number(payload.start_period)) throw new Error("结束节次不能小于开始节次");
      const courses = loadCourses();
      const item = normalizeCourse({ ...payload, weeks, id: newId() }, courses.length);
      const conflicts = detectConflicts(courses, item);
      if (conflicts.length) {
        const names = conflicts.map((x) => `${x.name}（${formatWeeksSummary(x.weeks)}）`).join("、");
        throw new Error(`与 ${names} 在重叠周次时间冲突`);
      }
      courses.push(item);
      saveCourses(courses);
      const st = buildState(viewWeekOverride);
      syncAndroidNative(st);
      return { ok: true, state: st };
    },
    updateCourse: async (id, payload, viewWeekOverride = null) => {
      const weeks = normalizeWeeks(payload.weeks);
      if (!weeks.length) throw new Error("请至少选择 1 个上课周次");
      if (Number(payload.end_period) < Number(payload.start_period)) throw new Error("结束节次不能小于开始节次");
      const courses = loadCourses();
      const idx = courses.findIndex((c) => c.id === id);
      if (idx < 0) throw new Error("课程不存在");
      const updated = normalizeCourse({ ...payload, weeks, id }, idx);
      const conflicts = detectConflicts(courses, updated, id);
      if (conflicts.length) {
        const names = conflicts.map((x) => `${x.name}（${formatWeeksSummary(x.weeks)}）`).join("、");
        throw new Error(`与 ${names} 在重叠周次时间冲突`);
      }
      courses[idx] = updated;
      saveCourses(courses);
      const st = buildState(viewWeekOverride);
      syncAndroidNative(st);
      return { ok: true, state: st };
    },
    deleteCourse: async (id, viewWeekOverride = null) => {
      const courses = loadCourses().filter((c) => c.id !== id);
      saveCourses(courses);
      const st = buildState(viewWeekOverride);
      syncAndroidNative(st);
      return { ok: true, state: st };
    },
    batchImport: async (list, viewWeekOverride = null) => {
      const courses = loadCourses();
      let added = 0, skipped = 0;
      for (const raw of list) {
        const item = normalizeCourse({ ...raw, id: newId() }, courses.length);
        if (detectConflicts(courses, item).length) skipped++;
        else { courses.push(item); added++; }
      }
      saveCourses(courses);
      const st = buildState(viewWeekOverride);
      syncAndroidNative(st);
      return { ok: true, added, skipped, state: st };
    },
    clearCourses: async () => {
      saveCourses([]);
      const st = buildState();
      syncAndroidNative(st);
      return { ok: true, state: st };
    },
    patchSettings: async (updates, viewWeekOverride = null) => {
      const settings = { ...loadSettings(), ...updates };
      saveSettings(settings);
      heroAiCache = { key: "", data: null };
      const st = buildState(viewWeekOverride);
      syncAndroidNative(st);
      return { ok: true, state: st };
    },
    verifyAndSaveApi,
    chat,
    parseText,
    parseImage,
    fetchAiHeroReminder,
    buildCalendarEventsList,
    exportIcs,
    syncAndroidNative,
  };
})();
