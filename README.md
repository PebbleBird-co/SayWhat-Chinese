# SayWhat ?

把模糊的职场反馈拆成事实、可能方向、确认缺口，以及一段可以直接使用的回复。

SayWhat ? 是一个轻量的沟通辅助工具。它不会猜测对方的真实心理，而是把原始反馈整理成四个固定部分：

1. **明确要求**：原话中已经清楚表达的请求。
2. **可能方向**：对模糊表达的谨慎解释。
3. **确认缺口**：可能造成返工或误解的信息边界。
4. **建议回复**：范围有限、便于确认的下一步回复。

前端提供一个简单的双栏工作界面，后端使用 FastAPI 和可替换的 OpenAI-compatible LLM Provider。

## 当前状态

- 前端与后端 MVP 已完成。
- 支持完整分析和单独改写回复。
- 支持中文与英文。
- 支持 DeepSeek、千问等 OpenAI-compatible API。
- 自动化测试不调用真实 LLM，也不需要 API Key。
- 当前测试套件共 `98` 项，全部通过。
- Dockerfile 已提供，但本机尚未实际执行 Docker 构建验证。

## 功能

### 输入条件

- 五种说话者身份：上级、客户、产品经理、导师、审稿人。
- 七种任务场景：设计、写作、产品、开发、汇报、研究、其他。
- 三种回复语气：礼貌柔和、直接简洁、专业稳妥。
- 两种回复策略：确认后推进、先问清楚。
- 两种输出语言：中文、英文。
- 最多 `1500` 个输入字符。

### 分析与回复

- 严格区分明确事实和可能解释。
- 每个可能方向包含依据和置信度。
- 固定返回沟通假设免责声明。
- 可以只改写建议回复，不重新运行完整分析。
- 支持复制建议回复。

### 可靠性与安全

- Pydantic 请求与响应校验。
- JSON Schema structured output，服务不支持时自动回退到 `json_object`。
- 模型输出仍必须通过本地 Pydantic parser。
- 对确定性隐藏意图措辞进行谨慎软化。
- 拒绝侮辱、心理诊断、对抗建议和敏感人格推断。
- 检查无依据期限、工作范围扩张和不现实承诺。
- 安全失败后最多重新生成一次。
- 每个请求生成 request ID。
- 结构化日志默认不记录反馈原文、回复全文或 API Key。
- `/analyze` 与 `/reply` 共用进程内 IP 限流。

## 界面

前端采用零依赖 HTML、CSS 和 JavaScript：

- 暖灰页面背景 `#F7F7F4`。
- 暖白输入区域 `#FCFCFA`。
- 深青蓝主色和柔和琥珀色辅助色。
- 桌面端双栏布局，移动端自动切换为上下布局。
- 右上角“连接设置”可配置当前浏览器会话的后端和 LLM。

## 架构

```mermaid
flowchart LR
    UI["SayWhat ? 前端"] -->|REST + request ID| API["FastAPI"]
    API --> VALIDATION["Pydantic 校验"]
    VALIDATION --> SERVICE["Analysis / Reply Service"]
    SERVICE --> PROMPT["角色、语气、策略 Prompt"]
    PROMPT --> PROVIDER["OpenAI-compatible Provider"]
    PROVIDER --> LLM["DeepSeek / 千问 / 其他模型"]
    PROVIDER --> PARSER["JSON Parser"]
    PARSER --> SAFETY["Safety Service"]
    SAFETY --> API
```

请求流程：

```text
浏览器
  -> FastAPI 路由
  -> 输入校验
  -> Prompt 构建
  -> LLM Provider
  -> JSON / Pydantic 解析
  -> 安全后处理
  -> 结构化响应
```

项目没有数据库、用户账户、认证、RAG、向量数据库、对话历史或长期记忆。

## 技术栈

### 后端

- Python 3.12
- FastAPI
- Pydantic 2
- httpx
- Uvicorn
- pydantic-settings / python-dotenv
- pytest

### 前端

- HTML
- CSS
- 原生 JavaScript
- Python `http.server` 作为本地静态服务器

前端不需要 Node.js、npm 或构建步骤。

## 项目结构

```text
SayWhat/
├── backend/
│   ├── app/
│   │   ├── api/                 # health、analyze、reply 路由
│   │   ├── core/                # 日志、request ID、限流、异常处理
│   │   ├── llm/                 # Provider、HTTP client、结构化解析
│   │   ├── models/              # 请求、响应、枚举
│   │   ├── prompts/             # 分析与回复 Prompt
│   │   ├── services/            # 分析、回复、安全服务
│   │   ├── config.py
│   │   └── main.py
│   ├── tests/
│   │   └── fixtures/            # 25 个 golden cases
│   ├── .env.example
│   ├── Dockerfile
│   ├── requirements.txt
│   └── README.md
├── frontend/
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   └── README.md
├── plan(1).md
└── README.md
```

## 快速开始

### 1. 准备 Python 环境

使用已有 Conda 环境：

```powershell
conda activate Silvia
cd backend
pip install -r requirements.txt
```

也可以创建普通虚拟环境：

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. 启动后端

开发环境允许先不配置 LLM，因此可以直接启动，再通过网页填写会话级 API 配置：

```powershell
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

后端地址：

- API：<http://localhost:8000>
- 健康检查：<http://localhost:8000/api/v1/health>
- OpenAPI：<http://localhost:8000/docs>

### 3. 启动前端

打开第二个终端：

```powershell
python -m http.server 5173 --directory frontend
```

访问：<http://localhost:5173>

不要使用 `127.0.0.1:5173` 代替 `localhost:5173`，除非同时把该来源加入后端 `ALLOWED_ORIGINS`。

### 4. 配置模型

有两种方式。

#### 方式 A：网页当前会话

适合本地试用：

1. 打开右上角“连接设置”。
2. 填写 API 使用网址、模型和 API Key。
3. 点击“用于本次会话”。

API Key 只保存在当前标签页的 `sessionStorage` 中：

- 不写入仓库文件。
- 不被后端持久化。
- 不进入后端日志。
- 每次请求临时发送给本机后端。
- 关闭标签页后自动清除。

#### 方式 B：后端 `.env`

适合固定本地环境或部署：

```powershell
Copy-Item backend\.env.example backend\.env
```

然后填写：

```env
APP_ENV=development
LLM_API_KEY=
LLM_BASE_URL=
LLM_MODEL=
```

不要提交 `.env`。生产环境要求 `LLM_API_KEY`、`LLM_BASE_URL` 和 `LLM_MODEL` 全部存在，否则后端会拒绝启动。

## Provider 示例

### DeepSeek

当前默认网页配置：

```text
API 使用网址：https://api.deepseek.com
模型：deepseek-v4-flash
```

模型名称可能随账户和时间变化，可以用官方模型列表确认：

```http
GET https://api.deepseek.com/models
Authorization: Bearer YOUR_API_KEY
```

SayWhat ? 会优先请求 `json_schema`。DeepSeek 当前不支持该格式时，后端会自动回退一次到 `json_object`，之后仍执行严格的 Pydantic 校验。

### 千问 / DashScope

```text
API 使用网址：https://dashscope.aliyuncs.com/compatible-mode/v1
模型：qwen-plus
```

API Key、Base URL 和模型必须属于同一个 Provider。不能把 DeepSeek Key 与千问 URL 或 `qwen-plus` 混用。

### 其他 OpenAI-compatible 服务

远程 API 使用网址必须是 HTTPS。本机模型服务可以使用：

```text
http://localhost:PORT/v1
http://127.0.0.1:PORT/v1
```

## API

| 方法 | 路径 | 用途 | 是否调用 LLM |
|---|---|---|---|
| `GET` | `/api/v1/health` | 健康检查 | 否 |
| `POST` | `/api/v1/analyze` | 完整分析 | 是 |
| `POST` | `/api/v1/reply` | 仅重新生成回复 | 是 |

### 完整分析

```http
POST /api/v1/analyze
Content-Type: application/json
```

```json
{
  "feedback": "这个页面感觉还不太对，再高级一点，明天让我看到效果。",
  "speaker_role": "boss",
  "task_context": "design",
  "reply_tone": "professional",
  "reply_strategy": "confirm_and_execute",
  "language": "zh-CN"
}
```

响应结构：

```json
{
  "explicit_requests": ["页面需要继续修改。"],
  "possible_directions": [
    {
      "direction": "页面的视觉层级可能还不够清晰。",
      "basis": "“更高级”缺少具体判断标准。",
      "confidence": "medium"
    }
  ],
  "confirmation_gaps": ["明天需要完整稿还是方向稿。"],
  "recommended_reply": "收到。我明天先提供一版视觉方向稿，页面结构暂时保持不变。您看这个范围是否合适？",
  "reply_strategy": "confirm_and_execute",
  "assumptions_notice": "以下内容是基于原始反馈生成的沟通假设，不代表说话者的真实意图。",
  "meta": {
    "request_id": "uuid",
    "model": "configured-model",
    "language": "zh-CN",
    "processing_ms": 500
  }
}
```

### 单独改写回复

```http
POST /api/v1/reply
Content-Type: application/json
```

```json
{
  "feedback": "这个页面感觉还不太对，再高级一点。",
  "explicit_requests": ["页面需要继续修改。"],
  "possible_directions": ["页面的视觉层级可能还不够清晰。"],
  "confirmation_gaps": ["需要修改哪个区域。"],
  "speaker_role": "boss",
  "task_context": "design",
  "reply_tone": "polite",
  "reply_strategy": "clarify_first",
  "language": "zh-CN"
}
```

该接口只生成新的 `recommended_reply`，不会重新分析反馈。

### 会话级 Provider Headers

前端在配置会话级 API 时发送：

```http
X-LLM-API-Key: ...
X-LLM-Base-URL: https://provider.example/v1
X-LLM-Model: model-name
```

三项必须同时提供。后端只为当前请求创建 Provider，不保存这些值。

### 错误格式

```json
{
  "error": {
    "code": "INVALID_INPUT",
    "message": "Input should be a valid speaker role.",
    "request_id": "uuid"
  }
}
```

常见错误代码：

| HTTP | Code | 含义 |
|---:|---|---|
| `422` | `INVALID_INPUT` | 输入或临时 Provider 配置无效 |
| `429` | `RATE_LIMITED` | 请求过于频繁 |
| `502` | `INVALID_LLM_RESPONSE` | 模型返回无法验证的结构 |
| `502` | `SAFETY_VALIDATION_FAILED` | 两次输出均未通过安全检查 |
| `503` | `LLM_TIMEOUT` | Provider 超时 |
| `503` | `LLM_UNAVAILABLE` | Provider、模型、Key 或网络不可用 |
| `500` | `INTERNAL_ERROR` | 未预期的内部错误 |

每个响应包含 `X-Request-ID`。限流响应还包含 `Retry-After`。

## 配置项

完整示例见 [`backend/.env.example`](backend/.env.example)。

| 环境变量 | 默认值 | 说明 |
|---|---:|---|
| `APP_ENV` | `development` | `development`、`test`、`production` |
| `APP_HOST` | `0.0.0.0` | 文档化监听地址 |
| `APP_PORT` | `8000` | 文档化端口 |
| `APP_LOG_LEVEL` | `INFO` | 日志级别 |
| `LLM_API_KEY` | 空 | Provider Key |
| `LLM_BASE_URL` | 空 | OpenAI-compatible Base URL |
| `LLM_MODEL` | 空 | 模型名 |
| `LLM_TIMEOUT_SECONDS` | `30` | LLM 请求超时 |
| `LLM_MAX_RETRIES` | `2` | 瞬时错误最大重试次数 |
| `MAX_INPUT_CHARS` | `1500` | 反馈最大字符数 |
| `RATE_LIMIT_REQUESTS` | `20` | 限流窗口内请求数 |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | 限流窗口秒数 |
| `ALLOWED_ORIGINS` | 本地 3000、5173 | 逗号分隔的 CORS 来源 |

启用凭据时不允许通配符 CORS 来源。

## 测试

所有自动化测试使用 Fake Provider 或 `httpx.MockTransport`，不会访问真实 LLM。

```powershell
cd backend
python -m compileall app tests
python -m pytest
```

覆盖范围包括：

- 配置与启动校验。
- 枚举、输入清洗和长度校验。
- 健康检查与 OpenAPI。
- 中英文分析。
- 回复重生成及 tone / strategy 切换。
- JSON parser、额外字段移除和 schema 错误。
- JSON Schema 到 `json_object` 的 Provider 兼容回退。
- 超时、瞬时重试与不可用错误。
- 确定性措辞软化和安全拒绝。
- 25 个五角色均衡 golden cases。
- IP 限流和 `Retry-After`。
- request ID、日志、CORS 和统一错误格式。

## Docker

安装 Docker 后，在项目根目录执行：

```powershell
docker build -t saywhat-backend ./backend
docker run --env-file ./backend/.env -p 8000:8000 saywhat-backend
```

镜像：

- 基于 `python:3.12-slim`。
- 使用非 root 用户运行。
- 不复制测试、`.env` 或缓存。
- 通过 Uvicorn 暴露 `8000` 端口。

本地 Python 开发不依赖 Docker。

## 安全说明

SayWhat ? 生成的是沟通假设和执行建议，不判断说话者的真实意图、心理状态或人格。重要决策应直接向说话者确认。

请同时遵守以下密钥安全规则：

- 不要把 API Key 写进源码、README、截图或聊天记录。
- 已经公开过的 Key 应立即撤销并重新生成。
- 不要提交 `.env`。
- 生产环境优先使用后端环境变量或密钥管理服务。
- 网页会话级 Key 只适合可信本机上的开发与试用。

## 常见问题

### 页面显示“后端未连接”

确认后端正在运行：

```powershell
Invoke-RestMethod http://localhost:8000/api/v1/health
```

正常响应：

```json
{"status":"ok","service":"clarify-feedback-backend"}
```

### 页面显示“LLM provider is unavailable”

依次检查：

1. API Key 是否有效、是否已经撤销或过期。
2. API Key、Base URL 和模型是否属于同一个 Provider。
3. 模型名是否在当前账户的 `/models` 列表中。
4. 后端进程是否有外网访问权限。
5. Provider 是否使用 OpenAI-compatible `/chat/completions`。
6. Base URL 是否多写或少写了 `/v1`。

DeepSeek 示例应使用类似：

```text
https://api.deepseek.com
deepseek-v4-flash
```

不能使用 DeepSeek Key 搭配：

```text
https://dashscope.aliyuncs.com/compatible-mode/v1
qwen-plus
```

### 为什么开发环境可以无 Key 启动？

这样前端可以先连接本机后端，再通过“连接设置”提供当前会话的 Provider 配置。没有 `.env` 配置且请求也没有临时 headers 时，分析接口返回 `503`。

生产环境仍要求环境级 LLM 配置完整。

### 限流为什么重启后会清空？

当前 MVP 使用每进程内存限流。多 worker 或多实例不会共享额度，进程重启后计数清空。项目没有引入 Redis。

### Docker 是必须的吗？

不是。本地开发可以直接使用 Conda 或 Python 虚拟环境。Docker 主要用于一致的部署环境。

## 当前限制

- 没有用户账户、登录和权限系统。
- 没有数据库和历史记录。
- 没有文件上传、文档解析、RAG 或向量数据库。
- 没有流式输出。
- 限流只在单个进程内有效。
- 只明确支持中文和英文。
- 模型质量、速度和成本取决于外部 Provider。
- 发布前的 50 条人工质量评估尚未执行。
- Docker 镜像尚未在当前机器实际构建验证。

## 实现说明

- 根目录原计划文件实际名为 `plan(1).md`，实现依据该文件完成。
- 模型输出单项超过 `1000` 字符时视为异常过长。
- development 允许通过请求 headers 临时配置 Provider；production 保留严格启动校验。
- golden cases 是固定结构测试，不要求模型逐字匹配。
- 仓库当前没有 Git 元数据，开发过程中没有提交或推送代码。
#   S a y W h a t -  
 