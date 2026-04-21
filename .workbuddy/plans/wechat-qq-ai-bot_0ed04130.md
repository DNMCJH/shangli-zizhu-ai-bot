---
name: wechat-qq-ai-bot
overview: 搭建微信公众号"上理资助" AI 自动回复系统，对接 DeepSeek 实现多轮对话 + 关键词回复，同时通过 NapCat QQ 机器人将每条对话推送到 QQ 群并附带 AI 质量评分，低分时提醒人工介入。
design:
  architecture:
    framework: react
    component: shadcn
  fontSystem:
    fontFamily: PingFang SC, -apple-system, BlinkMacSystemFont
    heading:
      size: 24px
      weight: 600
    subheading:
      size: 16px
      weight: 500
    body:
      size: 14px
      weight: 400
  colorSystem:
    primary:
      - "#2563EB"
      - "#3B82F6"
      - "#60A5FA"
    background:
      - "#F8FAFC"
      - "#FFFFFF"
      - "#F1F5F9"
    text:
      - "#1E293B"
      - "#475569"
      - "#94A3B8"
    functional:
      - "#10B981"
      - "#EF4444"
      - "#F59E0B"
      - "#06B6D4"
todos:
  - id: project-init
    content: 初始化项目骨架：创建目录结构、requirements.txt、Dockerfile、config.py 配置管理
    status: completed
  - id: wechat-core
    content: 实现微信核心模块：签名验证、XML 消息解析与响应构建、Flask 回调路由
    status: completed
    dependencies:
      - project-init
  - id: ai-integration
    content: 接入 DeepSeek API：封装对话服务和评分服务，使用[skill:提示词工程专家]设计 prompt 模板
    status: completed
    dependencies:
      - project-init
  - id: conversation-keyword
    content: 实现会话管理（SQLite 多轮上下文）+ 关键词匹配引擎（JSON 规则配置）
    status: completed
    dependencies:
      - ai-integration
  - id: qq-bot-notifier
    content: 实现 QQ 机器人通知模块：OneBot 协议封装、消息模板、群通知发送、评分+预警逻辑
    status: completed
    dependencies:
      - ai-integration
  - id: admin-dashboard
    content: 使用[skill:Impeccable]构建管理面板 UI：仪表盘、关键词管理、日志评分三个页面
    status: completed
    dependencies:
      - wechat-core
      - ai-integration
  - id: integration-test
    content: 端到端联调：模拟微信回调全链路测试、QQ 通知验证、部署文档编写
    status: completed
    dependencies:
      - qq-bot-notifier
      - admin-dashboard
---

## 产品概述

为微信公众号"上理资助"搭建 AI 智能自动回复系统，替代原有的扣子工作流方案，接入 DeepSeek 实现更智能的用户对话。同时通过 QQ 机器人将每次交互通知到工作人员 QQ 群，并由 DeepSeek 对 AI 回复质量进行自动评分。

## 核心功能

- **微信消息接收与解析**：接收公众号用户文本消息，完成 Token 签名校验和 XML 消息体解析
- **DeepSeek AI 对话**：调用 DeepSeek API 生成回复，支持多轮对话上下文记忆（按用户 ID 维护会话）
- **关键词触发回复**：匹配预置关键词（如"资助"、"奖学金"等）时返回固定说明文案，优先级高于 AI 回复
- **被动回复消息**：在微信要求的 5 秒内返回文本回复（被动回复模式）
- **QQ 群通知机器人**：基于 OneBot 协议的 QQ 机器人，每次用户交互后向指定 QQ 群推送完整消息记录
- **AI 质量评分**：DeepSeek 对每次回复进行准确性和礼貌度双维度评分（0-10分），附带评分理由
- **低分预警机制**：当综合评分低于阈值（如 5 分）时，在 QQ 通知中标记"建议人工介入"

## Tech Stack

- **后端框架**：Python 3.11+ / Flask — 轻量、易部署、生态成熟
- **AI 接口**：DeepSeek API (Chat Completions) — 对话 + 评分复用同一个 API
- **数据库**：SQLite — 存储多轮对话历史、关键词规则配置、交互日志；零运维成本
- **QQ 机器人协议**：OneBot v11（通过 NapCat 或 LLOneBot 实现）— 开源免费
- **部署平台**：**微信云托管**（推荐）或 Railway — 免费额度、无需自备服务器、公网可达
- **消息格式**：XML（微信公众号标准格式）

## 技术架构

### 整体架构

```
微信公众号用户
    │
    ▼ (POST XML)
┌─────────────────────────────────────┐
│         Flask 后端服务               │
│  ┌──────────┐  ┌──────────────┐   │
│  │ 微信接口层 │→ │  消息路由器    │   │
│  │(签名验证) │  │(文本/事件/位置)│   │
│  └──────────┘  └──────┬───────┘   │
│                        │           │
│         ┌──────────────┼────────┐  │
│         ▼              ▼        ▼  │
│  ┌──────────┐  ┌──────────┐ ┌────┐│
│  │ 关键词匹配 │  │ AI 对话  │ │评分││
│  │ (固定回复) │  │(DeepSeek)│ │模块││
│  └──────────┘  └────┬─────┘ └┬───┘│
│                      │        │    │
│                      ▼        ▼    │
│              ┌──────────────┐     │
│              │  会话管理      │     │
│              │ (SQLite)     │     │
│              └──────┬───────┘     │
└─────────────────────┼─────────────┘
                      │ (异步通知)
                      ▼
             ┌────────────────┐
             │   QQ Bot       │
             │ (OneBot 协议)  │
             │ → 发送到指定群  │
             └────────────────┘
```

### 核心数据流

1. **微信回调**：GET 验签（Token）→ POST 接收 XML → 解析消息类型
2. **处理链路**：提取用户 OpenID + 消息内容 → 关键词匹配（命中则直接回复）→ 未命中则调 DeepSeek（携带历史上下文）→ 构造 XML 响应
3. **异步通知链路**（不阻塞微信响应）：保存交互记录到 SQLite → 调 DeepSeek 评分 → 组装通知消息 → 通过 OneBot HTTP API 发送 QQ 群消息

### 关键技术决策

| 决策点 | 选择 | 理由 |
| --- | --- | --- |
| 框架 | Flask | 最轻量，云托管部署包小 |
| QQ 方案 | NapCat + OneBot | 免费开源，社区活跃，支持群消息发送 |
| 部署 | 微信云托管 | 免费额度、原生集成、免域名备案 |
| 数据库 | SQLite | 单实例足够，零维护 |
| 评分方式 | 复用 DeepSeek API | 不引入额外成本，prompt 工程实现 |


### 性能与可靠性考虑

- **5 秒超时控制**：DeepSeek 调用设 4 秒超时，超时则回退为兜底回复
- **QQ 通知异步化**：使用后台线程执行，不影响微信响应时效
- **会话上下文窗口限制**：每用户最多保留最近 10 轮对话（20 条消息），超出截断
- **SQLite 写入锁**：使用 WAL 模式避免并发写入冲突

## 目录结构

```
e:\workbuddy\
├── app.py                          # [NEW] Flask 主入口，微信回调路由、服务启动
├── config.py                       # [NEW] 配置管理（AppID/AppSecret/Token/DeepSeek Key/QQ 配置等）
├── requirements.txt                # [NEW] Python 依赖清单
├── Dockerfile                      # [NEW] 云托管部署镜像构建文件
├── wechat/
│   ├── __init__.py                 # [NEW]
│   ├── signature.py                # [NEW] 微信 Token 签名验证（SHA1 校验逻辑）
│   ├── message_parser.py           # [NEW] XML 消息体解析（接收/构造响应 XML）
│   └── reply_builder.py            # [NEW] 文本回复 XML 构建（含转义处理）
├── services/
│   ├── __init__.py                 # [NEW]
│   ├── ai_service.py               # [NEW] DeepSeek API 封装（对话 + 评分双功能）
│   ├── keyword_service.py          # [NEW] 关键词匹配引擎（加载配置、模糊/精确匹配）
│   └── conversation_service.py     # [NEW] 多轮会话管理（SQLite CRUD、上下文组装、轮次限制）
├── qq_bot/
│   ├── __init__.py                 # [NEW]
│   ├── notifier.py                 # [NEW] QQ 群通知核心（OneBot HTTP API 调用、消息模板渲染）
│   └── templates.py                # [NEW] 通知消息模板（普通通知、带评分通知、人工介入预警）
├── models/
│   ├── __init__.py                 # [NEW]
│   └── schemas.py                  # [NEW] 数据模型定义（Message、Conversation、ScoreRecord）
├── data/
│   └── keywords.json               # [NEW] 关键词回复规则配置文件（可热更新）
├── db/
│   ├── __init__.py                 # [NEW]
│   ├── init_db.py                  # [NEW] SQLite 建表脚本（conversations、message_logs、scores 三张表）
│   └── migrations/                 # [NEW] 数据库迁移目录
└── tests/
    ├── test_signature.py           # [NEW] 签名验证单元测试
    ├── test_ai_service.py          # [NEW] AI 服务测试（mock API）
    └── test_keyword.py             # [NEW] 关键词匹配测试
```

## Implementation Notes

- **config.py 使用环境变量优先 + .env 文件降级的双重策略**，敏感信息绝不硬编码
- **微信云托管端口必须监听 80**（Dockerfile 中 EXPOSE 80），Flask host 设为 `0.0.0.0`
- **DeepSeek API base_url 为 `https://api.deepseek.com`**，model 用 `deepseek-chat`
- **NapCat 的 OneBot HTTP 地址默认 `http://localhost:3000`**，部署后需改为实际地址（如果 NapCat 和 Flask 不在同一容器，需用公网 URL）
- **关键词配置 JSON 支持通配符**（如 `"*资助*" : "关于资助..."`）和精确匹配两种模式
- **评分 prompt 采用结构化输出**：要求 DeepSeek 返回 JSON 格式 `{accuracy: int, politeness: int, reason: string}`
- **日志统一使用 Python logging 模块**，级别 INFO 以上输出到 stdout（云托管日志采集）

本项目核心是后端 API 服务，不需要传统前端页面。但为了运营人员能够方便地管理和监控整个系统，需要设计一个轻量级的管理面板 Web UI，主要包含以下内容：

**页面规划（共 3 个页面）：**

### 页面 1：仪表盘 Dashboard（首页）

- **顶部统计卡片区**：今日消息总数、AI 回复数、平均评分、低分预警次数（四个指标卡片，带趋势箭头）
- **实时消息流**：最近 20 条用户交互的时间线展示（用户问题 + AI 回复 + 评分标签），自动刷新
- **快速操作栏**：一键查看低分回复列表、导出今日日志

### 页面 2：关键词规则管理

- **规则列表**：表格展示所有关键词规则（关键词、回复内容、匹配模式、状态、最后更新时间）
- **新增/编辑规则**：弹窗表单，支持选择精确匹配或模糊匹配，富文本编辑回复内容
- **批量操作**：启用/禁用、删除选中规则，导入/导出 JSON 配置
- **搜索过滤**：按关键词搜索，按状态筛选

### 页面 3：交互日志与评分

- **日志表格**：时间、用户（脱敏）、原始消息、AI 回复摘要、准确性评分、礼貌度评分、综合分、是否触发预警
- **筛选器**：时间范围选择、评分区间筛选、是否仅看低分记录
- **详情展开**：点击行展开查看完整对话上下文和评分理由
- **统计图表**：近 7 天评分趋势折线图（accuracy/politeness 双线）

**整体风格定位**：面向校园运营人员的后台管理系统界面，专业但不冰冷，清晰的信息层级，高效的操作效率。采用深色侧边栏 + 浅色主内容区的经典后台布局。

## Agent Extensions

### Skill: neodata-financial-search

- **用途**：本项目中不涉及金融数据查询，此 skill 不直接用于核心开发流程
- **预期结果**：无（保留但不在本次任务中使用）

### Skill: 提示词工程专家

- **用途**：设计和优化 DeepSeek 对话 system prompt 以及评分 prompt，确保 AI 回复质量和评分准确性
- **预期产出**：

1. 公众号 AI 助手的 system prompt（角色设定、知识边界、语气规范、安全约束）
2. 评分 prompt 模板（引导 DeepSeek 输出结构化评分 JSON，含 accuracy/politeness/reason 三个字段）

### SubAgent: code-explorer

- **用途**：在实现过程中探索代码库依赖关系，确保模块间引用正确
- **预期结果**：验证 import 链路、检查循环依赖、确认模块完整性