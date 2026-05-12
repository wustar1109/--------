from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from core.api.generation import router as generation_router
from core.api.prompt_design import router as prompt_design_router

app = FastAPI(
    title="Prompt Design Agent API",
    version="0.1.0",
    description="Prompt-first service for preparing editable image-generation prompts.",
)

app.include_router(prompt_design_router)
app.include_router(generation_router)


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return """
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Prompt Design Agent</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f6f7f9;
      --panel: #ffffff;
      --text: #17202a;
      --muted: #667085;
      --line: #d7dde6;
      --accent: #0b6fcb;
      --accent-dark: #07569f;
      --ok: #087443;
      --warn: #9a6700;
      --error: #b42318;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      min-height: 100vh;
      background: var(--bg);
      color: var(--text);
      font-family: Inter, "Segoe UI", "Microsoft YaHei", Arial, sans-serif;
      letter-spacing: 0;
    }

    .shell {
      width: min(1180px, calc(100vw - 32px));
      margin: 0 auto;
      padding: 28px 0 40px;
    }

    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      margin-bottom: 20px;
    }

    h1 {
      margin: 0;
      font-size: 28px;
      line-height: 1.2;
      font-weight: 720;
    }

    .status {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 8px 10px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      color: var(--muted);
      font-size: 13px;
      white-space: nowrap;
    }

    .dot {
      width: 8px;
      height: 8px;
      border-radius: 999px;
      background: var(--warn);
    }

    .dot.ready { background: var(--ok); }
    .dot.error { background: var(--error); }

    .workspace {
      display: grid;
      grid-template-columns: minmax(320px, 420px) minmax(0, 1fr);
      gap: 18px;
      align-items: start;
    }

    section {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
    }

    .panel-header {
      padding: 16px 18px;
      border-bottom: 1px solid var(--line);
    }

    h2 {
      margin: 0;
      font-size: 16px;
      line-height: 1.4;
      font-weight: 680;
    }

    .panel-body { padding: 18px; }

    label {
      display: block;
      margin-bottom: 8px;
      color: #344054;
      font-size: 13px;
      font-weight: 620;
    }

    textarea,
    input,
    select {
      width: 100%;
      border: 1px solid #c9d2df;
      border-radius: 8px;
      background: #fff;
      color: var(--text);
      font: inherit;
      font-size: 14px;
      line-height: 1.55;
      outline: none;
    }

    textarea {
      min-height: 170px;
      resize: vertical;
      padding: 12px;
    }

    input,
    select { padding: 10px 12px; }

    textarea:focus,
    input:focus,
    select:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(11, 111, 203, 0.13);
    }

    .field { margin-bottom: 14px; }

    .row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
    }

    .actions {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      margin-top: 16px;
    }

    button {
      min-height: 38px;
      border: 1px solid transparent;
      border-radius: 8px;
      padding: 0 14px;
      font: inherit;
      font-size: 14px;
      font-weight: 650;
      cursor: pointer;
    }

    button.primary {
      background: var(--accent);
      color: #fff;
    }

    button.primary:hover { background: var(--accent-dark); }

    button.secondary {
      background: #fff;
      color: #1d2939;
      border-color: var(--line);
    }

    button:disabled {
      cursor: not-allowed;
      opacity: 0.62;
    }

    .empty {
      min-height: 460px;
      display: grid;
      place-items: center;
      color: var(--muted);
      text-align: center;
      padding: 24px;
    }

    .result {
      display: none;
      gap: 14px;
    }

    .result.visible { display: grid; }

    .grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }

    .item {
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 12px;
      background: #fbfcfe;
    }

    .item strong {
      display: block;
      margin-bottom: 6px;
      color: #344054;
      font-size: 12px;
    }

    .item span,
    .item p {
      margin: 0;
      color: var(--text);
      font-size: 14px;
      line-height: 1.55;
      word-break: break-word;
    }

    .prompt-box {
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 12px;
      background: #101828;
      color: #f9fafb;
      white-space: pre-wrap;
      line-height: 1.65;
      font-size: 14px;
    }

    .prompt-editor {
      min-height: 150px;
      background: #101828;
      color: #f9fafb;
      border-color: #263244;
      line-height: 1.65;
    }

    .feedback-editor {
      min-height: 86px;
    }

    .stack {
      display: grid;
      gap: 10px;
    }

    .label-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 8px;
    }

    .label-row label { margin-bottom: 0; }

    .template-row {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 38px 38px;
      gap: 8px;
      align-items: center;
    }

    .icon-button {
      display: inline-grid;
      place-items: center;
      min-width: 38px;
      width: 38px;
      padding: 0;
      background: #fff;
      color: #1d2939;
      border-color: var(--line);
      font-size: 18px;
      line-height: 1;
    }

    .icon-button:hover {
      border-color: var(--accent);
      color: var(--accent);
      box-shadow: 0 0 0 3px rgba(11, 111, 203, 0.1);
    }

    .template-meta {
      color: var(--muted);
      font-size: 12px;
      font-weight: 520;
      white-space: nowrap;
    }

    .meta-list {
      margin: 0;
      padding-left: 18px;
      color: #344054;
      font-size: 13px;
      line-height: 1.7;
    }

    .version-line {
      color: var(--muted);
      font-size: 12px;
      line-height: 1.5;
    }

    .negative {
      background: #fff7ed;
      color: #7c2d12;
    }

    .generation-panel {
      display: none;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 12px;
      background: #f8fafc;
      color: #344054;
      font-size: 13px;
      line-height: 1.7;
      white-space: pre-wrap;
      word-break: break-word;
    }

    .generation-panel.visible { display: block; }

    .generation-images {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin-top: 10px;
    }

    .generation-images img {
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      object-fit: contain;
    }

    .variants {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
    }

    .variant {
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 12px;
      background: #fff;
      cursor: pointer;
      text-align: left;
      transition: border-color 0.15s ease, box-shadow 0.15s ease, background 0.15s ease;
    }

    .variant:hover,
    .variant:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(11, 111, 203, 0.1);
      outline: none;
    }

    .variant.selected {
      border-color: var(--accent);
      background: #eff6ff;
    }

    .variant h3 {
      margin: 0 0 8px;
      font-size: 14px;
    }

    .variant p {
      margin: 0;
      color: #344054;
      font-size: 13px;
      line-height: 1.55;
    }

    .error-message {
      display: none;
      margin-top: 12px;
      color: var(--error);
      font-size: 13px;
      line-height: 1.5;
    }

    .error-message.visible { display: block; }

    .modal-backdrop {
      position: fixed;
      inset: 0;
      z-index: 20;
      display: grid;
      place-items: center;
      padding: 20px;
      background: rgba(15, 23, 42, 0.42);
    }

    .modal-backdrop[hidden] { display: none; }

    .modal {
      width: min(760px, 100%);
      max-height: min(760px, calc(100vh - 40px));
      overflow: auto;
      background: #fff;
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: 0 20px 60px rgba(15, 23, 42, 0.22);
    }

    .modal-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 16px 18px;
      border-bottom: 1px solid var(--line);
    }

    .modal-body {
      display: grid;
      gap: 14px;
      padding: 18px;
    }

    .role-template-content {
      min-height: 260px;
    }

    .template-help {
      margin: 0;
      padding: 12px 14px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fbfcfe;
      color: #344054;
      font-size: 13px;
      line-height: 1.7;
    }

    .modal-actions {
      display: flex;
      justify-content: flex-end;
      gap: 10px;
      padding: 0 18px 18px;
    }

    @media (max-width: 860px) {
      .workspace,
      .grid,
      .variants {
        grid-template-columns: 1fr;
      }

      .template-row {
        grid-template-columns: minmax(0, 1fr) 38px 38px;
      }

      header {
        align-items: flex-start;
        flex-direction: column;
      }

      h1 { font-size: 24px; }
    }
  </style>
</head>
<body>
  <main class="shell">
    <header>
      <h1>Prompt Design Agent</h1>
      <div class="status" aria-live="polite">
        <span id="statusDot" class="dot"></span>
        <span id="statusText">等待输入</span>
      </div>
    </header>

    <div class="workspace">
      <section>
        <div class="panel-header">
          <h2>创建提示词草稿</h2>
        </div>
        <div class="panel-body">
          <div class="field">
            <label for="sessionId">Session ID</label>
            <input id="sessionId" value="web_session_001" />
          </div>
          <div class="field">
            <label for="userInput">用户需求</label>
            <textarea id="userInput">帮我生成五张不同方向角度的鲸影局部特写，符合光刻要求的灰度图，纯黑背景，极简抽象，9:16，4K</textarea>
          </div>
          <div class="field">
            <div class="label-row">
              <label for="roleTemplateId">角色模板</label>
              <span id="roleTemplateMeta" class="template-meta">预设</span>
            </div>
            <div class="template-row">
              <select id="roleTemplateId">
                <option value="phone_case_texture_expert" selected>手机后壳纹理提示词专家</option>
                <option value="general_image_prompt_expert">通用文生图提示词专家</option>
              </select>
              <button id="addRoleTemplateBtn" class="icon-button" type="button" title="新增角色模板" aria-label="新增角色模板">+</button>
              <button id="editRoleTemplateBtn" class="icon-button" type="button" title="编辑或预览角色模板" aria-label="编辑或预览角色模板">✎</button>
            </div>
          </div>
          <div class="row">
            <div class="field">
              <label for="mode">模式</label>
              <input id="mode" value="create" readonly />
            </div>
            <div class="field">
              <label for="endpoint">接口</label>
              <input id="endpoint" value="/api/prompt-design/create" readonly />
            </div>
          </div>
          <div class="actions">
            <button id="submitBtn" class="primary" type="button">生成提示词</button>
            <button id="clearBtn" class="secondary" type="button">清空结果</button>
          </div>
          <div id="errorMessage" class="error-message"></div>
        </div>
      </section>

      <section>
        <div class="panel-header">
          <h2>输出结果</h2>
        </div>
        <div id="emptyState" class="empty">提交需求后，这里会显示结构化需求、优化 Prompt、Negative Prompt 和可选版本。</div>
        <div id="result" class="panel-body result">
          <div class="grid">
            <div class="item"><strong>状态</strong><span id="resultStatus"></span></div>
            <div class="item"><strong>LLM</strong><span id="resultLlm"></span></div>
            <div class="item"><strong>主题</strong><span id="resultSubject"></span></div>
            <div class="item"><strong>参数</strong><span id="resultParams"></span></div>
            <div class="item"><strong>角色模板</strong><span id="resultRole"></span></div>
          </div>

          <div class="stack">
            <label for="optimizedPrompt">可编辑 Prompt</label>
            <textarea id="optimizedPrompt" class="prompt-editor"></textarea>
            <div id="versionLine" class="version-line"></div>
            <div class="actions">
              <button id="manualEditBtn" class="secondary" type="button">保存手动修改</button>
              <button id="confirmBtn" class="primary" type="button">确认 Prompt</button>
              <button id="sendGenerationBtn" class="primary" type="button" hidden>发送到生成</button>
            </div>
            <div id="generationResult" class="generation-panel"></div>
          </div>

          <div class="stack">
            <label for="feedbackInput">用户反馈 / 继续优化方向</label>
            <textarea id="feedbackInput" class="feedback-editor" placeholder="例如：可选版本太简单，增加构图差异、材质语言和光刻加工约束"></textarea>
            <div class="actions">
              <button id="reviseBtn" class="secondary" type="button">根据反馈继续优化</button>
            </div>
          </div>

          <div>
            <label>Negative Prompt</label>
            <div id="negativePrompt" class="prompt-box negative"></div>
          </div>

          <div>
            <label>可选版本</label>
            <div id="variants" class="variants"></div>
          </div>

          <div>
            <label>Rethink</label>
            <ul id="rethinkList" class="meta-list"></ul>
          </div>

          <div>
            <label>Memory</label>
            <ul id="memoryList" class="meta-list"></ul>
          </div>
        </div>
      </section>
    </div>
  </main>

  <div id="roleTemplateModal" class="modal-backdrop" hidden role="dialog" aria-modal="true" aria-labelledby="roleTemplateModalTitle">
    <div class="modal">
      <div class="modal-header">
        <h2 id="roleTemplateModalTitle">角色模板</h2>
        <button id="closeRoleTemplateModal" class="icon-button" type="button" title="关闭" aria-label="关闭">×</button>
      </div>
      <div class="modal-body">
        <div class="field">
          <label for="roleTemplateNameInput">角色名称</label>
          <input id="roleTemplateNameInput" placeholder="例如：灰度光刻纹理专家" />
        </div>
        <div class="field">
          <label for="roleTemplateContentInput">角色设定</label>
          <textarea id="roleTemplateContentInput" class="role-template-content" placeholder="核心身份：&#10;核心能力：&#10;执行规则：&#10;禁止要求：&#10;输出格式："></textarea>
        </div>
        <p class="template-help">填写参考：角色设定建议包含核心身份、核心能力、执行规则、禁止要求和输出格式。预设模板可直接预览；保存后会生成一个可选择的用户角色模板，并用于后续 Prompt 扩展。</p>
      </div>
      <div class="modal-actions">
        <button id="cancelRoleTemplateBtn" class="secondary" type="button">取消</button>
        <button id="saveRoleTemplateBtn" class="primary" type="button">保存并使用</button>
      </div>
    </div>
  </div>

  <script>
    const submitBtn = document.querySelector("#submitBtn");
    const clearBtn = document.querySelector("#clearBtn");
    const errorMessage = document.querySelector("#errorMessage");
    const statusDot = document.querySelector("#statusDot");
    const statusText = document.querySelector("#statusText");
    const emptyState = document.querySelector("#emptyState");
    const result = document.querySelector("#result");
    const manualEditBtn = document.querySelector("#manualEditBtn");
    const reviseBtn = document.querySelector("#reviseBtn");
    const confirmBtn = document.querySelector("#confirmBtn");
    const sendGenerationBtn = document.querySelector("#sendGenerationBtn");
    const generationResult = document.querySelector("#generationResult");
    const roleTemplateSelect = document.querySelector("#roleTemplateId");
    const roleTemplateMeta = document.querySelector("#roleTemplateMeta");
    const addRoleTemplateBtn = document.querySelector("#addRoleTemplateBtn");
    const editRoleTemplateBtn = document.querySelector("#editRoleTemplateBtn");
    const roleTemplateModal = document.querySelector("#roleTemplateModal");
    const roleTemplateModalTitle = document.querySelector("#roleTemplateModalTitle");
    const roleTemplateNameInput = document.querySelector("#roleTemplateNameInput");
    const roleTemplateContentInput = document.querySelector("#roleTemplateContentInput");
    const closeRoleTemplateModal = document.querySelector("#closeRoleTemplateModal");
    const cancelRoleTemplateBtn = document.querySelector("#cancelRoleTemplateBtn");
    const saveRoleTemplateBtn = document.querySelector("#saveRoleTemplateBtn");
    const ROLE_TEMPLATE_STORAGE_KEY = "prompt_design_user_role_templates_v1";
    const ROLE_TEMPLATE_SCAFFOLD = [
      "核心身份：",
      "核心能力：",
      "执行规则：",
      "禁止要求：",
      "输出格式："
    ].join("\\n");
    let roleTemplates = [];
    let editingRoleTemplateId = null;
    let currentResult = null;
    let generationPollTimer = null;
    submitBtn.disabled = false;
    setStatus("等待输入", "");

    function setStatus(text, kind) {
      statusText.textContent = text;
      statusDot.className = "dot" + (kind ? " " + kind : "");
    }

    function setError(message) {
      errorMessage.textContent = message || "";
      errorMessage.classList.toggle("visible", Boolean(message));
    }

    function normalizeRoleTemplate(template, isCustomFallback) {
      return {
        template_id: String(template.template_id || template.id || `custom_role_${Date.now()}`),
        name: String(template.name || "未命名角色模板"),
        content: String(template.content || ""),
        is_custom: Boolean(template.is_custom ?? isCustomFallback)
      };
    }

    function fallbackPresetRoleTemplates() {
      return [
        {
          template_id: "phone_case_texture_expert",
          name: "手机后壳纹理提示词专家",
          content: "核心身份：深耕 AI 文生图领域，专注手机后壳纹理提示词扩展。核心能力：拆解灰度纹理、光刻加工、摄像头开孔避让、笔触线条和竖版布局。执行规则：输出纯中文单段提示词，突出手机后壳适配、构图、材质、光影和质量约束。",
          is_custom: false
        },
        {
          template_id: "general_image_prompt_expert",
          name: "通用文生图提示词专家",
          content: "核心身份：深耕 AI 文生图领域，专注文字创意到精准文生图提示词的转化。核心能力：拆解主体、空间层次、构图风格、光影氛围、材质细节和质量约束。输出格式：纯中文单段提示词，800 字内。",
          is_custom: false
        }
      ];
    }

    function loadUserRoleTemplates() {
      try {
        const raw = window.localStorage.getItem(ROLE_TEMPLATE_STORAGE_KEY);
        const parsed = raw ? JSON.parse(raw) : [];
        return Array.isArray(parsed) ? parsed.map((item) => normalizeRoleTemplate(item, true)) : [];
      } catch {
        return [];
      }
    }

    function saveUserRoleTemplates(templates) {
      window.localStorage.setItem(ROLE_TEMPLATE_STORAGE_KEY, JSON.stringify(templates));
    }

    async function loadRoleTemplates() {
      let presets = fallbackPresetRoleTemplates();
      try {
        const response = await fetch("/api/prompt-design/role-templates");
        if (response.ok) {
          const data = await response.json();
          presets = data.map((item) => normalizeRoleTemplate(item, false));
        }
      } catch {
        presets = fallbackPresetRoleTemplates();
      }
      roleTemplates = [...presets, ...loadUserRoleTemplates()];
      renderRoleTemplateOptions(roleTemplateSelect.value || "phone_case_texture_expert");
    }

    function renderRoleTemplateOptions(selectedId) {
      roleTemplateSelect.innerHTML = "";
      for (const template of roleTemplates) {
        const option = document.createElement("option");
        option.value = template.template_id;
        option.textContent = template.name;
        roleTemplateSelect.append(option);
      }
      const hasSelected = roleTemplates.some((template) => template.template_id === selectedId);
      roleTemplateSelect.value = hasSelected ? selectedId : (roleTemplates[0]?.template_id || "");
      updateRoleTemplateMeta();
    }

    function selectedRoleTemplate() {
      return roleTemplates.find((template) => template.template_id === roleTemplateSelect.value) || null;
    }

    function updateRoleTemplateMeta() {
      const template = selectedRoleTemplate();
      roleTemplateMeta.textContent = template?.is_custom ? "用户模板" : "预设";
    }

    function roleTemplatePayload() {
      const template = selectedRoleTemplate();
      if (!template) {
        return {
          role_template_id: "phone_case_texture_expert",
          custom_role_template_name: null,
          custom_role_template: null
        };
      }
      if (template.is_custom) {
        return {
          role_template_id: template.template_id,
          custom_role_template_name: template.name,
          custom_role_template: template.content
        };
      }
      return {
        role_template_id: template.template_id,
        custom_role_template_name: null,
        custom_role_template: null
      };
    }

    function openRoleTemplateModal(mode) {
      const selected = selectedRoleTemplate();
      editingRoleTemplateId = mode === "edit" ? selected?.template_id || null : null;
      roleTemplateModalTitle.textContent = mode === "edit" ? "编辑或预览角色模板" : "新增角色模板";
      roleTemplateNameInput.value = mode === "edit" && selected ? selected.name : "";
      roleTemplateContentInput.value = mode === "edit" && selected ? selected.content : ROLE_TEMPLATE_SCAFFOLD;
      roleTemplateModal.hidden = false;
      window.setTimeout(() => roleTemplateNameInput.focus(), 0);
    }

    function closeRoleTemplateDialog() {
      roleTemplateModal.hidden = true;
      editingRoleTemplateId = null;
      setError("");
    }

    function saveRoleTemplateFromDialog() {
      const name = roleTemplateNameInput.value.trim();
      const content = roleTemplateContentInput.value.trim();
      if (!name || !content) {
        setError("请填写角色名称和角色设定");
        return;
      }

      const existing = roleTemplates.find((template) => template.template_id === editingRoleTemplateId);
      const templateId = existing?.is_custom ? existing.template_id : `custom_role_${Date.now()}`;
      const nextTemplate = {
        template_id: templateId,
        name,
        content,
        is_custom: true
      };
      const userTemplates = loadUserRoleTemplates().filter((template) => template.template_id !== templateId);
      userTemplates.push(nextTemplate);
      saveUserRoleTemplates(userTemplates);

      const presetTemplates = roleTemplates.filter((template) => !template.is_custom);
      roleTemplates = [...presetTemplates, ...userTemplates];
      renderRoleTemplateOptions(templateId);
      closeRoleTemplateDialog();
      setStatus("角色模板已保存", "ready");
    }

    function renderResult(data) {
      currentResult = data;
      emptyState.style.display = "none";
      result.classList.add("visible");
      document.querySelector("#resultStatus").textContent = data.status + " / " + data.task_type;
      const llm = data.llm || {};
      document.querySelector("#resultLlm").textContent =
        (llm.used ? "已使用 " : "未使用 ") +
        (llm.provider || "-") +
        " / " +
        (llm.model || "-") +
        (llm.error ? "；错误：" + llm.error : "");
      document.querySelector("#resultSubject").textContent = data.parsed_requirement?.subject || "-";
      document.querySelector("#resultParams").textContent =
        `${data.generation_params?.count || 1} 张，${data.generation_params?.aspect_ratio || "-"}，${data.generation_params?.width || "-"}x${data.generation_params?.height || "-"}`;
      document.querySelector("#resultRole").textContent = data.role_template_name || "-";
      document.querySelector("#optimizedPrompt").value = data.optimized_prompt || "";
      document.querySelector("#negativePrompt").textContent = data.negative_prompt || "";
      document.querySelector("#versionLine").textContent =
        `当前版本：${data.prompt_version_id || "-"}；上一版本：${data.previous_prompt_version_id || "-"}`;
      sendGenerationBtn.hidden = data.status !== "READY_FOR_GENERATION";
      stopGenerationPolling();
      generationResult.classList.remove("visible");
      generationResult.textContent = "";

      const variants = document.querySelector("#variants");
      variants.innerHTML = "";
      for (const variant of data.prompt_variants || []) {
        const card = document.createElement("article");
        card.className = "variant";
        card.tabIndex = 0;
        card.setAttribute("role", "button");
        card.setAttribute("aria-label", `选择版本：${variant.name}`);
        const title = document.createElement("h3");
        title.textContent = variant.name;
        const prompt = document.createElement("p");
        prompt.textContent = variant.prompt;
        card.append(title, prompt);
        card.addEventListener("click", () => selectVariant(variant, card));
        card.addEventListener("keydown", (event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            selectVariant(variant, card);
          }
        });
        variants.append(card);
      }

      renderList("#rethinkList", data.rethink || []);
      renderList("#memoryList", data.memory || []);
      document.querySelector("#feedbackInput").value = "";
    }

    function selectVariant(variant, card) {
      document.querySelector("#optimizedPrompt").value = variant.prompt || "";
      document.querySelectorAll(".variant").forEach((item) => item.classList.remove("selected"));
      card.classList.add("selected");
      setError("");
      setStatus("已选择版本", "ready");
    }

    function renderList(selector, items) {
      const list = document.querySelector(selector);
      list.innerHTML = "";
      const values = items.length ? items : ["暂无"];
      for (const item of values) {
        const li = document.createElement("li");
        li.textContent = item;
        list.append(li);
      }
    }

    function basePayload() {
      return {
        session_id: document.querySelector("#sessionId").value.trim() || "web_session_001",
        previous_prompt_version_id: currentResult?.prompt_version_id || null,
        ...roleTemplatePayload()
      };
    }

    async function postPrompt(endpoint, payload, busyText) {
      setError("");
      setStatus(busyText || "请求中", "");
      submitBtn.disabled = true;
      manualEditBtn.disabled = true;
      reviseBtn.disabled = true;
      confirmBtn.disabled = true;
      sendGenerationBtn.disabled = true;
      const controller = new AbortController();
      const timeoutId = window.setTimeout(() => controller.abort(), 70000);
      try {
        const response = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          signal: controller.signal,
          body: JSON.stringify(payload)
        });
        const data = await response.json();
        if (!response.ok) {
          throw new Error(data.detail || "请求失败");
        }
        renderResult(data);
        setStatus(data.status === "READY_FOR_GENERATION" ? "已确认" : "已生成", "ready");
      } catch (error) {
        setError(error.name === "AbortError" ? "请求超时，已停止等待模型返回" : (error.message || String(error)));
        setStatus("请求失败", "error");
      } finally {
        window.clearTimeout(timeoutId);
        submitBtn.disabled = false;
        manualEditBtn.disabled = false;
        reviseBtn.disabled = false;
        confirmBtn.disabled = false;
        sendGenerationBtn.disabled = false;
      }
    }

    async function sendToGeneration() {
      if (!currentResult || currentResult.status !== "READY_FOR_GENERATION") {
        setError("请先确认 Prompt，再发送到生成");
        return;
      }
      setError("");
      setStatus("发送生成中", "");
      sendGenerationBtn.disabled = true;
      generationResult.classList.add("visible");
      generationResult.textContent = "Generation Agent 正在接收已确认 Prompt...";
      try {
        const response = await fetch("/api/generation/create", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            session_id: currentResult.session_id || document.querySelector("#sessionId").value.trim() || "web_session_001",
            prompt_version_id: currentResult.prompt_version_id,
            provider: currentResult.generation_params?.suggested_provider || "comfyui"
          })
        });
        const data = await response.json();
        if (!response.ok) {
          throw new Error(data.detail || "生成请求失败");
        }
        renderGenerationResult(data);
        if (data.status === "GENERATING") {
          startGenerationPolling(data.generation_id);
        }
        setStatus(data.status === "COMPLETED" || data.status === "GENERATING" ? "已发送生成" : "生成未通过", data.error ? "error" : "ready");
      } catch (error) {
        generationResult.textContent = error.message || String(error);
        setError(error.message || String(error));
        setStatus("生成请求失败", "error");
      } finally {
        sendGenerationBtn.disabled = false;
      }
    }

    function renderGenerationResult(data) {
      const imageLines = (data.images || []).map((image) => `- ${image.url || image.path || image.image_id}`);
      const text = [
        `状态：${data.status}`,
        `Generation ID：${data.generation_id}`,
        `Provider：${data.provider}`,
        `Prompt Version：${data.prompt_version_id}`,
        data.provider_job_id ? `Provider Job：${data.provider_job_id}` : "",
        data.error ? `错误：${data.error}` : "",
        imageLines.length ? `图片：\\n${imageLines.join("\\n")}` : (data.status === "GENERATING" ? "图片：生成中，等待 ComfyUI 输出..." : "图片：暂无")
      ].filter(Boolean).join("\\n");
      generationResult.textContent = text;
      const imageUrls = (data.images || []).map((image) => image.url).filter(Boolean);
      if (imageUrls.length) {
        const grid = document.createElement("div");
        grid.className = "generation-images";
        for (const url of imageUrls) {
          const img = document.createElement("img");
          img.src = url;
          img.alt = "生成结果";
          grid.append(img);
        }
        generationResult.append(grid);
      }
    }

    function stopGenerationPolling() {
      if (generationPollTimer) {
        window.clearTimeout(generationPollTimer);
        generationPollTimer = null;
      }
    }

    function startGenerationPolling(generationId) {
      stopGenerationPolling();
      let attempts = 0;
      const poll = async () => {
        attempts += 1;
        try {
          const response = await fetch(`/api/generation/${generationId}`);
          const data = await response.json();
          if (!response.ok) {
            throw new Error(data.detail || "查询生成结果失败");
          }
          renderGenerationResult(data);
          if (data.status === "COMPLETED") {
            setStatus("生成完成", "ready");
            stopGenerationPolling();
            return;
          }
          if (data.status === "FAILED" || data.status === "REJECTED") {
            setStatus("生成失败", "error");
            stopGenerationPolling();
            return;
          }
          if (attempts < 90) {
            generationPollTimer = window.setTimeout(poll, 2500);
          } else {
            setStatus("生成仍在进行", "");
          }
        } catch (error) {
          setError(error.message || String(error));
          setStatus("查询生成失败", "error");
          stopGenerationPolling();
        }
      };
      generationPollTimer = window.setTimeout(poll, 2500);
    }

    roleTemplateSelect.addEventListener("change", updateRoleTemplateMeta);
    addRoleTemplateBtn.addEventListener("click", () => openRoleTemplateModal("create"));
    editRoleTemplateBtn.addEventListener("click", () => openRoleTemplateModal("edit"));
    closeRoleTemplateModal.addEventListener("click", closeRoleTemplateDialog);
    cancelRoleTemplateBtn.addEventListener("click", closeRoleTemplateDialog);
    saveRoleTemplateBtn.addEventListener("click", saveRoleTemplateFromDialog);
    roleTemplateModal.addEventListener("click", (event) => {
      if (event.target === roleTemplateModal) {
        closeRoleTemplateDialog();
      }
    });
    window.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !roleTemplateModal.hidden) {
        closeRoleTemplateDialog();
      }
    });

    submitBtn.addEventListener("click", async () => {
      await postPrompt("/api/prompt-design/create", {
        session_id: document.querySelector("#sessionId").value.trim() || "web_session_001",
        user_input: document.querySelector("#userInput").value.trim(),
        ...roleTemplatePayload(),
        mode: "create"
      }, "生成中");
    });

    manualEditBtn.addEventListener("click", async () => {
      if (!currentResult) {
        setError("请先生成一个 Prompt 草稿");
        return;
      }
      await postPrompt("/api/prompt-design/manual-edit", {
        ...basePayload(),
        user_input: "用户手动编辑 Prompt",
        user_modified_prompt: document.querySelector("#optimizedPrompt").value.trim(),
        mode: "manual_edit"
      }, "保存中");
    });

    reviseBtn.addEventListener("click", async () => {
      if (!currentResult) {
        setError("请先生成一个 Prompt 草稿");
        return;
      }
      const feedback = document.querySelector("#feedbackInput").value.trim();
      if (!feedback) {
        setError("请先填写反馈或继续优化方向");
        return;
      }
      await postPrompt("/api/prompt-design/revise", {
        ...basePayload(),
        user_input: feedback,
        user_modified_prompt: document.querySelector("#optimizedPrompt").value.trim(),
        mode: "revise"
      }, "优化中");
    });

    confirmBtn.addEventListener("click", async () => {
      if (!currentResult) {
        setError("请先生成一个 Prompt 草稿");
        return;
      }
      await postPrompt("/api/prompt-design/confirm", {
        ...basePayload(),
        user_input: "确认",
        user_modified_prompt: document.querySelector("#optimizedPrompt").value.trim(),
        mode: "confirm"
      }, "确认中");
    });

    sendGenerationBtn.addEventListener("click", sendToGeneration);

    clearBtn.addEventListener("click", () => {
      result.classList.remove("visible");
      emptyState.style.display = "grid";
      currentResult = null;
      sendGenerationBtn.hidden = true;
      stopGenerationPolling();
      generationResult.classList.remove("visible");
      generationResult.textContent = "";
      setError("");
      setStatus("等待输入", "");
    });

    loadRoleTemplates();
  </script>
</body>
</html>
"""


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
