<div align="center">

# 课小助 · AI 智能课表提醒工具

**《基于 AI 的校园生活效率工具开发》课程项目实现**

采用 **Claude 暖纸极简美学（Warm Alabaster + Terracotta）** 与 **Python FastAPI + 移动端 SPA + 独立原生安卓 APK** 打造的校园课程表智能提醒与日程规划助手。

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Android APK](https://img.shields.io/badge/Android-v3.9.2%20APK-3DDC84?style=flat-square&logo=android&logoColor=white)](./课小助_v3.9.2.apk)
[![LLM API](https://img.shields.io/badge/AI-OpenAI%20Compatible-D97757?style=flat-square)](#ai-模型支持)

[🎬 演示视频](./课小助_演示视频.mp4) · [📱 下载安卓 APK（v3.9.2）](./课小助_v3.9.2.apk) · [🚀 快速运行](#快速开始) · [🏗️ 系统架构](#技术架构)

</div>

---

## 项目背景与解决痛点

针对大学生日常排课与上课场景中的高频痛点，本项目无需复杂模型训练，通过轻量化架构结合大模型 / 视觉 API，在 16 学时内完整落地：

1. **早八易忘课与迟到痛点**：传统静态课表缺乏课前主动倒计时与强提醒，早课和临时调课容易错过。
2. **多段单双周排课混乱**：高校课程常见单双周、非连续多段周次（如 `1-4, 7-12周`），手动录入繁琐且容易看错本周课程。
3. **跨教学楼赶课与漏带物品**：相邻节次跨楼衔接紧张，实验课、体育课、英语课必带物品繁杂，缺乏贴合情境的课前清单。

---

## 演示视频与界面预览

> 🎬 **完整功能演示视频（1080p 带配音字幕，3 分 06 秒）**：点击查看或下载仓库根目录的 [课小助_演示视频.mp4](./课小助_演示视频.mp4)

| 今日概览 & 课前智能提醒 | 多周次周课表网格 & 精准编辑 |
| :---: | :---: |
| ![今日概览与课前智能提醒](./docs/preview/01_today.jpg) | ![多周次周课表与精准编辑](./docs/preview/02_week.jpg) |

| AI 对话规划 · 今日日程简报 | AI 智能导课（教务文本 + 截图识课） |
| :---: | :---: |
| ![AI对话规划与日程诊断](./docs/preview/03_ai_chat.jpg) | ![AI智能导课](./docs/preview/04_ai_import.jpg) |

---

## 核心功能

### 1. 今日概览 & AI 课前智能提醒
- **自动推算教学周**：根据设置的「学期第 1 周周一日期」自动计算当前教学周与今日课程状态。
- **课前紧急倒计时条**：课前 15 分钟内（可自定义 5–30 分钟）顶部自动亮起呼吸灯预警条，主卡片聚焦下一节课程的教室、教师与必带物品清单。
- **4 种 AI 提醒语气实时切换**：支持在「温和提醒 / 简洁干练 / 严格督学 / 轻松幽默」间一键切换。
- **今日课程时间轴**：清晰区分「上课中 / 即将开课 / 待上课 / 已下课」状态，轻点任意卡片滑出底部抽屉编辑。

### 2. 1–20 周精确周课表 & 自定义作息
- **莫兰迪 8 色系课表网格**：支持「周一至五」与「全周」视图一键切换。
- **任意非连续周次模型**：底层以 `weeks: number[]` 精确存储周次，翻看其他周次时非本周课程自动灰显标注「非本周」，并支持一键「回本周」。
- **底部抽屉可视化点选 & 冲突检测**：支持 1–20 周网格点选及常用快捷预设（`1-16周` / `单周` / `双周` / `1-8周` / `9-16周`），新增或编辑时自动检测时间冲突。
- **1–12 节作息时间编辑器**：内置 `08:00` 与 `08:30` 两套常见高校作息预设，支持逐节自由微调。

### 3. AI 智能助手（对话规划 + 智能导课）
- **今日日程简报 & 自然语言问答**：一键诊断早八预警、相邻跨教学楼赶课风险与黄金自习时段；支持自由查询早课、明日安排、自习规划与具体课程信息。
- **教务文本一键解析**：支持多行粘贴含多段周次、单双周的自然语言或教务系统文本（例如 `周二第3-4节 大学物理 理学楼B202 郑老师 1-4,7-12周`），自动结构化提取并预检时间冲突，一键批量导入。
- **课表截图识图导课**：配置支持视觉的大模型后，可直接从相册上传教务课表截图自动识别并导入课程。
- **免 Key 本地中文智能引擎兜底**：未配置云端 API Key 时亦可流畅完成日程简报、课表问答与复杂文本解析，开箱即用。

### 4. 多端兼容 & 原生系统级联动
- **标准 `.ics` 日历导出**：一键导出通用 iCalendar 文件，直接导入 iOS / Android / 鸿蒙系统日历。
- **独立安卓安装包（[课小助_v3.9.2.apk](./课小助_v3.9.2.apk)）**：无需 Android Studio / Gradle，通过原生 Android Bridge 实现：
  - 系统实况倒计时通知（锁屏与状态栏实时展示课前倒计时）
  - 一键写入手机系统原生日历
  - 未来 14 天后台精准闹钟（`AlarmManager` + 开机自启恢复）
  - 原生 `HttpURLConnection` 异步代理，无跨域直连各大模型 API

---

## 技术架构

![技术架构与交付成果](./docs/preview/05_architecture.jpg)

| 层级 | 技术选型与职责 |
| --- | --- |
| **交互呈现层** | 原生 HTML5 / CSS3 / ES6 移动端 SPA，暖纸极简视觉设计，Web 与 Android WebView 全屏适配 |
| **业务与排课引擎层** | Python FastAPI 后端（`server.py` / `storage.py`）+ 前端离线核心引擎（`static/engine.js`），负责 1–20 周计算、冲突检测与 `.ics` 生成 |
| **AI 智能能力层** | 兼容 OpenAI 协议的多模型调用层（`ai_service.py` / `engine.js`），支持文本对话、结构化解析与多模态视觉识图，内置本地中文规则引擎兜底 |
| **原生安卓封装层** | Java 原生壳（`MainActivity` / `LiveNotificationHelper` / `CalendarSyncHelper` / `ReminderReceiver` / `BootReceiver`）与一键自动化打包脚本（`build_apk.py`） |

---

## AI 模型支持

兼容标准 OpenAI `chat/completions` 接口协议，内置以下服务商一键预设（在 App 内「设置 → AI 服务」填入 API Key 保存验证即可生效）：

| 模型服务商 | 默认对话模型 | 默认视觉识图模型 |
| --- | --- | --- |
| DeepSeek | `deepseek-chat` | `deepseek-chat` |
| 通义千问（阿里云百炼） | `qwen-plus` | `qwen-vl-plus` |
| 智谱 GLM | `glm-4-flash` | `glm-4v-flash` |
| Kimi（月之暗面） | `moonshot-v1-8k` | `moonshot-v1-8k-vision-preview` |
| 硅基流动（SiliconFlow） | `Qwen/Qwen2.5-7B-Instruct` | `Qwen/Qwen2.5-VL-72B-Instruct` |
| 自定义 OpenAI 兼容服务 | 自定义 | 自定义 |

---

## 快速开始

### 方式一：本地运行 Web 端（推荐快速体验）

```bash
# 1. 克隆仓库
git clone https://github.com/romarin-star/kexiaozhu-ai-timetable.git
cd kexiaozhu-ai-timetable

# 2. 安装 Python 依赖
pip install -r requirements.txt

# 3. 启动 FastAPI 服务
python server.py
```

启动后在浏览器访问 `http://127.0.0.1:8501`；局域网内手机访问 `http://<电脑局域网IP>:8501` 即可全屏体验移动端界面。

### 方式二：直接安装安卓 APK

下载根目录的 [课小助_v3.9.2.apk](./课小助_v3.9.2.apk) 到 Android 手机安装即可离线独立运行，支持在「设置」中开启通知、精准闹钟与系统日历同步。

### 方式三：自行重新编译 APK（可选）

配置好本地 JDK 17 与 Android SDK Build-Tools 后，直接运行：

```bash
python build_apk.py
```

脚本将自动生成应用图标、同步离线前端资源、编译 Java/DEX 并完成 `zipalign` 与 `apksigner` 签名。

---

## 项目目录结构

```text
kexiaozhu-ai-timetable/
├── server.py                 # FastAPI 后端入口与 REST API 路由
├── ai_service.py             # 服务端大模型/视觉调用与本地中文智能引擎
├── storage.py                # 课程数据读写、冲突检测与 .ics 导出逻辑
├── build_apk.py              # 一键构建独立签名安卓 APK 脚本
├── requirements.txt          # Python 依赖清单
├── static/                   # 移动端单页应用（暖纸极简 UI + 离线核心引擎）
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   ├── engine.js
│   └── manifest.json
├── data/                     # 默认示例课表与配置文件
│   ├── schedule.json
│   └── settings.json
├── android/                  # 原生安卓壳工程源码与图标资源
│   ├── AndroidManifest.xml
│   ├── src/com/classnote/ai/
│   └── res/
├── docs/preview/             # README 界面与架构预览图
├── 课小助_v3.9.2.apk          # 编译好的独立安卓安装包
└── 课小助_演示视频.mp4        # 1080p 配音字幕项目演示视频
```

---

## 后续改进方向

- **教务系统直连同步**：适配主流高校正方 / 强智教务系统的课表导入插件，进一步缩短首次建表流程。
- **天气与通勤感知提醒**：结合实时天气 API（如雨雪降温提醒带伞/加衣）与校园地图步行耗时估算，优化跨楼出发时间建议。
- **云端多端同步与复习计划联动**：引入轻量账号同步与考试周倒计时模块，自动结合空闲时段生成阶段性复习计划。
