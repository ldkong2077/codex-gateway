/* codex-gateway 前端主逻辑 */

// ============================================================================
// Internationalization
// ============================================================================
const i18n = {
  zh: {
    title: 'codex-gateway - Codex 模型网关',
    currentModel: '当前模型',
    loading: '加载中...',
    notSelected: '未选择',
    addModel: '添加模型',
    editModel: '编辑模型',
    modelList: '模型列表',
    recentLogs: '最近请求日志',
    usageReport: '使用报表',
    requestCount: '调用次数',
    inputTokens: '输入 Tokens',
    outputTokens: '输出 Tokens',
    totalTokens: '总 Tokens',
    refresh: '刷新',
    noModels: '暂无模型，请添加',
    noLogs: '暂无日志',
    labelRemark: '显示名称',
    labelProvider: '厂商类型',
    labelShowReasoning: '显示思考过程',
    labelModel: '模型名称',
    labelApiUrl: 'API 地址（域名）',
    labelApiKey: 'API Key',
    labelSystemPrompt: '自定义系统提示词（留空使用原样）',
    cancel: '取消',
    save: '保存',
    cloudService: '云服务',
    localModel: '本地模型',
    apiUrlHintModifiable: '（可修改）',
    apiUrlHintFixed: '（预填，不可修改）',
    apiKeyHintOptional: '（可选，留空）',
    apiKeyHintRequired: '（必填）',
    confirmDelete: '确认删除？',
    deleteFailed: '删除失败',
    fillComplete: '请填写完整',
    modelNotInPreset: '模型不在预设列表中，请检查厂商和模型名称',
    saveFailed: '保存失败',
    edit: '编辑',
    delete: '删除',
    resetStats: '重置统计',
    confirmReset: '确认重置所有统计数据？',
    resetSuccess: '已重置',
    resetFailed: '重置失败',
    totalRequests: '总请求数',
    placeholderRemark: '例如：DeepSeek Chat',
    placeholderModel: 'deepseek-v4-flash',
    placeholderApiUrl: 'https://api.deepseek.com',
    placeholderApiKey: 'sk-... 或 $MY_API_KEY 引用环境变量',
    placeholderSystemPrompt: '可选，自定义系统提示词',
    optionNo: '否',
    optionYes: '是',
    exportConfig: '导出配置',
    importConfig: '导入配置',
    exportFailed: '导出失败',
    importFailed: '导入失败',
    importSuccess: '导入成功',
    enterApiKey: '请输入 API Key（所有模型共用）:',
    models: '个模型',
    keyUnchanged: '留空则保留原 API Key',
    gatewayAuthToken: '请输入网关鉴权令牌',
  },
  en: {
    title: 'codex-gateway - Codex Model Gateway',
    currentModel: 'Current Model',
    loading: 'Loading...',
    notSelected: 'Not Selected',
    addModel: 'Add Model',
    editModel: 'Edit Model',
    modelList: 'Model List',
    recentLogs: 'Recent Logs',
    usageReport: 'Usage Report',
    requestCount: 'Requests',
    inputTokens: 'Input Tokens',
    outputTokens: 'Output Tokens',
    totalTokens: 'Total Tokens',
    refresh: 'Refresh',
    noModels: 'No models, please add',
    noLogs: 'No logs',
    labelRemark: 'Display Name',
    labelProvider: 'Provider',
    labelShowReasoning: 'Show Reasoning',
    labelModel: 'Model Name',
    labelApiUrl: 'API URL (domain)',
    labelApiKey: 'API Key',
    labelSystemPrompt: 'Custom System Prompt (leave empty to use default)',
    cancel: 'Cancel',
    save: 'Save',
    cloudService: 'Cloud Service',
    localModel: 'Local Model',
    apiUrlHintModifiable: '(modifiable)',
    apiUrlHintFixed: '(prefilled, not modifiable)',
    apiKeyHintOptional: '(optional, leave empty)',
    apiKeyHintRequired: '(required)',
    confirmDelete: 'Confirm delete?',
    deleteFailed: 'Delete failed',
    fillComplete: 'Please fill in all required fields',
    modelNotInPreset: 'Model not in preset list, check provider and model name',
    saveFailed: 'Save failed',
    edit: 'Edit',
    delete: 'Delete',
    resetStats: 'Reset Stats',
    confirmReset: 'Confirm reset all statistics?',
    resetSuccess: 'Reset complete',
    resetFailed: 'Reset failed',
    totalRequests: 'Total Requests',
    placeholderRemark: 'e.g., DeepSeek Chat',
    placeholderModel: 'deepseek-v4-flash',
    placeholderApiUrl: 'https://api.deepseek.com',
    placeholderApiKey: 'sk-... or $MY_API_KEY for env var',
    placeholderSystemPrompt: 'Optional, custom system prompt',
    optionNo: 'No',
    optionYes: 'Yes',
    exportConfig: 'Export Config',
    importConfig: 'Import Config',
    exportFailed: 'Export failed',
    importFailed: 'Import failed',
    importSuccess: 'Import success',
    enterApiKey: 'Enter API Key (shared by all models):',
    models: 'models',
    keyUnchanged: 'Leave empty to keep the saved API key',
    gatewayAuthToken: 'Enter gateway auth token',
  }
};

let currentLang = 'zh';

function t(key) {
  return i18n[currentLang][key] || key;
}

// ============================================================================
// 全局状态（providers 完全来自后端 /api/models，前端不再硬编码）
// ============================================================================
const LOCAL_PROVIDERS = ['ollama', 'lmstudio', 'jan'];
let models = [];
let activeIndex = -1;
let providers = {};

function isLocalProvider(provider) {
  return LOCAL_PROVIDERS.includes(provider);
}

// ============================================================================
// 鉴权与请求
// ============================================================================
function gatewayToken() {
  return sessionStorage.getItem('codexGatewayToken') || '';
}

function setGatewayToken(token) {
  if (token) sessionStorage.setItem('codexGatewayToken', token);
}

async function apiFetch(url, options = {}, retry = true) {
  const headers = new Headers(options.headers || {});
  const token = gatewayToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);

  const res = await fetch(url, {...options, headers});
  if (res.status !== 401 || !retry) return res;

  const nextToken = prompt(t('gatewayAuthToken'));
  if (!nextToken) return res;
  setGatewayToken(nextToken);
  return apiFetch(url, options, false);
}

// ============================================================================
// UI 工具
// ============================================================================
function showError(message) {
  const el = document.getElementById('errorBanner');
  if (!message) {
    el.classList.remove('show');
    el.textContent = '';
    return;
  }
  el.textContent = message;
  el.classList.add('show');
}

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }[char]));
}

function toggleLanguage() {
  currentLang = currentLang === 'zh' ? 'en' : 'zh';
  document.documentElement.lang = currentLang;
  updateUIText();
}

function updateUIText() {
  document.title = t('title');
  document.getElementById('headerTitle').textContent = 'codex-gateway';
  document.getElementById('currentModelLabel').textContent = t('currentModel') + '：';
  document.getElementById('labelRequests').textContent = t('requestCount');
  document.getElementById('labelInputTokens').textContent = t('inputTokens');
  document.getElementById('labelOutputTokens').textContent = t('outputTokens');
  document.getElementById('usageReportTitle').textContent = t('usageReport');
  document.getElementById('resetStatsBtn').textContent = t('resetStats');
  document.getElementById('modelListTitle').textContent = t('modelList');
  document.getElementById('recentLogsTitle').textContent = t('recentLogs');
  const loadingEl = document.getElementById('modelLoading');
  if (loadingEl) loadingEl.textContent = t('loading');
  const noLogsEl = document.getElementById('noLogs');
  if (noLogsEl) noLogsEl.textContent = t('noLogs');
  document.getElementById('labelRemark').textContent = t('labelRemark');
  document.getElementById('labelProvider').textContent = t('labelProvider');
  document.getElementById('labelShowReasoning').textContent = t('labelShowReasoning');
  document.getElementById('labelModel').textContent = t('labelModel');
  document.getElementById('labelApiUrl').innerHTML = t('labelApiUrl') + ' <span id="apiUrlHint" class="muted-hint"></span>';
  document.getElementById('labelApiKey').innerHTML = t('labelApiKey') + '<span id="apiKeyHint" class="muted-hint"></span>';
  document.getElementById('labelSystemPrompt').textContent = t('labelSystemPrompt');
  document.getElementById('cancelBtn').textContent = t('cancel');
  document.getElementById('saveBtn').textContent = t('save');

  document.getElementById('reportRequestsLabel').textContent = t('totalRequests');
  document.getElementById('reportInputTokensLabel').textContent = t('inputTokens');
  document.getElementById('reportOutputTokensLabel').textContent = t('outputTokens');
  document.getElementById('reportTotalTokensLabel').textContent = t('totalTokens');

  updateProviderOptions();

  const showReasoningSelect = document.getElementById('fieldShowReasoning');
  if (showReasoningSelect && showReasoningSelect.options.length >= 2) {
    showReasoningSelect.options[0].textContent = t('optionNo');
    showReasoningSelect.options[1].textContent = t('optionYes');
  }

  document.getElementById('fieldRemark').placeholder = t('placeholderRemark');
  document.getElementById('fieldModel').placeholder = t('placeholderModel');
  document.getElementById('fieldApiUrl').placeholder = t('placeholderApiUrl');
  document.getElementById('fieldApiKey').placeholder = t('placeholderApiKey');
  document.getElementById('fieldSystemPrompt').placeholder = t('placeholderSystemPrompt');

  if (activeIndex < 0) {
    document.getElementById('currentModel').textContent = t('notSelected');
  }

  renderModels();
  loadLogs();

  const modalTitle = document.getElementById('modalTitle');
  if (modalTitle && document.getElementById('modelModal').classList.contains('show')) {
    modalTitle.textContent = document.getElementById('editIndex').value === '' ? t('addModel') : t('editModel');
  }

  updateReport();
}

// ============================================================================
// 模型列表
// ============================================================================
async function refreshModels() {
  try {
    const res = await apiFetch('/api/models');
    if (!res.ok) throw new Error('Failed to load models');
    const data = await res.json();
    models = data.models || [];
    activeIndex = data.active_index ?? -1;
    providers = data.providers || providers;
    updateProviderOptions();
    updateModelSuggestions();
    renderModels();
    updateStatus();
    showError('');
  } catch (e) {
    console.error(e);
    showError(e.message || 'Failed to load models');
  }
}

function renderModels() {
  const el = document.getElementById('modelList');
  if (!models.length) {
    el.innerHTML = `<div style="text-align:center;color:#888;padding:20px;">${t('noModels')}</div>`;
    return;
  }
  el.innerHTML = models.map((m, i) => `
    <div class="model-item ${i === activeIndex ? 'active' : ''}" role="option" aria-selected="${i === activeIndex}"
         tabindex="0" onclick="switchModel(${i})"
         onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();switchModel(${i});}">
      <span class="name">${escapeHtml(m.remark)}</span>
      <span class="model-tag">${escapeHtml(providerLabel(m.provider))}</span>
      <span class="model-tag">${escapeHtml(m.model)}</span>
      <div class="actions" onclick="event.stopPropagation()">
        <button class="btn btn-secondary btn-sm" onclick="showEditModal(${i})">${t('edit')}</button>
        <button class="btn btn-danger btn-sm" onclick="deleteModel(${i})">${t('delete')}</button>
      </div>
    </div>
  `).join('');
}

function updateStatus() {
  const dot = document.getElementById('statusDot');
  const text = document.getElementById('currentModel');
  if (activeIndex >= 0 && models[activeIndex]) {
    dot.className = 'status-dot active';
    text.textContent = models[activeIndex].remark + ' (' + models[activeIndex].model + ')';
  } else {
    dot.className = 'status-dot';
    text.textContent = t('notSelected');
  }
}

function providerLabel(provider) {
  return providers[provider]?.name || provider || 'OpenAI Compatible';
}

function updateProviderOptions() {
  const field = document.getElementById('fieldProvider');
  if (!field || !Object.keys(providers).length) return;
  const selected = field.value;
  const keys = Object.keys(providers);
  const cloudKeys = keys.filter(k => !isLocalProvider(k));
  const localKeys = keys.filter(k => isLocalProvider(k));
  let html = `<optgroup label="${escapeHtml(t('cloudService'))}">`;
  cloudKeys.forEach(key => {
    html += `<option value="${escapeHtml(key)}">${escapeHtml(providers[key].name)}</option>`;
  });
  html += `</optgroup><optgroup label="${escapeHtml(t('localModel'))}">`;
  localKeys.forEach(key => {
    html += `<option value="${escapeHtml(key)}">${escapeHtml(providers[key].name)}</option>`;
  });
  html += '</optgroup>';
  field.innerHTML = html;
  if (selected && keys.includes(selected)) field.value = selected;
}

function updateModelSuggestions() {
  const provider = document.getElementById('fieldProvider')?.value || 'deepseek';
  const list = document.getElementById('modelSuggestions');
  const presetModels = providers[provider]?.models || [];
  if (!list) return;
  list.innerHTML = presetModels.map(model => `<option value="${escapeHtml(model)}"></option>`).join('');
}

function onProviderChange() {
  const provider = document.getElementById('fieldProvider').value;
  const preset = providers[provider] || {};
  const modelField = document.getElementById('fieldModel');
  const apiField = document.getElementById('fieldApiUrl');
  const apiUrlHint = document.getElementById('apiUrlHint');
  const apiKeyHint = document.getElementById('apiKeyHint');
  const firstModel = (preset.models || [])[0];
  updateModelSuggestions();
  if (firstModel) modelField.value = firstModel;
  if (preset.default_api_base) apiField.value = preset.default_api_base;
  const isLocal = isLocalProvider(provider);
  if (apiUrlHint) apiUrlHint.textContent = isLocal ? t('apiUrlHintModifiable') : t('apiUrlHintFixed');
  if (apiKeyHint) apiKeyHint.textContent = isLocal ? t('apiKeyHintOptional') : t('apiKeyHintRequired');
}

async function switchModel(index) {
  try {
    const res = await apiFetch(`/api/switch/${index}`, { method: 'POST' });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Failed to switch model');
    activeIndex = index;
    renderModels();
    updateStatus();
    showError('');
  } catch (e) {
    console.error(e);
    showError(e.message || 'Failed to switch model');
  }
}

// ============================================================================
// 弹窗（含焦点管理）
// ============================================================================
let lastFocusedElement = null;

function openModal() {
  lastFocusedElement = document.activeElement;
  document.getElementById('modelModal').classList.add('show');
  document.getElementById('fieldRemark').focus();
}

function closeModal() {
  document.getElementById('modelModal').classList.remove('show');
  if (lastFocusedElement && typeof lastFocusedElement.focus === 'function') {
    lastFocusedElement.focus();
    lastFocusedElement = null;
  }
}

function trapModalFocus(event) {
  const overlay = document.getElementById('modelModal');
  if (!overlay.classList.contains('show') || event.key !== 'Tab') return;
  const focusable = overlay.querySelectorAll('button, input:not([type=hidden]), select, textarea');
  if (!focusable.length) return;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
}

function showAddModal() {
  document.getElementById('modalTitle').textContent = t('addModel');
  document.getElementById('editIndex').value = '';
  updateProviderOptions();
  const providerField = document.getElementById('fieldProvider');
  if (providers.deepseek) providerField.value = 'deepseek';
  updateModelSuggestions();
  onProviderChange();
  const defaultPreset = providers[providerField.value] || {};
  document.getElementById('fieldRemark').value = defaultPreset.name ? `${defaultPreset.name} Model` : '';
  document.getElementById('fieldModel').value = (defaultPreset.models || [])[0] || '';
  document.getElementById('fieldApiUrl').value = defaultPreset.default_api_base || '';
  document.getElementById('fieldApiKey').value = '';
  document.getElementById('fieldApiKey').placeholder = t('placeholderApiKey');
  document.getElementById('fieldSystemPrompt').value = '';
  document.getElementById('fieldShowReasoning').value = 'false';
  openModal();
}

function showEditModal(index) {
  const m = models[index];
  document.getElementById('modalTitle').textContent = t('editModel');
  document.getElementById('editIndex').value = index;
  updateProviderOptions();
  document.getElementById('fieldProvider').value = m.provider || 'generic';
  updateModelSuggestions();
  onProviderChange();
  document.getElementById('fieldRemark').value = m.remark;
  document.getElementById('fieldModel').value = m.model;
  document.getElementById('fieldApiUrl').value = m.api_url.replace('/v1/chat/completions', '');
  document.getElementById('fieldApiKey').value = '';
  document.getElementById('fieldApiKey').placeholder = m.api_key_display ? `${m.api_key_display} - ${t('keyUnchanged')}` : t('placeholderApiKey');
  const hint = document.getElementById('apiKeyHint');
  if (hint && m.api_key_set) hint.textContent = `（${t('keyUnchanged')}）`;
  document.getElementById('fieldSystemPrompt').value = m.system_prompt || '';
  document.getElementById('fieldShowReasoning').value = String(m.show_reasoning);
  openModal();
}

async function saveModel() {
  const idx = document.getElementById('editIndex').value;
  const provider = document.getElementById('fieldProvider').value;
  const isLocal = isLocalProvider(provider);
  const isEdit = idx !== '';
  const editingModel = isEdit ? models[Number(idx)] : null;
  const payload = {
    remark: document.getElementById('fieldRemark').value,
    model: document.getElementById('fieldModel').value,
    api_url: document.getElementById('fieldApiUrl').value,
    api_key: document.getElementById('fieldApiKey').value,
    provider: provider,
    system_prompt: document.getElementById('fieldSystemPrompt').value,
    show_reasoning: document.getElementById('fieldShowReasoning').value === 'true',
  };
  if (!payload.remark || !payload.model || !payload.api_url || (!isLocal && !isEdit && !payload.api_key) || (!isLocal && isEdit && !payload.api_key && !(editingModel && editingModel.api_key_set))) {
    alert(t('fillComplete'));
    return;
  }
  const providerModels = providers[payload.provider]?.models || [];
  if (providerModels.length && !providerModels.includes(payload.model)) {
    alert(t('modelNotInPreset'));
    return;
  }
  const url = idx === '' ? '/api/models' : `/api/models/${idx}`;
  const method = idx === '' ? 'POST' : 'PUT';
  try {
    const res = await apiFetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.error || t('saveFailed'));
    }
    closeModal();
    refreshModels();
    loadStats();
    showError('');
  } catch (e) {
    console.error(e);
    alert(e.message || t('saveFailed'));
  }
}

async function deleteModel(index) {
  if (!confirm(t('confirmDelete'))) return;
  try {
    const res = await apiFetch(`/api/models/${index}`, { method: 'DELETE' });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw new Error(data.error || t('deleteFailed'));
    }
    refreshModels();
    showError('');
  } catch (e) {
    console.error(e);
    alert(e.message || t('deleteFailed'));
  }
}

// ============================================================================
// 统计与日志
// ============================================================================
async function loadStats() {
  try {
    const res = await apiFetch('/api/stats');
    if (!res.ok) throw new Error('Failed to load stats');
    const data = await res.json();
    document.getElementById('statRequests').textContent = data.total_requests ?? 0;
    document.getElementById('statInputTokens').textContent = data.total_input_tokens ?? 0;
    document.getElementById('statOutputTokens').textContent = data.total_output_tokens ?? 0;
    updateReport();
  } catch (e) {
    console.error(e);
  }
}

function updateReport() {
  document.getElementById('reportRequests').textContent = document.getElementById('statRequests').textContent;
  document.getElementById('reportInputTokens').textContent = document.getElementById('statInputTokens').textContent;
  document.getElementById('reportOutputTokens').textContent = document.getElementById('statOutputTokens').textContent;
  const total = parseInt(document.getElementById('statInputTokens').textContent || 0) +
                parseInt(document.getElementById('statOutputTokens').textContent || 0);
  document.getElementById('reportTotalTokens').textContent = total.toLocaleString();
}

async function resetStats() {
  if (!confirm(t('confirmReset'))) return;
  try {
    const res = await apiFetch('/api/stats/reset', {method: 'POST'});
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || t('resetFailed'));
    loadStats();
    updateReport();
    alert(t('resetSuccess'));
  } catch (e) {
    alert(t('resetFailed'));
  }
}

async function loadLogs() {
  try {
    const res = await apiFetch('/api/logs');
    if (!res.ok) throw new Error('Failed to load logs');
    const data = await res.json();
    const el = document.getElementById('logList');
    if (!data.logs || !data.logs.length) {
      el.innerHTML = `<div style="text-align:center;color:#888;padding:20px;">${t('noLogs')}</div>`;
      return;
    }
    el.innerHTML = data.logs.map(l => `
      <div class="log-item ${l.error ? 'error' : ''}">
        <span class="log-time">${escapeHtml(l.time)}</span>
        <span class="log-model">${escapeHtml(l.model || '')}</span>
        <span class="log-msg">${escapeHtml(l.msg)}</span>
      </div>
    `).join('');
  } catch (e) {
    console.error(e);
  }
}

// ============================================================================
// 导入/导出
// ============================================================================
async function exportConfig() {
  try {
    const res = await apiFetch('/api/export');
    const data = await res.json();
    const blob = new Blob([JSON.stringify(data, null, 2)], {type: 'application/json'});
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `codex-gateway-config-${new Date().toISOString().slice(0,10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  } catch (e) {
    alert(t('exportFailed'));
  }
}

async function importConfig(fileInput) {
  const file = fileInput.files[0];
  if (!file) return;

  const reader = new FileReader();
  reader.onload = async (e) => {
    try {
      const data = JSON.parse(e.target.result);
      const apiKeys = {};
      if (data.models && data.models.length > 0) {
        const apiKey = prompt(t('enterApiKey'));
        if (apiKey === null) return;
        data.models.forEach((_, i) => apiKeys[i] = apiKey);
      }

      const res = await apiFetch('/api/import', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({data, api_keys: apiKeys})
      });
      const result = await res.json();
      alert(`${t('importSuccess')}: ${result.imported} ${t('models')}`);
      refreshModels();
      loadStats();
    } catch (e) {
      alert(`${t('importFailed')}: ${e.message}`);
    }
  };
  reader.readAsText(file);
  fileInput.value = '';
}

// ============================================================================
// 全局事件与初始化
// ============================================================================
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && document.getElementById('modelModal').classList.contains('show')) {
    closeModal();
    return;
  }
  trapModalFocus(event);
});

refreshModels();
loadStats();
updateReport();
loadLogs();
setInterval(loadLogs, 5000);
