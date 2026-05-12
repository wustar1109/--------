from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from core.api.prompt_design import router as prompt_design_router

app = FastAPI(
    title="Prompt Design Agent API",
    version="0.1.0",
    description="Prompt-first service for preparing editable image-generation prompts.",
)

app.include_router(prompt_design_router)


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
    input {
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

    input { padding: 10px 12px; }

    textarea:focus,
    input:focus {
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

    @media (max-width: 860px) {
      .workspace,
      .grid,
      .variants {
        grid-template-columns: 1fr;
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
          </div>

          <div class="stack">
            <label for="optimizedPrompt">可编辑 Prompt</label>
            <textarea id="optimizedPrompt" class="prompt-editor"></textarea>
            <div id="versionLine" class="version-line"></div>
            <div class="actions">
              <button id="manualEditBtn" class="secondary" type="button">保存手动修改</button>
              <button id="confirmBtn" class="primary" type="button">确认 Prompt</button>
            </div>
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
    let currentResult = null;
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
      document.querySelector("#optimizedPrompt").value = data.optimized_prompt || "";
      document.querySelector("#negativePrompt").textContent = data.negative_prompt || "";
      document.querySelector("#versionLine").textContent =
        `当前版本：${data.prompt_version_id || "-"}；上一版本：${data.previous_prompt_version_id || "-"}`;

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
        previous_prompt_version_id: currentResult?.prompt_version_id || null
      };
    }

    async function postPrompt(endpoint, payload, busyText) {
      setError("");
      setStatus(busyText || "请求中", "");
      submitBtn.disabled = true;
      manualEditBtn.disabled = true;
      reviseBtn.disabled = true;
      confirmBtn.disabled = true;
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
      }
    }

    submitBtn.addEventListener("click", async () => {
      await postPrompt("/api/prompt-design/create", {
        session_id: document.querySelector("#sessionId").value.trim() || "web_session_001",
        user_input: document.querySelector("#userInput").value.trim(),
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

    clearBtn.addEventListener("click", () => {
      result.classList.remove("visible");
      emptyState.style.display = "grid";
      currentResult = null;
      setError("");
      setStatus("等待输入", "");
    });
  </script>
</body>
</html>
"""


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
