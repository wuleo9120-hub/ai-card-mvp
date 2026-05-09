const http = require("http");
const fs = require("fs");
const path = require("path");

const PORT = Number(process.env.PORT || 8787);
const ROOT = __dirname;
const DATA_DIR = path.join(ROOT, "data");
const DB_PATH = path.join(DATA_DIR, "db.json");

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

const mimeTypes = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".md": "text/markdown; charset=utf-8",
};

ensureDb();

const server = http.createServer(async (req, res) => {
  try {
    setCommonHeaders(res);

    if (req.method === "OPTIONS") {
      res.writeHead(204);
      res.end();
      return;
    }

    const url = new URL(req.url, `http://${req.headers.host}`);
    if (url.pathname.startsWith("/api/")) {
      await handleApi(req, res, url);
      return;
    }

    serveStatic(res, url.pathname);
  } catch (error) {
    sendJson(res, 500, { error: error.message });
  }
});

if (require.main === module) {
  server.listen(PORT, "127.0.0.1", () => {
    console.log(`AI card MVP running at http://127.0.0.1:${PORT}`);
  });
}

async function handleApi(req, res, url) {
  if (req.method === "GET" && url.pathname === "/api/state") {
    sendJson(res, 200, readDb());
    return;
  }

  if (req.method === "PUT" && url.pathname === "/api/profile") {
    const body = await readJson(req);
    const db = readDb();
    db.profile = {
      ...db.profile,
      name: cleanText(body.name) || defaultState.profile.name,
      title: cleanText(body.title) || defaultState.profile.title,
      summary: cleanText(body.summary) || defaultState.profile.summary,
      knowledge: cleanText(body.knowledge) || defaultState.profile.knowledge,
    };
    db.profile.values = extractValues(db.profile.knowledge);
    writeDb(db);
    sendJson(res, 200, db);
    return;
  }

  if (req.method === "POST" && url.pathname === "/api/assets") {
    const body = await readJson(req, 4 * 1024 * 1024);
    const db = readDb();
    const asset = {
      id: `asset_${Date.now()}`,
      name: cleanText(body.name) || "未命名资料",
      size: Number(body.size || 0),
      type: cleanText(body.type) || "未知类型",
      text: cleanText(body.text || "").slice(0, 60000),
      chunks: chunkText(cleanText(body.text || "")),
      status: body.text ? "ready" : "pending_parser",
      addedAt: new Date().toLocaleString("zh-CN"),
    };
    db.files = [asset, ...db.files].slice(0, 20);
    writeDb(db);
    sendJson(res, 200, db);
    return;
  }

  if (req.method === "POST" && url.pathname === "/api/chat") {
    const body = await readJson(req);
    const db = readDb();
    const visitor = cleanText(body.visitor) || db.selectedLead;
    const message = cleanText(body.message);
    if (!message) {
      sendJson(res, 400, { error: "message is required" });
      return;
    }

    db.selectedLead = visitor;
    const lead = hydrateLead(db, visitor);
    lead.messages.push({ role: "user", text: message, time: formatTime() });
    const intent = updateLeadIntent(lead, message);
    const sources = retrieveSources(db, message);
    const answer = generateAiReply(db, message, sources);
    lead.messages.push({ role: "ai", text: answer, time: formatTime(), sources });
    lead.lastActiveAt = new Date().toISOString();
    writeDb(db);

    sendJson(res, 200, { answer, sources, intent, state: db });
    return;
  }

  if (req.method === "POST" && url.pathname === "/api/events") {
    const body = await readJson(req);
    const db = readDb();
    const visitor = cleanText(body.visitor) || db.selectedLead;
    const action = cleanText(body.action);
    const lead = hydrateLead(db, visitor);
    lead.actions.push({ action, time: formatTime() });
    lead.tags = unique([...lead.tags, action.includes("微信") ? "加微信" : "预约沟通"]);
    lead.score = Math.min(100, lead.score + 18);
    lead.lastActiveAt = new Date().toISOString();
    writeDb(db);
    sendJson(res, 200, db);
    return;
  }

  if (req.method === "POST" && url.pathname === "/api/reset") {
    const db = structuredCloneSafe(defaultState);
    writeDb(db);
    sendJson(res, 200, db);
    return;
  }

  sendJson(res, 404, { error: "not found" });
}

function serveStatic(res, pathname) {
  const safePath = pathname === "/" ? "/index.html" : pathname;
  const filePath = path.normalize(path.join(ROOT, safePath));
  if (!filePath.startsWith(ROOT)) {
    sendJson(res, 403, { error: "forbidden" });
    return;
  }
  if (!fs.existsSync(filePath) || fs.statSync(filePath).isDirectory()) {
    sendJson(res, 404, { error: "not found" });
    return;
  }
  const ext = path.extname(filePath);
  res.writeHead(200, { "Content-Type": mimeTypes[ext] || "application/octet-stream" });
  fs.createReadStream(filePath).pipe(res);
}

function readJson(req, limit = 1024 * 1024) {
  return new Promise((resolve, reject) => {
    let data = "";
    req.on("data", (chunk) => {
      data += chunk;
      if (data.length > limit) {
        reject(new Error("request body too large"));
        req.destroy();
      }
    });
    req.on("end", () => {
      try {
        resolve(data ? JSON.parse(data) : {});
      } catch {
        reject(new Error("invalid json"));
      }
    });
    req.on("error", reject);
  });
}

function sendJson(res, status, payload) {
  res.writeHead(status, { "Content-Type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(payload, null, 2));
}

function setCommonHeaders(res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET,POST,PUT,OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
}

function ensureDb() {
  if (!fs.existsSync(DATA_DIR)) fs.mkdirSync(DATA_DIR, { recursive: true });
  if (!fs.existsSync(DB_PATH)) writeDb(structuredCloneSafe(defaultState));
}

function readDb() {
  return JSON.parse(fs.readFileSync(DB_PATH, "utf8"));
}

function writeDb(db) {
  fs.writeFileSync(DB_PATH, JSON.stringify(db, null, 2));
}

function hydrateLead(db, name) {
  if (!db.leads[name]) {
    db.leads[name] = {
      name,
      score: 12,
      tags: ["新访客"],
      messages: [],
      actions: [],
      createdAt: new Date().toISOString(),
      lastActiveAt: new Date().toISOString(),
    };
  }
  return db.leads[name];
}

function retrieveSources(db, question) {
  const docs = [
    {
      title: "名片知识库",
      text: `${db.profile.summary}\n${db.profile.knowledge}`,
    },
    ...db.files.flatMap((file) =>
      file.chunks.map((chunk, index) => ({
        title: `${file.name} 片段 ${index + 1}`,
        text: chunk,
      })),
    ),
  ];
  const tokens = tokenize(question);
  return docs
    .map((doc) => ({
      ...doc,
      score: tokens.reduce((sum, token) => sum + (doc.text.includes(token) ? 1 : 0), 0),
    }))
    .sort((a, b) => b.score - a.score)
    .filter((doc) => doc.score > 0 || doc.title === "名片知识库")
    .slice(0, 3)
    .map((doc) => ({
      title: doc.title,
      snippet: doc.text.slice(0, 180),
    }));
}

function generateAiReply(db, question, sources) {
  const normalized = question.toLowerCase();
  const sourceText = sources.map((source) => source.snippet).join("\n");

  if (/(收费|价格|多少钱|预算|费用)/.test(normalized)) {
    return "费用会根据资料量、页面定制、后台功能和模型调用量评估。建议第一版先做资料整理、AI 问答、客户记录和意向评分，等真实客户跑通后再扩展 CRM、企微和自动跟进。";
  }
  if (/(案例|客户|效果|成功)/.test(normalized)) {
    return "可以先用资料库中的案例说明价值：把长篇介绍变成可问答页面，客户问价格、条件、流程时，销售后台能看到关注点和优先级。正式版会从你上传的案例中提取更具体的回答。";
  }
  if (/(周期|多久|上线|开发)/.test(normalized)) {
    return "第一版通常 2-4 周上线，范围包括 AI 名片页、资料入库、问答、访客记录、意向评分和销售后台。复杂的视频理解、企微、CRM 同步可以放到第二阶段。";
  }
  if (/(适合|行业|谁用|场景)/.test(normalized)) {
    return "它适合需要解释信任、客单价较高、客户决策周期较长的业务，比如 ToB 服务、咨询顾问、招商加盟、教育培训、房产家装、医美大健康。";
  }
  if (/(看到|记录|后台|问题|洞察)/.test(normalized)) {
    return "后台会记录客户提问、访问行为、点击预约或加微信动作，并生成关注点标签、意向评分和跟进建议，帮助销售判断谁应该优先跟进。";
  }

  return `根据当前资料库，我建议这样理解：${sourceText || db.profile.knowledge.slice(0, 180)}。如果你想继续了解，可以问适用行业、费用、案例、上线周期或后台洞察。`;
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

  const matched = [];
  let addedScore = 6;
  rules.forEach((rule) => {
    if (rule.pattern.test(text)) {
      lead.tags = unique([...lead.tags, rule.tag]);
      matched.push(rule.tag);
      addedScore += rule.score;
    }
  });
  lead.score = Math.min(100, lead.score + addedScore);
  return matched;
}

function extractValues(text) {
  const sentences = text
    .split(/[。；;\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
  return sentences.length ? sentences.slice(0, 3) : defaultState.profile.values;
}

function chunkText(text) {
  const clean = cleanText(text);
  if (!clean) return [];
  const chunks = [];
  for (let start = 0; start < clean.length; start += 900) {
    chunks.push(clean.slice(start, start + 1100));
  }
  return chunks.slice(0, 80);
}

function tokenize(text) {
  const matches = cleanText(text).match(/[\u4e00-\u9fa5]{2,}|[a-zA-Z0-9]{2,}/g);
  return matches ? unique(matches).slice(0, 20) : [];
}

function cleanText(value) {
  return String(value || "").replace(/\s+/g, " ").trim();
}

function unique(items) {
  return Array.from(new Set(items));
}

function formatTime() {
  return new Date().toLocaleTimeString("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function structuredCloneSafe(value) {
  return JSON.parse(JSON.stringify(value));
}

module.exports = {
  defaultState,
  generateAiReply,
  hydrateLead,
  retrieveSources,
  structuredCloneSafe,
  updateLeadIntent,
};
