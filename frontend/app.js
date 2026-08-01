const SESSION_CONFIG_KEY = "saywhat-session-config-v2";
const LEGACY_SESSION_CONFIG_KEY = "saywhat-session-config";
const DEFAULT_CONFIG = {
  backendUrl: "http://localhost:8000",
  llmBaseUrl: "https://api.deepseek.com",
  llmModel: "deepseek-v4-flash",
  llmApiKey: "",
};

function loadSessionConfig() {
  try {
    sessionStorage.removeItem(LEGACY_SESSION_CONFIG_KEY);
    const saved = JSON.parse(sessionStorage.getItem(SESSION_CONFIG_KEY) || "null");
    return saved ? { ...DEFAULT_CONFIG, ...saved } : { ...DEFAULT_CONFIG };
  } catch {
    return { ...DEFAULT_CONFIG };
  }
}

let connectionConfig = loadSessionConfig();

const elements = {
  form: document.querySelector("#analysisForm"),
  feedback: document.querySelector("#feedback"),
  characterCount: document.querySelector("#characterCount"),
  speakerRole: document.querySelector("#speakerRole"),
  taskContext: document.querySelector("#taskContext"),
  replyTone: document.querySelector("#replyTone"),
  language: document.querySelector("#language"),
  analyzeButton: document.querySelector("#analyzeButton"),
  formError: document.querySelector("#formError"),
  connectionStatus: document.querySelector("#connectionStatus"),
  statusLabel: document.querySelector(".status-label"),
  resultState: document.querySelector("#resultState"),
  emptyState: document.querySelector("#emptyState"),
  loadingState: document.querySelector("#loadingState"),
  results: document.querySelector("#results"),
  explicitRequests: document.querySelector("#explicitRequests"),
  possibleDirections: document.querySelector("#possibleDirections"),
  confirmationGaps: document.querySelector("#confirmationGaps"),
  recommendedReply: document.querySelector("#recommendedReply"),
  assumptionsNotice: document.querySelector("#assumptionsNotice"),
  resultMeta: document.querySelector("#resultMeta"),
  rewriteButton: document.querySelector("#rewriteButton"),
  copyButton: document.querySelector("#copyButton"),
  copyStatus: document.querySelector("#copyStatus"),
  exampleButton: document.querySelector("#exampleButton"),
  clearButton: document.querySelector("#clearButton"),
  settingsButton: document.querySelector("#settingsButton"),
  settingsOverlay: document.querySelector("#settingsOverlay"),
  closeSettingsButton: document.querySelector("#closeSettingsButton"),
  settingsForm: document.querySelector("#settingsForm"),
  backendUrl: document.querySelector("#backendUrl"),
  llmBaseUrl: document.querySelector("#llmBaseUrl"),
  llmModel: document.querySelector("#llmModel"),
  llmApiKey: document.querySelector("#llmApiKey"),
  toggleKeyButton: document.querySelector("#toggleKeyButton"),
  clearKeyButton: document.querySelector("#clearKeyButton"),
  settingsError: document.querySelector("#settingsError"),
};

let currentAnalysis = null;

function apiUrl(path) {
  return `${connectionConfig.backendUrl.replace(/\/$/, "")}${path}`;
}

function requestHeaders() {
  const headers = { "Content-Type": "application/json" };
  if (connectionConfig.llmApiKey) {
    headers["X-LLM-API-Key"] = connectionConfig.llmApiKey;
    headers["X-LLM-Base-URL"] = connectionConfig.llmBaseUrl;
    headers["X-LLM-Model"] = connectionConfig.llmModel;
  }
  return headers;
}

function selectedStrategy() {
  return document.querySelector('input[name="reply_strategy"]:checked').value;
}

function requestContext() {
  return {
    feedback: elements.feedback.value.trim(),
    speaker_role: elements.speakerRole.value,
    task_context: elements.taskContext.value,
    reply_tone: elements.replyTone.value,
    reply_strategy: selectedStrategy(),
    language: elements.language.value,
  };
}

function setConnectionState(state) {
  elements.connectionStatus.classList.remove("is-online", "is-offline");
  if (state === "online") {
    elements.connectionStatus.classList.add("is-online");
    elements.statusLabel.textContent = "后端已连接";
  } else if (state === "offline") {
    elements.connectionStatus.classList.add("is-offline");
    elements.statusLabel.textContent = "后端未连接";
  } else {
    elements.statusLabel.textContent = "正在连接";
  }
}

async function checkConnection() {
  setConnectionState("checking");
  try {
    const response = await fetch(apiUrl("/api/v1/health"), {
      signal: AbortSignal.timeout(3500),
    });
    setConnectionState(response.ok ? "online" : "offline");
  } catch {
    setConnectionState("offline");
  }
}

function showError(message) {
  elements.formError.textContent = message;
  elements.formError.hidden = false;
}

function clearError() {
  elements.formError.textContent = "";
  elements.formError.hidden = true;
}

function setLoading(isLoading) {
  elements.analyzeButton.disabled = isLoading;
  elements.analyzeButton.classList.toggle("is-loading", isLoading);
  elements.analyzeButton.querySelector(".button-label").textContent = isLoading
    ? "正在整理"
    : "帮我拆清楚";
  elements.emptyState.hidden = true;
  elements.results.hidden = true;
  elements.loadingState.hidden = !isLoading;
  elements.resultState.textContent = isLoading ? "整理中" : "等待输入";
  elements.resultState.classList.remove("is-ready");
}

function resetAnalyzeButton() {
  elements.analyzeButton.disabled = false;
  elements.analyzeButton.classList.remove("is-loading");
  elements.analyzeButton.querySelector(".button-label").textContent = "帮我拆清楚";
}

function restoreResultState() {
  elements.loadingState.hidden = true;
  if (currentAnalysis) {
    elements.results.hidden = false;
    elements.emptyState.hidden = true;
    elements.resultState.textContent = "已拆解";
    elements.resultState.classList.add("is-ready");
  } else {
    elements.results.hidden = true;
    elements.emptyState.hidden = false;
    elements.resultState.textContent = "等待输入";
    elements.resultState.classList.remove("is-ready");
  }
}

function appendListItems(container, items) {
  container.replaceChildren();
  items.forEach((item) => {
    const listItem = document.createElement("li");
    listItem.textContent = item;
    container.append(listItem);
  });
}

function confidenceLabel(confidence) {
  return { low: "较低", medium: "中等", high: "较高" }[confidence] || confidence;
}

function renderDirections(items) {
  elements.possibleDirections.replaceChildren();
  items.forEach((item) => {
    const wrapper = document.createElement("article");
    wrapper.className = "direction-item";

    const direction = document.createElement("strong");
    direction.textContent = item.direction;

    const confidence = document.createElement("span");
    confidence.className = `confidence confidence-${item.confidence}`;
    confidence.textContent = `把握 ${confidenceLabel(item.confidence)}`;

    const basis = document.createElement("p");
    basis.textContent = item.basis;

    wrapper.append(direction, confidence, basis);
    elements.possibleDirections.append(wrapper);
  });
}

function renderMeta(meta) {
  elements.resultMeta.replaceChildren();
  const values = [
    `模型 ${meta.model}`,
    `用时 ${meta.processing_ms} ms`,
    `请求 ${meta.request_id}`,
  ];
  values.forEach((value) => {
    const item = document.createElement("span");
    item.textContent = value;
    elements.resultMeta.append(item);
  });
}

function renderAnalysis(data) {
  currentAnalysis = data;
  appendListItems(elements.explicitRequests, data.explicit_requests);
  renderDirections(data.possible_directions);
  appendListItems(elements.confirmationGaps, data.confirmation_gaps);
  elements.recommendedReply.textContent = data.recommended_reply;
  elements.assumptionsNotice.textContent = data.assumptions_notice;
  renderMeta(data.meta);
  elements.copyStatus.textContent = "";
  restoreResultState();
}

async function parseApiResponse(response) {
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("服务返回了无法读取的内容，请稍后再试。");
  }
  if (!response.ok) {
    const message = data?.error?.message || "请求没有完成，请稍后再试。";
    throw new Error(message);
  }
  return data;
}

async function analyzeFeedback(event) {
  event.preventDefault();
  clearError();

  const payload = requestContext();
  if (payload.feedback.length < 2) {
    showError("至少写两个有效字符，我们才有东西可以拆。 ");
    elements.feedback.focus();
    return;
  }

  setLoading(true);
  try {
    const response = await fetch(apiUrl("/api/v1/analyze"), {
      method: "POST",
      headers: requestHeaders(),
      body: JSON.stringify(payload),
    });
    const data = await parseApiResponse(response);
    renderAnalysis(data);
    setConnectionState("online");
  } catch (error) {
    const message =
      error instanceof TypeError
        ? "连接不到后端，请确认服务已经在 8000 端口启动。"
        : error instanceof Error
          ? error.message
          : "请求没有完成，请稍后再试。";
    showError(message);
    restoreResultState();
    if (error instanceof TypeError) setConnectionState("offline");
  } finally {
    resetAnalyzeButton();
  }
}

async function rewriteReply() {
  if (!currentAnalysis) return;
  clearError();
  elements.rewriteButton.disabled = true;
  elements.rewriteButton.textContent = "正在换一种说法";
  elements.copyStatus.textContent = "";

  const context = requestContext();
  const payload = {
    ...context,
    explicit_requests: currentAnalysis.explicit_requests,
    possible_directions: currentAnalysis.possible_directions.map((item) => item.direction),
    confirmation_gaps: currentAnalysis.confirmation_gaps,
  };

  try {
    const response = await fetch(apiUrl("/api/v1/reply"), {
      method: "POST",
      headers: requestHeaders(),
      body: JSON.stringify(payload),
    });
    const data = await parseApiResponse(response);
    currentAnalysis.recommended_reply = data.recommended_reply;
    currentAnalysis.reply_strategy = data.reply_strategy;
    currentAnalysis.meta = data.meta;
    elements.recommendedReply.textContent = data.recommended_reply;
    renderMeta(data.meta);
    elements.copyStatus.textContent = "已经换好了";
  } catch (error) {
    const message =
      error instanceof TypeError
        ? "连接不到后端，请确认服务已经在 8000 端口启动。"
        : error instanceof Error
          ? error.message
          : "这次没有改写成功，请稍后再试。";
    showError(message);
  } finally {
    elements.rewriteButton.disabled = false;
    elements.rewriteButton.textContent = "换一种说法";
  }
}

async function copyReply() {
  const reply = elements.recommendedReply.textContent.trim();
  if (!reply) return;
  try {
    await navigator.clipboard.writeText(reply);
    elements.copyStatus.textContent = "已复制";
  } catch {
    const temporary = document.createElement("textarea");
    temporary.value = reply;
    temporary.setAttribute("readonly", "");
    temporary.style.position = "fixed";
    temporary.style.opacity = "0";
    document.body.append(temporary);
    temporary.select();
    document.execCommand("copy");
    temporary.remove();
    elements.copyStatus.textContent = "已复制";
  }
}

function fillExample() {
  elements.feedback.value = "这个页面感觉还不太对，再高级一点，明天让我看到效果。";
  elements.speakerRole.value = "boss";
  elements.taskContext.value = "design";
  elements.replyTone.value = "professional";
  elements.language.value = "zh-CN";
  document.querySelector(
    'input[name="reply_strategy"][value="confirm_and_execute"]',
  ).checked = true;
  updateCharacterCount();
  clearError();
  elements.feedback.focus();
}

function clearWorkspace() {
  elements.form.reset();
  currentAnalysis = null;
  elements.feedback.value = "";
  elements.copyStatus.textContent = "";
  clearError();
  updateCharacterCount();
  restoreResultState();
  elements.feedback.focus();
}

function updateCharacterCount() {
  elements.characterCount.textContent = `${elements.feedback.value.length} / 1500`;
}

function updateSettingsBadge() {
  elements.settingsButton.classList.toggle(
    "has-session-key",
    Boolean(connectionConfig.llmApiKey),
  );
}

function populateSettingsForm() {
  elements.backendUrl.value = connectionConfig.backendUrl;
  elements.llmBaseUrl.value = connectionConfig.llmBaseUrl;
  elements.llmModel.value = connectionConfig.llmModel;
  elements.llmApiKey.value = connectionConfig.llmApiKey;
  elements.llmApiKey.type = "password";
  elements.toggleKeyButton.textContent = "显示";
  elements.settingsError.hidden = true;
  elements.settingsError.textContent = "";
}

function openSettings() {
  populateSettingsForm();
  elements.settingsOverlay.hidden = false;
  document.body.style.overflow = "hidden";
  elements.backendUrl.focus();
}

function closeSettings() {
  elements.settingsOverlay.hidden = true;
  document.body.style.overflow = "";
  elements.settingsButton.focus();
}

function validUrl(value, { allowLocalHttp = false } = {}) {
  try {
    const parsed = new URL(value);
    const localHosts = new Set(["localhost", "127.0.0.1", "[::1]"]);
    return (
      parsed.protocol === "https:" ||
      (parsed.protocol === "http:" && (allowLocalHttp || localHosts.has(parsed.hostname)))
    );
  } catch {
    return false;
  }
}

function saveSettings(event) {
  event.preventDefault();
  const nextConfig = {
    backendUrl: elements.backendUrl.value.trim().replace(/\/$/, ""),
    llmBaseUrl: elements.llmBaseUrl.value.trim().replace(/\/$/, ""),
    llmModel: elements.llmModel.value.trim(),
    llmApiKey: elements.llmApiKey.value.trim(),
  };

  if (!validUrl(nextConfig.backendUrl, { allowLocalHttp: true })) {
    elements.settingsError.textContent = "后端地址需要是有效的 HTTP 或 HTTPS 地址。";
    elements.settingsError.hidden = false;
    return;
  }
  if (
    nextConfig.llmApiKey &&
    (!nextConfig.llmBaseUrl || !nextConfig.llmModel || !validUrl(nextConfig.llmBaseUrl))
  ) {
    elements.settingsError.textContent =
      "填写密钥时，也需要提供 HTTPS API 使用网址和模型名。";
    elements.settingsError.hidden = false;
    return;
  }

  connectionConfig = nextConfig;
  try {
    sessionStorage.setItem(SESSION_CONFIG_KEY, JSON.stringify(connectionConfig));
  } catch {
    elements.settingsError.textContent = "浏览器没有允许会话存储，设置暂时无法保存。";
    elements.settingsError.hidden = false;
    return;
  }
  updateSettingsBadge();
  closeSettings();
  checkConnection();
}

function toggleKeyVisibility() {
  const isHidden = elements.llmApiKey.type === "password";
  elements.llmApiKey.type = isHidden ? "text" : "password";
  elements.toggleKeyButton.textContent = isHidden ? "隐藏" : "显示";
}

function clearSessionKey() {
  connectionConfig.llmApiKey = "";
  elements.llmApiKey.value = "";
  try {
    sessionStorage.setItem(SESSION_CONFIG_KEY, JSON.stringify(connectionConfig));
  } catch {
    // The in-memory value is still cleared for this page.
  }
  updateSettingsBadge();
  elements.settingsError.hidden = true;
}

elements.form.addEventListener("submit", analyzeFeedback);
elements.feedback.addEventListener("input", updateCharacterCount);
elements.rewriteButton.addEventListener("click", rewriteReply);
elements.copyButton.addEventListener("click", copyReply);
elements.exampleButton.addEventListener("click", fillExample);
elements.clearButton.addEventListener("click", clearWorkspace);
elements.connectionStatus.addEventListener("click", checkConnection);
elements.settingsButton.addEventListener("click", openSettings);
elements.closeSettingsButton.addEventListener("click", closeSettings);
elements.settingsForm.addEventListener("submit", saveSettings);
elements.toggleKeyButton.addEventListener("click", toggleKeyVisibility);
elements.clearKeyButton.addEventListener("click", clearSessionKey);
elements.settingsOverlay.addEventListener("click", (event) => {
  if (event.target === elements.settingsOverlay) closeSettings();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !elements.settingsOverlay.hidden) closeSettings();
});

updateCharacterCount();
updateSettingsBadge();
checkConnection();
