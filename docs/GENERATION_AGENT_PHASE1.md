# Generation Agent + ComfyUI Provider Phase 1

> 本文档用于持续记录 Phase 1 的计划、进度、风险、验证结果和下一步动作。每完成一个阶段都需要更新一次。

## 目标

建立最小可用的图像生成链路：

```text
Prompt Design Agent
  -> READY_FOR_GENERATION
  -> Generation Agent
  -> ComfyUI Provider
  -> 返回 generation_id / 状态 / 图片路径或错误信息
```

本阶段只做“确认后的 Prompt 发起生成请求”的工程闭环，不做质量评分、自动重试、图片精修或图库管理。

## 当前状态

| 项目 | 状态 | 说明 |
| --- | --- | --- |
| Phase 1 跟踪文档 | DONE | 已建立本文档，后续每步同步更新 |
| Generation schema | DONE | 已定义请求、结果、状态、图片输出结构 |
| ComfyUI Provider | DONE | 已实现 ComfyUI API 客户端与 mock/fallback |
| Provider Registry | DONE | 已提供 provider 选择与默认 comfyui |
| Generation Agent | DONE | 已实现 READY_FOR_GENERATION 校验与 provider 调用 |
| FastAPI 路由 | DONE | 已新增 `/api/generation/create` 与 `/api/generation/{generation_id}` |
| 前端触发入口 | DONE | Prompt 确认后显示“发送到生成”按钮并展示生成结果 |
| 测试 | DONE | 已覆盖状态校验、provider 调用、API 和 mock 生成 |

## 任务计划

### Step 0：建立进度跟踪

- 状态：DONE
- 输出：`docs/GENERATION_AGENT_PHASE1.md`
- 验收：文档包含目标、步骤、完成项、进行中项、风险和验收标准

### Step 1：定义数据结构

- 状态：DONE
- 计划文件：
  - `core/models/generation_schema.py`
- 内容：
  - `GenerationStatus`
  - `GenerationRequest`
  - `GenerationResult`
  - `GeneratedImage`
  - `ComfyUISettings`
- 关键约束：
  - 只有 `READY_FOR_GENERATION` 的 Prompt 才允许进入生成
  - 请求必须能追踪 `session_id`、`prompt_version_id`、`provider`
  - 返回必须包含可追踪的 `generation_id`

### Step 2：实现 ComfyUI Provider

- 状态：DONE
- 计划文件：
  - `core/providers/comfyui_provider.py`
  - `core/providers/provider_registry.py`
- 内容：
  - 封装 ComfyUI HTTP 调用
  - 支持配置 `COMFYUI_BASE_URL`
  - 支持超时和连接失败错误
  - 暂时允许 mock 模式，保证没有 ComfyUI 时也能跑通测试

### Step 3：实现 Generation Agent

- 状态：DONE
- 计划文件：
  - `core/agents/generation_agent.py`
- 内容：
  - 接收已确认 Prompt 版本或完整生成请求
  - 校验 Prompt 状态
  - 组装 provider payload
  - 调用 ComfyUI Provider
  - 返回结构化生成结果

### Step 4：新增 API 路由

- 状态：DONE
- 计划文件：
  - `core/api/generation.py`
  - `main.py`
- 内容：
  - `POST /api/generation/create`
  - 可选：`GET /api/generation/{generation_id}`
- 关键约束：
  - 接口不得绕过 Prompt Design Agent 的确认状态

### Step 5：前端接入

- 状态：DONE
- 计划文件：
  - `main.py`
- 内容：
  - 当 Prompt 状态为 `READY_FOR_GENERATION` 后显示“发送到生成”按钮
  - 展示生成状态、provider、图片路径或错误信息

### Step 6：验证

- 状态：DONE
- 计划命令：
  - `python -m py_compile ...`
  - `python -m pytest -q`
  - 本地 API 冒烟测试
  - 浏览器验证确认按钮和生成状态显示

## 已完成

- 2026-05-08：建立 Phase 1 跟踪文档。
- 2026-05-08：完成 Generation schema。
- 2026-05-08：完成 ComfyUI Provider 与 Provider Registry。
- 2026-05-08：完成 Generation Agent。
- 2026-05-08：完成 `/api/generation/create` 与 `/api/generation/{generation_id}`。
- 2026-05-08：完成前端“发送到生成”入口。
- 2026-05-08：完成自动化测试，`python -m pytest -q` 结果为 `21 passed`。
- 2026-05-08：完成风险修复，自动化测试更新为 `26 passed`。

## 正在进行

- 修复前端长时间 ComfyUI 任务结果不同步问题。当前定位：后端 `GET /api/generation/{generation_id}` 已能从 `/history/{prompt_id}` 回填图片，但前端轮询约 3 分 45 秒后停止；当 ComfyUI 任务运行 30 分钟以上时，页面会停留在旧的 `GENERATING` 状态。

## 风险与处理

| 风险 | 影响 | 当前处理 |
| --- | --- | --- |
| 本地没有运行 ComfyUI | 真实生图无法完成 | 已缓解：`/api/generation/providers/status` 可显示 `mock`、`disabled`、`connected` 或 `unavailable`，避免状态不可见 |
| ComfyUI workflow 格式未确定 | 无法直接提交真实 workflow | 已缓解：支持 `COMFYUI_WORKFLOW_PATH` 加载 workflow JSON，并用 `{{prompt}}`、`{{negative_prompt}}`、`{{width}}`、`{{height}}`、`{{count}}` 注入生成参数 |
| Prompt 版本只存在内存中 | 服务重启后无法按版本生成 | 已缓解：`PromptDesignAgent` 支持 `history_path`，API 默认写入 `.prompt_design_history.json`，重启后可恢复版本 |
| 前端流程误绕过确认 | 破坏 Prompt-First 原则 | Generation Agent 强制校验 `READY_FOR_GENERATION` |
| 图片路径和文件管理未设计 | 生成结果不可追踪 | 已缓解：`GenerationAgent` 支持 `history_path`，API 默认写入 `.generation_history.json`，并支持按 session 查询生成记录 |
| z-image workflow 依赖模型文件 | 缺少模型会导致真实 ComfyUI 执行失败 | 已缓解：provider status 的 `metadata.workflow_models` 会列出 workflow 引用的模型文件名，便于真实出图前检查 |

## 验证记录

- 2026-05-08：修复 provider status 500：`refresh()` 插入时导致 `health()` 的真实连接分支不可达，已将 `/system_stats` 检查逻辑恢复到 `health()` 内。
- 2026-05-08：修复 provider status 500 后运行 `python -m py_compile core\providers\comfyui_provider.py core\agents\generation_agent.py core\api\generation.py main.py tests\test_generation_agent.py` 和 `python -m pytest -q`，结果为 `31 passed in 0.94s`。
- 2026-05-08：修复“图片：暂无”问题：ComfyUI Provider 新增 `/history/{prompt_id}` 刷新逻辑，Generation GET 接口自动刷新 `GENERATING` 结果，前端新增轮询并显示图片 URL/预览图。
- 2026-05-08：新增回归测试 `test_generation_refreshes_generating_result_to_completed`、`test_generation_api_get_refreshes_generating_result`、`test_comfyui_history_entry_extracts_image_urls`。
- 2026-05-08：修复图片回填后运行 `python -m py_compile core\providers\comfyui_provider.py core\agents\generation_agent.py core\api\generation.py main.py tests\test_generation_agent.py` 和 `python -m pytest -q`，结果为 `31 passed in 0.92s`。
- 2026-05-08：用户反馈真实提交后页面显示 `GENERATING` 且“图片：暂无”。定位原因：当前 Provider 只提交 workflow，未实现 ComfyUI history 轮询与图片 URL 回填。
- 2026-05-08：重启本地 FastAPI 并切换到真实 ComfyUI 模式，`/api/generation/providers/status` 返回 `status=connected`、`enabled=true`、`mock=false`、`base_url=http://172.16.10.111:8188`。
- 2026-05-08：切换到真实 ComfyUI 地址后重新运行 `python -m pytest -q`，结果为 `28 passed in 0.93s`。
- 2026-05-08：连通性验证通过：`GET http://172.16.10.111:8188/system_stats` 返回 ComfyUI `0.11.1`，`Test-NetConnection 172.16.10.111 -Port 8188` 返回 `TcpTestSucceeded=True`。
- 2026-05-08：更新 `.env.example`，将 `COMFYUI_BASE_URL` 示例改为 `http://172.16.10.111:8188`。
- 2026-05-08：用户更正远程 ComfyUI 地址为 `http://172.16.10.111:8188`，开始更新配置并测试连通性。
- 2026-05-08：重启本地 FastAPI，设置 `COMFYUI_BASE_URL=http://172.31.176.1:8188`、`COMFYUI_MOCK=true`、`COMFYUI_WORKFLOW_PATH=docs/comfyui_z_image_workflow.json`。`/api/generation/providers/status` 已显示新的远程 base URL 与 workflow 依赖信息。
- 2026-05-08：远程 ComfyUI 地址切换后重新运行 `python -m pytest -q`，结果为 `28 passed in 0.95s`。
- 2026-05-08：更新 `.env.example`，将 `COMFYUI_BASE_URL` 示例改为 `http://172.31.176.1:8188`。
- 2026-05-08：从当前机器测试 `http://172.31.176.1:8188/system_stats` 失败，`Test-NetConnection 172.31.176.1 -Port 8188` 返回 `TcpTestSucceeded=False`。当前判断：远程 ComfyUI 未监听局域网地址、端口未开放、防火墙阻止，或 IP 地址不正确。
- 2026-05-08：根据用户说明，开始将 ComfyUI Provider 连接地址从本机 `http://127.0.0.1:8188` 切换到局域网地址 `http://172.31.176.1:8188`。
- 2026-05-08：新增 provider workflow 依赖提取，`/api/generation/providers/status` 的 metadata 会返回 `workflow_path` 和 `workflow_models`。
- 2026-05-08：扩展 provider status metadata，新增 `workflow_node_classes`，用于检查 ComfyUI 是否具备 workflow 需要的节点类型。
- 2026-05-08：收窄 `workflow_models` 提取规则，只记录 `clip_name`、`vae_name`、`unet_name` 等真实模型文件字段，避免把 `sampler_name` 误报为模型依赖。
- 2026-05-08：新增回归测试 `test_comfyui_provider_status_reports_workflow_model_dependencies`，覆盖 z-image workflow 模型依赖提取。
- 2026-05-08：发现 z-image workflow 外部依赖风险：需要 `qwen_3_4b.safetensors`、`ae.safetensors`、`z_image_turbo_bf16.safetensors` 以及对应 ComfyUI 节点能力；开始将模型依赖暴露到 provider status。
- 2026-05-08：新增回归测试 `test_z_image_workflow_template_injects_generation_values`，覆盖 z-image workflow 的正向提示词、负向提示词、宽高和批量注入。
- 2026-05-08：更新 `.env.example`，将 `COMFYUI_WORKFLOW_PATH` 示例指向 `docs/comfyui_z_image_workflow.json`。
- 2026-05-08：新增项目内真实 workflow 模板 `docs/comfyui_z_image_workflow.json`，将节点 `67.inputs.text`、`71.inputs.text`、`68.inputs.width`、`68.inputs.height`、`68.inputs.batch_size` 改为可注入占位符。
- 2026-05-08：读取用户提供的 `image_z_image.json`，确认其为 z-image / ComfyUI API workflow，关键节点为 `CLIPTextEncode(67/71)`、`EmptySD3LatentImage(68)`、`KSampler(69)`、`SaveImage(9)`。
- 2026-05-08：新增 `.gitignore`，避免 `.prompt_design_memory.json`、`.prompt_design_history.json`、`.generation_history.json`、`.env` 和本地缓存目录被误提交。
- 2026-05-08：修复生成结果不可追踪风险，新增 `GenerationAgent(history_path=...)`、`.generation_history.json` 和 `/api/generation/sessions/{session_id}/results`。
- 2026-05-08：修复 ComfyUI 运行状态不可见风险，新增 `ProviderHealth`、`GenerationAgent.provider_health()` 和 `/api/generation/providers/status`。
- 2026-05-08：修复 ComfyUI workflow 格式未确定风险，新增 `COMFYUI_WORKFLOW_PATH`、workflow 占位符注入与示例文件 `docs/comfyui_workflow_template.example.json`。
- 2026-05-08：修复 Prompt 版本仅内存保存风险，新增 `PromptDesignAgent(history_path=...)` 与回归测试 `test_prompt_history_persists_for_generation_after_agent_restart`。
- 2026-05-08：`python -m py_compile core\models\generation_schema.py core\providers\comfyui_provider.py core\providers\provider_registry.py core\agents\generation_agent.py core\api\generation.py main.py tests\test_generation_agent.py tests\test_prompt_design_agent.py` 通过。
- 2026-05-08：`python -m pytest -q` 通过，结果为 `21 passed in 0.91s`。
- 2026-05-08：风险修复后重新运行 `python -m py_compile core\config.py core\models\generation_schema.py core\providers\comfyui_provider.py core\providers\provider_registry.py core\agents\prompt_design_agent.py core\agents\generation_agent.py core\api\prompt_design.py core\api\generation.py main.py tests\test_generation_agent.py tests\test_prompt_design_agent.py`，通过。
- 2026-05-08：风险修复后重新运行 `python -m pytest -q`，结果为 `26 passed in 0.88s`。
- 2026-05-08：新增 `.gitignore` 后重新运行 `python -m pytest -q`，结果为 `26 passed in 0.95s`。
- 2026-05-08：接入 z-image workflow 后运行 JSON 解析、`python -m py_compile core\providers\comfyui_provider.py tests\test_generation_agent.py` 和 `python -m pytest -q`，结果为 `27 passed in 0.88s`。
- 2026-05-08：加入 z-image workflow 模型依赖 metadata 后运行 `python -m py_compile core\providers\comfyui_provider.py tests\test_generation_agent.py` 和 `python -m pytest -q`，结果为 `28 passed in 0.90s`。
- 2026-05-08：修正 `sampler_name` 误报后重新运行 `python -m py_compile core\providers\comfyui_provider.py tests\test_generation_agent.py` 和 `python -m pytest -q`，结果为 `28 passed in 0.99s`。
- 2026-05-08：新增 `workflow_node_classes` 后重新运行 `python -m py_compile core\providers\comfyui_provider.py tests\test_generation_agent.py` 和 `python -m pytest -q`，结果为 `28 passed in 1.02s`。
- 2026-05-08：重启本地服务并设置 `COMFYUI_WORKFLOW_PATH=docs/comfyui_z_image_workflow.json`，`GET /api/generation/providers/status` 返回 `workflow_configured=true`、`status=mock`，`workflow_models=["ae.safetensors","qwen_3_4b.safetensors","z_image_turbo_bf16.safetensors"]`，`workflow_node_classes` 包含 `ModelSamplingAuraFlow`、`EmptySD3LatentImage` 等节点类型。
- 2026-05-08：重启本地服务后 `GET /health` 返回 `{"status":"ok"}`。
- 2026-05-08：`GET /api/generation/providers/status` 返回 ComfyUI `mock` 状态，明确当前没有真实出图。
- 2026-05-08：`POST /api/generation/create` 对不存在 Prompt 返回 `REJECTED`，并可通过 `/api/generation/sessions/risk_smoke/results` 查询到该生成记录。
- 2026-05-08：`GET /health` 返回 `{"status":"ok"}`。
- 2026-05-08：`POST /api/generation/create` 对不存在的 Prompt 版本返回 `REJECTED`，错误为 `Prompt version not found`。
- 2026-05-08：浏览器验证：`READY_FOR_GENERATION` 时“发送到生成”按钮可见，页面包含 `/api/generation/create` 和生成结果面板。

## MVP 验收标准

- 能提交一个 `READY_FOR_GENERATION` 的 Prompt 到 Generation Agent。
- 非确认状态的 Prompt 会被拒绝。
- ComfyUI Provider 可配置 base URL。
- 没有 ComfyUI 时，测试可以通过 mock provider 覆盖主流程。
- API 返回结构化 JSON，包含 `generation_id`、`status`、`provider`、`prompt_version_id`。
- 前端能看到“发送到生成”的动作入口和生成结果状态。

## 决策记录

- Phase 1 只做生成请求链路，不做 Evaluation Agent、Refinement Agent、Storage/Gallery 的完整实现。
- Provider 层先抽象 ComfyUI，避免 Generation Agent 直接依赖具体 HTTP 细节。
- 保留 Prompt-First / Manual-First 原则：只有 `READY_FOR_GENERATION` 才能调用生成 Provider。
- Prompt 版本先采用本地 JSON 文件持久化，避免引入数据库；后续 Storage/Gallery 阶段再迁移为正式存储。
- ComfyUI workflow 不在代码中硬编码；通过 `COMFYUI_WORKFLOW_PATH` 接入真实工作流，避免模型或节点变化导致 Provider 代码频繁修改。
- Provider 状态通过 API 暴露，真实出图前必须先检查 ComfyUI 是否处于 `connected` 或明确接受 `mock`。
- Generation 结果先采用本地 JSON 文件持久化，图库、缩略图、真实文件归档和清理策略留到 Storage/Gallery 阶段。
- 远程 ComfyUI 地址必须使用 URL 端口格式 `http://172.31.176.1:8188`，不能写成 `172.31.176.1.8188`。
