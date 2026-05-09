const API_BASE = window.location.protocol === "file:" ? "http://127.0.0.1:8787" : "";

const defaultState = {
  profile: {
    name: "林青",
    title: "增长顾问 / 企业 AI 转型服务",
    summary:
      "我帮助中小企业把销售资料、案例和知识沉淀成 AI 销售分身，让客户更快理解价值，让销售更快识别高意向机会。",
    knowledge:
      "服务包括 AI 销售名片、企业知识库问答、客户意向评分、销售跟进建议。适合 ToB 服务、咨询顾问、招商加盟、教育培训、房产家装、医美大健康等高客单价销售场景。第一版通常 2-4 周上线，费用根据资料量、页面定制、后台功能和模型调用量评估。案例：帮助一家招商公司把 40 页项目介绍整理成 AI 问答页，销售能看到客户问了价格、加盟条件和城市保护政策，跟进优先级更清楚。",
    values: [
      "把复杂业务资料整理成客户听得懂的介绍",
      "让客户通过提问理解服务、案例、流程和费用",
      "自动记录客户兴趣点，帮助销售优先跟进高意向客户",
    ],
  },
  files: [],
  leads: {},
  selectedLead: "张总｜制造业老板",
};

let state = loadLocalState();
let activeLead = state.selectedLead;
let apiOnline = false;
let currentSource = "direct";
let activeCardId = state.activeCardId || "default";
let appMode = "admin";
let adminToken = sessionStorage.getItem("ai-card-admin-token") || "";

const prompts = [
  "你们适合什么类型客户？",
  "第一版大概怎么收费？",
  "有没有类似案例？",
  "客户问过什么我能看到吗？",
  "上线周期通常多久？",
];

const els = {
  pageTitle: document.querySelector("#page-title"),
  navItems: document.querySelectorAll(".nav-item"),
  views: document.querySelectorAll(".view"),
  leadCount: document.querySelector("#lead-count"),
  hotCount: document.querySelector("#hot-count"),
  avatar: document.querySelector("#avatar"),
  profileName: document.querySelector("#profile-name"),
  profileTitle: document.querySelector("#profile-title"),
  profileSummary: document.querySelector("#profile-summary"),
  valueList: document.querySelector("#value-list"),
  quickPrompts: document.querySelector("#quick-prompts"),
  chatLog: document.querySelector("#chat-log"),
  chatForm: document.querySelector("#chat-form"),
  chatMessage: document.querySelector("#chat-message"),
  visitorSelect: document.querySelector("#visitor-select"),
  profileForm: document.querySelector("#profile-form"),
  inputName: document.querySelector("#input-name"),
  inputTitle: document.querySelector("#input-title"),
  inputSummary: document.querySelector("#input-summary"),
  inputKnowledge: document.querySelector("#input-knowledge"),
  fileInput: document.querySelector("#file-input"),
  fileList: document.querySelector("#file-list"),
  clientMaterials: document.querySelector("#client-materials"),
  leadList: document.querySelector("#lead-list"),
  leadDetail: document.querySelector("#lead-detail"),
  resetData: document.querySelector("#reset-data"),
  bookCall: document.querySelector("#book-call"),
  addWechat: document.querySelector("#add-wechat"),
  shareVisitor: document.querySelector("#share-visitor"),
  shareSource: document.querySelector("#share-source"),
  shareLink: document.querySelector("#share-link"),
  copyShareLink: document.querySelector("#copy-share-link"),
  exportLeads: document.querySelector("#export-leads"),
  cardSelect: document.querySelector("#card-select"),
  newCard: document.querySelector("#new-card"),
  contactModal: document.querySelector("#contact-modal"),
  contactForm: document.querySelector("#contact-form"),
  closeContact: document.querySelector("#close-contact"),
  contactName: document.querySelector("#contact-name"),
  contactPhone: document.querySelector("#contact-phone"),
  contactNeed: document.querySelector("#contact-need"),
  contactTime: document.querySelector("#contact-time"),
  adminLoginModal: document.querySelector("#admin-login-modal"),
  adminLoginForm: document.querySelector("#admin-login-form"),
  adminPassword: document.querySelector("#admin-password"),
  adminLoginError: document.querySelector("#admin-login-error"),
  profileSaveStatus: document.querySelector("#profile-save-status"),
  fileUploadStatus: document.querySelector("#file-upload-status"),
};

init();

async function init() {
  applyUrlParams();
  bindEvents();
  if (appMode === "admin" && !adminToken) {
    showAdminLogin();
    renderAll();
    return;
  }
  await syncFromApi();
  applyUrlParams();
  await applyUrlCard();
  applyUrlParams();
  hydrateLead(activeLead);
  await recordVisit();
  renderAll();
}

function bindEvents() {
  els.navItems.forEach((item) => {
    item.addEventListener("click", () => switchView(item.dataset.view));
  });

  els.quickPrompts.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    askQuestion(button.dataset.question || button.textContent);
  });

  els.clientMaterials.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-question]");
    if (!button) return;
    askQuestion(button.dataset.question);
  });

  els.chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = els.chatMessage.value.trim();
    if (!text) return;
    askQuestion(text);
    els.chatMessage.value = "";
  });

  els.visitorSelect.addEventListener("change", () => {
    activeLead = els.visitorSelect.value;
    state.selectedLead = activeLead;
    hydrateLead(activeLead);
    saveLocalState();
    renderAll();
  });

  els.shareVisitor.addEventListener("input", renderShareLink);
  els.shareSource.addEventListener("change", renderShareLink);
  els.copyShareLink.addEventListener("click", copyShareLink);
  els.cardSelect.addEventListener("change", switchCard);
  els.newCard.addEventListener("click", createCard);
  els.exportLeads.addEventListener("click", exportLeadsCsv);

  els.profileForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const profile = {
      name: els.inputName.value.trim() || defaultState.profile.name,
      title: els.inputTitle.value.trim() || defaultState.profile.title,
      summary: els.inputSummary.value.trim() || defaultState.profile.summary,
      knowledge: els.inputKnowledge.value.trim() || defaultState.profile.knowledge,
    };

    if (apiOnline) {
      els.profileSaveStatus.textContent = "保存中...";
      const next = await apiRequest("/api/profile", {
        method: "PUT",
        admin: true,
        body: { ...profile, cardId: activeCardId },
      });
      if (!next) {
        els.profileSaveStatus.textContent = "保存失败，请确认已登录后台并刷新重试。";
        return;
      }
      state = next;
      els.profileSaveStatus.textContent = "已保存。";
    } else {
      els.profileSaveStatus.textContent = "后端未连接，无法保存到服务器。请确认已启动 zsh start-python.sh。";
      return;
    }
    renderAll();
  });

  els.fileInput.addEventListener("change", async () => {
    const files = Array.from(els.fileInput.files);
    els.fileUploadStatus.textContent = files.length ? "上传中..." : "";
    for (const file of files) {
      const filePayload = await readFilePayload(file);
      if (filePayload.error) {
        els.fileUploadStatus.textContent = filePayload.error;
        continue;
      }
      const payload = {
        name: file.name,
        size: file.size,
        type: file.type || "未知类型",
        ...filePayload,
      };

      if (apiOnline) {
        const next = await apiRequest("/api/assets", {
          method: "POST",
          admin: true,
          body: { ...payload, cardId: activeCardId },
        });
        if (!next) {
          els.fileUploadStatus.textContent = "上传失败，请确认已登录后台、文件大小不超过限制。";
          continue;
        }
        state = next;
        els.fileUploadStatus.textContent = "资料已上传。";
      } else {
        els.fileUploadStatus.textContent = "后端未连接，无法上传到服务器。请确认已启动 zsh start-python.sh。";
        continue;
      }
    }
    els.fileInput.value = "";
    renderAll();
  });

  els.leadList.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-lead]");
    if (!button) return;
    activeLead = button.dataset.lead;
    state.selectedLead = activeLead;
    els.visitorSelect.value = activeLead;
    hydrateLead(activeLead);
    saveLocalState();
    renderAll();
  });

  els.bookCall.addEventListener("click", () => {
    openContactModal();
  });

  els.addWechat.addEventListener("click", () => {
    openContactModal("加微信");
  });

  els.closeContact.addEventListener("click", closeContactModal);
  els.contactModal.addEventListener("click", (event) => {
    if (event.target === els.contactModal) closeContactModal();
  });
  els.contactForm.addEventListener("submit", submitContact);
  els.adminLoginForm.addEventListener("submit", submitAdminLogin);

  els.resetData.addEventListener("click", async () => {
    if (apiOnline) {
      const next = await apiRequest("/api/reset", { method: "POST", admin: true });
      if (next) state = next;
    } else {
      state = structuredClone(defaultState);
      saveLocalState();
    }
    activeLead = state.selectedLead;
    hydrateLead(activeLead);
    renderAll();
  });
}

async function syncFromApi() {
  const next = await apiRequest(
    appMode === "admin" ? "/api/state?mode=admin" : "/api/state",
    { method: "GET", admin: appMode === "admin" },
    false,
  );
  if (next) {
    apiOnline = true;
    state = next;
    activeCardId = state.activeCardId || activeCardId;
    activeLead = state.selectedLead;
    saveLocalState();
  }
}

async function apiRequest(path, options = {}, showError = true) {
  try {
    const headers = { "Content-Type": "application/json" };
    if (options.admin && adminToken) headers["X-Admin-Token"] = adminToken;
    const response = await fetch(`${API_BASE}${path}`, {
      method: options.method || "GET",
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
    if (response.status === 401 && appMode === "admin") {
      adminToken = "";
      sessionStorage.removeItem("ai-card-admin-token");
      showAdminLogin("密码已失效，请重新登录。");
      return null;
    }
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    apiOnline = true;
    return response.json();
  } catch (error) {
    apiOnline = false;
    if (showError) console.warn("API unavailable, using local fallback.", error);
    return null;
  }
}

function switchView(viewName) {
  els.navItems.forEach((item) => {
    item.classList.toggle("active", item.dataset.view === viewName);
  });
  els.views.forEach((view) => {
    const isActive = view.id === `${viewName}-view`;
    view.classList.toggle("active", isActive);
    if (isActive) els.pageTitle.textContent = view.dataset.title;
  });
}

function renderAll() {
  applyMode();
  renderCardOptions();
  renderVisitorOptions();
  renderProfile();
  renderPrompts();
  renderChat();
  renderClientMaterials();
  renderFiles();
  renderLeads();
  renderDetail();
  renderCounters();
  renderShareLink();
}

function applyMode() {
  document.body.dataset.mode = appMode;
  document.body.dataset.adminLocked = appMode === "admin" && !adminToken ? "true" : "false";
  if (appMode === "client") {
    els.views.forEach((view) => view.classList.toggle("active", view.id === "card-view"));
    els.navItems.forEach((item) => item.classList.toggle("active", item.dataset.view === "card"));
    els.pageTitle.textContent = "AI 名片";
  }
}

function showAdminLogin(message = "") {
  els.adminLoginError.textContent = message;
  els.adminLoginModal.hidden = false;
  document.body.dataset.adminLocked = "true";
  setTimeout(() => els.adminPassword.focus(), 0);
}

function hideAdminLogin() {
  els.adminLoginModal.hidden = true;
  document.body.dataset.adminLocked = "false";
}

async function submitAdminLogin(event) {
  event.preventDefault();
  const password = els.adminPassword.value.trim();
  if (!password) return;
  const result = await apiRequest(
    "/api/admin-login",
    { method: "POST", body: { password } },
    false,
  );
  if (!result?.token) {
    showAdminLogin("密码不正确。");
    return;
  }
  adminToken = result.token;
  sessionStorage.setItem("ai-card-admin-token", adminToken);
  els.adminPassword.value = "";
  hideAdminLogin();
  await syncFromApi();
  hydrateLead(activeLead);
  renderAll();
}

function renderCardOptions() {
  const cards = state.cardList || [{ id: activeCardId, name: state.profile?.name || "默认名片" }];
  els.cardSelect.innerHTML = cards
    .map((card) => `<option value="${escapeAttr(card.id)}">${escapeHtml(card.name)}</option>`)
    .join("");
  els.cardSelect.value = activeCardId;
}

function renderVisitorOptions() {
  const demoVisitors = ["张总｜制造业老板", "王经理｜教育机构", "陈总｜招商加盟"];
  const visitors = unique([activeLead, ...demoVisitors, ...Object.keys(state.leads || {})]);
  els.visitorSelect.innerHTML = visitors
    .map((visitor) => `<option value="${escapeAttr(visitor)}">${escapeHtml(visitor)}</option>`)
    .join("");
  els.visitorSelect.value = activeLead;
}

function renderProfile() {
  const { profile } = state;
  els.avatar.textContent = profile.name.slice(0, 1);
  els.profileName.textContent = profile.name;
  els.profileTitle.textContent = profile.title;
  els.profileSummary.textContent = profile.summary;
  els.inputName.value = profile.name;
  els.inputTitle.value = profile.title;
  els.inputSummary.value = profile.summary;
  els.inputKnowledge.value = profile.knowledge;

  els.valueList.innerHTML = profile.values
    .map(
      (value) => `
        <div class="value-item">
          <span class="value-icon">✓</span>
          <span>${escapeHtml(value)}</span>
        </div>
      `,
    )
    .join("");
}

function renderPrompts() {
  els.quickPrompts.innerHTML = prompts
    .map((prompt) => `<button type="button">${escapeHtml(prompt)}</button>`)
    .join("");
}

function renderChat() {
  const lead = hydrateLead(activeLead);
  if (!lead.messages.length) {
    lead.messages.push({
      role: "ai",
      text: `你好，我是${state.profile.name}的 AI 分身。我会先用简单的话介绍自己和业务：${state.profile.summary} 你可以直接问我适合谁、怎么落地、案例、费用和周期。`,
      time: formatTime(),
    });
    saveLocalState();
  }

  els.chatLog.innerHTML = lead.messages
    .map(
      (message) => `
        <div class="message ${message.role}">
          ${escapeHtml(message.text)}
          ${message.sources ? renderSources(message.sources) : ""}
          <small>${escapeHtml(message.time)}</small>
        </div>
      `,
    )
    .join("");
  els.chatLog.scrollTop = els.chatLog.scrollHeight;
}

function renderClientMaterials() {
  const uploadedFiles = (state.files || []).slice(0, 4).map((file) => ({
    title: file.name,
    meta: `${assetStatusLabel(file.status)} · ${formatSize(file.size || 0)}`,
    question: `请介绍资料《${file.name}》里的重点内容。`,
  }));
  const defaultMaterials = [
    {
      title: "业务介绍",
      meta: "一句话看懂能解决什么问题",
      question: "请先介绍一下你的业务和核心价值。",
    },
    {
      title: "适合客户",
      meta: "判断我是不是目标客户",
      question: "你们适合什么类型客户？",
    },
    {
      title: "案例与效果",
      meta: "了解是否有类似场景",
      question: "有没有类似案例？效果如何？",
    },
    {
      title: "费用与周期",
      meta: "了解预算和上线时间",
      question: "第一版大概怎么收费？上线周期多久？",
    },
  ];
  const materials = uploadedFiles.length ? uploadedFiles : defaultMaterials;
  els.clientMaterials.innerHTML = `
    <div class="materials-title">
      <h3>业务资料</h3>
      <span>${uploadedFiles.length ? "已接入资料库" : "快速了解"}</span>
    </div>
    <div class="material-grid">
      ${materials
        .map(
          (item) => `
            <button type="button" class="material-card" data-question="${escapeAttr(item.question)}">
              <strong>${escapeHtml(item.title)}</strong>
              <span>${escapeHtml(item.meta)}</span>
            </button>
          `,
        )
        .join("")}
    </div>
  `;
}

function renderSources(sources) {
  if (!sources.length) return "";
  return `<div class="source-list">${sources
    .map((source) => `<span>${escapeHtml(source.title)}</span>`)
    .join("")}</div>`;
}

function renderFiles() {
  if (!state.files.length) {
    els.fileList.innerHTML = `<div class="file-row"><span>暂无资料</span><span>等待上传</span></div>`;
    return;
  }

  els.fileList.innerHTML = state.files
    .map(
      (file) => `
        <div class="file-row">
          <span>${escapeHtml(file.name)}</span>
          <span>${escapeHtml(assetStatusLabel(file.status))} · ${formatSize(file.size)}</span>
        </div>
      `,
    )
    .join("");
}

function renderLeads() {
  const leads = getSortedLeads();
  els.leadList.innerHTML = leads
    .map((lead) => {
      const scoreClass = lead.score >= 75 ? "" : lead.score >= 45 ? "medium" : "low";
      return `
        <article class="lead-card ${lead.name === activeLead ? "active" : ""}">
          <button type="button" data-lead="${escapeAttr(lead.name)}">
            <div class="lead-meta">
              <strong>${escapeHtml(lead.name)}</strong>
              <span class="score ${scoreClass}">${lead.score}</span>
            </div>
            <div class="lead-submeta">
              <span>${escapeHtml(sourceLabel(lead.source || "direct"))}</span>
              <span>${lead.visits || 0} 次访问</span>
            </div>
            <div class="tag-row">
              ${lead.tags.slice(0, 3).map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("")}
            </div>
          </button>
        </article>
      `;
    })
    .join("");
}

function renderDetail() {
  const lead = state.leads[activeLead];
  if (!lead) {
    els.leadDetail.innerHTML = "选择一位访客查看意向分析。";
    return;
  }

  const userQuestions = lead.messages.filter((message) => message.role === "user");
  const fallbackNextAction =
    lead.score >= 75
      ? "24 小时内主动跟进，重点提供案例、费用区间和落地路径。"
      : lead.score >= 45
        ? "发送一页式方案，引导客户明确预算、周期和决策人。"
        : "先用行业案例培养兴趣，避免过早报价。";
  const insight = lead.aiInsight || {
    probability: lead.score,
    level: lead.score >= 75 ? "高意向" : lead.score >= 45 ? "中意向" : "低意向",
    tags: lead.tags || [],
    summary: "暂无 AI 洞察，当前显示规则评分。",
    nextAction: fallbackNextAction,
    risks: [],
    source: "rules",
  };

  els.leadDetail.innerHTML = `
    <div class="detail-block">
      <h2>${escapeHtml(lead.name)}</h2>
      <div class="score-row">
        <span class="score ${insight.probability >= 75 ? "" : insight.probability >= 45 ? "medium" : "low"}">${insight.probability}</span>
        <span>${escapeHtml(insight.level || "低意向")}</span>
        <span class="tag">${apiOnline ? "后端已连接" : "本地演示模式"}</span>
        <span class="tag">${insight.source === "ai" ? "AI 分析" : "规则分析"}</span>
        <span class="tag">${escapeHtml(sourceLabel(lead.source || "direct"))}</span>
        <span class="tag">${lead.visits || 0} 次访问</span>
      </div>
    </div>
    <div class="detail-block">
      <h3>成交洞察</h3>
      <p>${escapeHtml(insight.summary || "暂无洞察")}</p>
    </div>
    <div class="detail-block">
      <h3>客户关注点</h3>
      <div class="tag-row">
        ${
          insight.tags?.length
            ? insight.tags.map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("")
            : lead.tags.length
              ? lead.tags.map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("")
              : "<span class='tag'>尚未形成关注点</span>"
        }
      </div>
    </div>
    <div class="detail-block">
      <h3>联系方式</h3>
      ${
        lead.contact
          ? `<div class="question-list">
              <div>姓名：${escapeHtml(lead.contact.name || "-")}</div>
              <div>电话/微信：${escapeHtml(lead.contact.phone || "-")}</div>
              <div>需求：${escapeHtml(lead.contact.need || "-")}</div>
              <div>期望时间：${escapeHtml(lead.contact.preferredTime || "-")}</div>
            </div>`
          : `<p>客户暂未留资。</p>`
      }
    </div>
    <div class="detail-block">
      <h3>客户问题</h3>
      <div class="question-list">
        ${
          userQuestions.length
            ? userQuestions.map((message) => `<div>${escapeHtml(message.text)}</div>`).join("")
            : "<div>暂无提问</div>"
        }
      </div>
    </div>
    <div class="detail-block">
      <h3>AI 跟进建议</h3>
      <p>${escapeHtml(insight.nextAction || fallbackNextAction)}</p>
    </div>
    <div class="detail-block">
      <h3>风险提示</h3>
      <div class="question-list">
        ${
          insight.risks?.length
            ? insight.risks.map((item) => `<div>${escapeHtml(item)}</div>`).join("")
            : "<div>暂无明显风险</div>"
        }
      </div>
    </div>
    <div class="detail-block">
      <h3>行为记录</h3>
      <div class="question-list">
        ${
          lead.actions?.length
            ? lead.actions.map((item) => `<div>${escapeHtml(item.time)} · ${escapeHtml(item.action)}</div>`).join("")
            : "<div>暂无行为记录</div>"
        }
      </div>
    </div>
  `;
}

function renderCounters() {
  const leads = Object.values(state.leads);
  els.leadCount.textContent = leads.length;
  els.hotCount.textContent = leads.filter((lead) => lead.score >= 75).length;
}

async function askQuestion(text) {
  if (apiOnline) {
    const result = await apiRequest("/api/chat", {
      method: "POST",
      body: { cardId: activeCardId, visitor: activeLead, source: currentSource, message: text },
    });
    if (result?.state) {
      state = result.state;
      saveLocalState();
      renderAll();
      return;
    }
  }

  const lead = hydrateLead(activeLead);
  lead.messages.push({ role: "user", text, time: formatTime() });
  updateLeadIntent(lead, text);
  lead.messages.push({
    role: "ai",
    text: generateLocalReply(text),
    time: formatTime(),
    sources: [{ title: "本地知识库", snippet: state.profile.knowledge.slice(0, 120) }],
  });
  lead.lastActiveAt = new Date().toISOString();
  saveLocalState();
  renderAll();
}

async function recordAction(action) {
  if (apiOnline) {
    const next = await apiRequest("/api/events", {
      method: "POST",
      body: { cardId: activeCardId, visitor: activeLead, source: currentSource, action },
    });
    if (next) {
      state = next;
      saveLocalState();
      renderAll();
      return;
    }
  }

  const lead = hydrateLead(activeLead);
  lead.actions.push({ action, time: formatTime() });
  lead.tags = unique([...lead.tags, action.includes("微信") ? "加微信" : "预约沟通"]);
  lead.score = Math.min(100, lead.score + 18);
  lead.lastActiveAt = new Date().toISOString();
  saveLocalState();
  renderAll();
}

function openContactModal(defaultNeed = "") {
  const lead = hydrateLead(activeLead);
  els.contactName.value = lead.contact?.name || activeLead.split("｜")[0] || "";
  els.contactPhone.value = lead.contact?.phone || "";
  els.contactNeed.value = lead.contact?.need || defaultNeed || "";
  els.contactTime.value = lead.contact?.preferredTime || "";
  els.contactModal.hidden = false;
  setTimeout(() => els.contactPhone.focus(), 0);
}

function closeContactModal() {
  els.contactModal.hidden = true;
}

async function submitContact(event) {
  event.preventDefault();
  const contact = {
    name: els.contactName.value.trim(),
    phone: els.contactPhone.value.trim(),
    need: els.contactNeed.value.trim(),
    preferredTime: els.contactTime.value.trim(),
  };
  if (!contact.name || !contact.phone) return;

  if (apiOnline) {
    const next = await apiRequest("/api/contact", {
      method: "POST",
      body: { cardId: activeCardId, visitor: activeLead, source: currentSource, contact },
    });
    if (next) {
      state = next;
      saveLocalState();
      closeContactModal();
      renderAll();
      return;
    }
  }

  const lead = hydrateLead(activeLead);
  lead.contact = { ...contact, submittedAt: new Date().toISOString() };
  lead.actions.push({ action: "提交预约留资", time: formatTime() });
  lead.tags = unique([...lead.tags, "已留资", contact.need ? "明确需求" : "预约沟通"]);
  lead.score = Math.min(100, lead.score + 28);
  saveLocalState();
  closeContactModal();
  renderAll();
}

async function recordVisit() {
  const key = `ai-card-visit-${activeLead}-${currentSource}`;
  if (sessionStorage.getItem(key)) return;
  sessionStorage.setItem(key, "1");

  if (apiOnline) {
    const next = await apiRequest("/api/events", {
      method: "POST",
      body: { cardId: activeCardId, visitor: activeLead, source: currentSource, action: "页面访问" },
    });
    if (next) {
      state = next;
      saveLocalState();
      return;
    }
  }

  const lead = hydrateLead(activeLead);
  lead.source = currentSource;
  lead.visits = (lead.visits || 0) + 1;
  lead.actions.push({ action: "页面访问", time: formatTime() });
  lead.score = Math.min(100, lead.score + 3);
  lead.lastActiveAt = new Date().toISOString();
  saveLocalState();
}

function applyUrlParams() {
  const params = new URLSearchParams(window.location.search);
  const mode = params.get("mode");
  const visitor = params.get("visitor") || params.get("lead");
  const source = params.get("source");
  const card = params.get("card");
  appMode = mode === "client" ? "client" : "admin";
  if (visitor) {
    activeLead = visitor.trim();
    state.selectedLead = activeLead;
  }
  if (card) {
    activeCardId = card.trim();
    state.activeCardId = activeCardId;
  }
  currentSource = source?.trim() || currentSource || "direct";
}

async function applyUrlCard() {
  const params = new URLSearchParams(window.location.search);
  const card = params.get("card");
  if (!apiOnline || !card || card === state.activeCardId) return;
  const next = await apiRequest("/api/active-card", {
    method: "POST",
    admin: true,
    body: { cardId: card },
  });
  if (next) {
    state = next;
    activeCardId = state.activeCardId || card;
    activeLead = state.selectedLead;
    saveLocalState();
  }
}

function renderShareLink() {
  const visitor = els.shareVisitor.value.trim() || "李总｜微信转发";
  const source = els.shareSource.value || "wechat";
  const base =
    window.location.protocol === "file:"
      ? "http://127.0.0.1:8787/"
      : `${window.location.origin}${window.location.pathname}`;
  const url = new URL(base);
  url.searchParams.set("mode", "client");
  url.searchParams.set("card", activeCardId);
  url.searchParams.set("visitor", visitor);
  url.searchParams.set("source", source);
  els.shareLink.value = url.toString();
}

async function exportLeadsCsv() {
  if (!apiOnline || !adminToken) return;
  const response = await fetch(`${API_BASE}/api/leads.csv`, {
    headers: { "X-Admin-Token": adminToken },
  });
  if (!response.ok) {
    showAdminLogin("请先登录后台。");
    return;
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "leads.csv";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

async function switchCard() {
  const cardId = els.cardSelect.value;
  if (!cardId || cardId === activeCardId) return;
  activeCardId = cardId;
  if (apiOnline) {
    const next = await apiRequest("/api/active-card", {
      method: "POST",
      admin: true,
      body: { cardId },
    });
    if (next) {
      state = next;
      activeCardId = state.activeCardId || cardId;
      activeLead = state.selectedLead;
      saveLocalState();
      renderAll();
      return;
    }
  }
  renderAll();
}

async function createCard() {
  const name = prompt("请输入新 AI 名片名称", "新的 AI 名片");
  if (!name) return;
  if (apiOnline) {
    const next = await apiRequest("/api/cards", {
      method: "POST",
      admin: true,
      body: { name },
    });
    if (next) {
      state = next;
      activeCardId = state.activeCardId;
      activeLead = state.selectedLead;
      saveLocalState();
      renderAll();
    }
  }
}

async function copyShareLink() {
  renderShareLink();
  try {
    await navigator.clipboard.writeText(els.shareLink.value);
    els.copyShareLink.textContent = "已复制";
    setTimeout(() => {
      els.copyShareLink.textContent = "复制";
    }, 1200);
  } catch {
    els.shareLink.select();
  }
}

function generateLocalReply(question) {
  const normalized = question.toLowerCase();
  if (/(收费|价格|多少钱|预算|费用)/.test(normalized)) {
    return "费用会根据资料量、页面定制、后台功能和模型调用量评估。第一版建议先跑通资料整理、AI 问答、客户记录和意向评分。";
  }
  if (/(案例|客户|效果|成功)/.test(normalized)) {
    return "可以参考招商类业务：把长篇项目介绍变成 AI 问答页，客户问过什么、关注什么，销售后台都能看到。";
  }
  if (/(周期|多久|上线|开发)/.test(normalized)) {
    return "通常第一版 2-4 周可以上线，复杂 CRM、企微打通、视频理解可以放到第二阶段。";
  }
  if (/(适合|行业|谁用|场景)/.test(normalized)) {
    return "最适合高客单价、需要解释信任的销售场景，比如 ToB 服务、咨询顾问、招商加盟、教育培训、房产家装、医美大健康。";
  }
  if (/(看到|记录|后台|问题|洞察)/.test(normalized)) {
    return "可以看到客户打开、提问、点击预约、点击加微信等行为，并形成意向评分和跟进建议。";
  }
  return `基于当前知识库，我可以先这样回答：${state.profile.knowledge.slice(0, 140)}。`;
}

function updateLeadIntent(lead, text) {
  const rules = [
    { pattern: /(收费|价格|多少钱|预算|费用)/, tag: "关注价格", score: 18 },
    { pattern: /(案例|客户|效果|成功)/, tag: "关注案例", score: 16 },
    { pattern: /(周期|多久|上线|开发)/, tag: "关注周期", score: 12 },
    { pattern: /(适合|行业|谁用|场景)/, tag: "确认适配", score: 10 },
    { pattern: /(合同|付款|发票|交付)/, tag: "进入采购", score: 22 },
    { pattern: /(微信|电话|联系|预约)/, tag: "想要沟通", score: 25 },
  ];

  let addedScore = 6;
  rules.forEach((rule) => {
    if (rule.pattern.test(text)) {
      lead.tags = unique([...lead.tags, rule.tag]);
      addedScore += rule.score;
    }
  });
  lead.score = Math.min(100, lead.score + addedScore);
}

function hydrateLead(name) {
  if (!state.leads[name]) {
    state.leads[name] = {
      name,
      score: 12,
      tags: ["新访客"],
      source: currentSource,
      visits: 0,
      contact: null,
      messages: [],
      actions: [],
      createdAt: new Date().toISOString(),
      lastActiveAt: new Date().toISOString(),
    };
  }
  state.leads[name].source = state.leads[name].source || currentSource;
  state.leads[name].visits = state.leads[name].visits || 0;
  state.leads[name].actions = state.leads[name].actions || [];
  return state.leads[name];
}

function getSortedLeads() {
  return Object.values(state.leads).sort((a, b) => b.score - a.score);
}

function extractValues(text) {
  const sentences = text
    .split(/[。；;\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
  return sentences.length ? sentences.slice(0, 3) : defaultState.profile.values;
}

function chunkText(text) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (!clean) return [];
  const chunks = [];
  for (let start = 0; start < clean.length; start += 900) {
    chunks.push(clean.slice(start, start + 1100));
  }
  return chunks.slice(0, 80);
}

async function readFilePayload(file) {
  const maxSize = 12 * 1024 * 1024;
  if (file.size > maxSize) {
    return { error: `文件 ${file.name} 超过 12MB，当前 MVP 请先上传较小文件或转成文本。` };
  }
  const textTypes = [
    "text/",
    "application/json",
    "application/xml",
    "application/javascript",
    "application/x-javascript",
  ];
  const isText = textTypes.some((type) => file.type.startsWith(type) || file.type === type);
  const textExt = /\.(txt|md|csv|json|html|css|js|xml)$/i.test(file.name);
  if (isText || textExt) {
    return { text: (await file.text()).slice(0, 60000) };
  }
  return { contentBase64: await readFileBase64(file) };
}

function readFileBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result || "");
      resolve(result.includes(",") ? result.split(",").pop() : result);
    };
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

function loadLocalState() {
  const stored = localStorage.getItem("ai-card-mvp-state");
  if (!stored) return structuredClone(defaultState);
  try {
    return { ...structuredClone(defaultState), ...JSON.parse(stored) };
  } catch {
    return structuredClone(defaultState);
  }
}

function saveLocalState() {
  localStorage.setItem("ai-card-mvp-state", JSON.stringify(state));
}

function formatTime() {
  return new Date().toLocaleTimeString("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatSize(size) {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / 1024 / 1024).toFixed(1)} MB`;
}

function sourceLabel(source) {
  const labels = {
    wechat: "微信",
    qrcode: "二维码",
    coze: "Coze",
    campaign: "活动",
    direct: "直接访问",
  };
  return labels[source] || source || "直接访问";
}

function assetStatusLabel(status) {
  const labels = {
    ready: "已入库",
    pending_parser: "待解析",
    failed_parser: "解析失败",
  };
  return labels[status] || "待解析";
}

function unique(items) {
  return Array.from(new Set(items));
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function escapeAttr(value) {
  return escapeHtml(value).replaceAll("`", "&#096;");
}
