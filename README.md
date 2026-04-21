# 上理资助 - 微信公众号 AI 自动回复系统

> 替代原有扣子工作流，接入 DeepSeek 实现更智能的用户对话 + QQ 机器人质量监控

## 🚀 快速开始

### 1. 安装依赖

```bash
# 后端（Python）
pip install -r requirements.txt

# 前端（管理面板，可选）
cd dashboard && npm install && npm run dev
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env` 并填写配置：

```bash
cp .env.example .env
```

**必须修改的配置项：**
- `WECHAT_TOKEN` — 自定义 Token，需与公众号后台一致（默认：`shangli_zizhu_2024`）
- `DEEPSEEK_API_KEY` — DeepSeek API 密钥
- `QQ_GROUP_ID` — QQ 群号（用于机器人通知，可选）

### 3. 启动服务

```bash
python app.py          # 启动后端 (http://localhost:5000)
cd dashboard && npm run dev   # 启动管理面板 (http://localhost:5173)
```

### 4. 公众号后台配置

进入 **微信公众号后台 → 设置与开发 → 基本配置 → 服务器配置**：

| 字段 | 填写内容 |
|------|---------|
| URL | `https://你的域名/wechat` |
| Token | `shangli_zizhu_2024` |
| EncodingAESKey | （留空或自动生成） |
| 消息加解密方式 | 明文模式 |

> ⚠️ 需要域名且支持 HTTPS。推荐使用微信云托管（免费）。

## 📁 项目结构

```
e:\workbuddy\
├── app.py                    # Flask 主入口
├── config.py                 # 配置文件（环境变量管理）
├── requirements.txt          # Python 依赖
├── Dockerfile                # 云托管部署镜像
├── .env.example              # 环境变量模板
│
├── wechat/                   # 微信消息处理模块
│   ├── signature.py          # Token 签名验证 (SHA1)
│   ├── message_parser.py     # XML 消息解析/构建
│   └── reply_builder.py      # 文本回复生成
│
├── services/                 # 核心业务服务
│   ├── ai_service.py         # DeepSeek API 封装（对话+评分）
│   ├── keyword_service.py    # 关键词匹配引擎
│   └── conversation_service.py # 多轮会话管理 (SQLite)
│
├── qq_bot/                   # QQ 通知模块
│   ├── notifier.py           # OneBot 协议封装 + 消息模板
│   └── templates.py          # 通知消息模板
│
├── data/                     # 数据目录
│   ├── bot.db                # SQLite 数据库（自动创建）
│   └── keywords.json         # 关键词规则配置
│
└── dashboard/                # 前端管理面板 (React)
    ├── src/
    │   ├── pages/
    │   │   ├── Dashboard.tsx    # 仪表盘（统计+实时消息流）
    │   │   ├── Keywords.tsx     # 关键词规则管理
    │   │   └── Logs.tsx         # 日志与评分（含图表）
    │   └── components/
    │       └── Sidebar.tsx      # 导航侧边栏
    └── package.json
```

## 🔧 核心功能说明

### AI 对话（DeepSeek）
- System Prompt 已针对"上理资助"场景优化，覆盖奖学金、助学金、贷款、勤工助学等话题
- 支持多轮对话上下文记忆（每用户保留最近 10 轮）
- 评分 Prompt 自动评估每次回复的准确性(0-10)和礼貌度(0-10)

### 关键词回复（优先级高于 AI）
内置 7 条关键词规则：
- `资助 / 助学金 / 补助` → 国家助学金政策介绍
- `奖学金` → 各类奖学金金额与评定时间
- `贷款 / 助学贷款` → 生源地/校园地贷款流程
- `勤工助学` → 岗位信息与工资标准
- `绿色通道` → 新生入学绿色通道政策
- `你好 / 您好` → 欢迎引导语
- `谢谢` → 礼貌结束语

可在管理面板中增删改查。

### QQ 机器人通知
每条用户交互后，异步推送到指定 QQ 群，包含：
- 用户提问 + AI 回复摘要
- 准确性/礼貌度/综合评分
- 低分预警标记（< 5 分）

## 🔌 QQ 机器人接入指南

### 方案一：NapCat（推荐）

1. 下载 [NapCat](https://github.com/NapNeko/NapCatQQ)
2. 用你的 QQ 号登录 NapCat
3. 在 `config/config_onebot11_xxx.json` 中启用 HTTP 服务：

```json
{
  "network": {
    "httpServers": [
      {
        "name": "http",
        "enable": true,
        "host": "0.0.0.0",
        "port": 3000
      }
    ]
  }
}
```

4. 启动 NapCat，确保 `http://localhost:3000/get_login_info` 可访问
5. 在 `.env` 中设置 `QQ_BOT_ENABLED=True` 和 `QQ_GROUP_ID=目标群号`

## ☁️ 部署到微信云托管

1. 将代码推送到 GitHub/Gitee
2. 登录 [微信云托管控制台](https://cloud.weixin.qq.com/)
3. 创建新服务 → 选择「从代码仓库拉取」
4. 设置环境变量（在云托管的环境变量面板中填写所有 .env 内容）
5. 部署完成后获取公网地址，填入公众号服务器配置的 URL

## 📊 API 接口文档

| 接口 | 方法 | 说明 |
|------|------|------|
| `/wechat` | GET/POST | 微信回调（验签 + 消息处理） |
| `/api/stats` | GET | 今日统计数据 |
| `/api/logs?limit=N&low_score=true/false` | GET | 交互日志列表 |
| `/api/keywords` | GET | 关键词规则列表 |
| `/api/keywords/reload` | POST | 热加载关键词配置 |
| `/api/qq/status` | GET | QQ Bot 连接状态 |
| `/api/health` | GET | 健康检查 |

## ⚠️ 注意事项

1. **5 秒超时**：微信公众号要求 5 秒内响应，DeepSeek 调用已设超时保护
2. **SQLite 并发**：已启用 WAL 模式避免锁问题
3. **安全性**：AppSecret 和 API Key 请勿泄露到公开仓库
4. **日志轮转**：建议定期清理 SQLite 中的旧数据

---

*Built with ❤️ for 上海理工大学*
