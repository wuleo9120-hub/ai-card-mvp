const assert = require("assert");
const {
  defaultState,
  generateAiReply,
  hydrateLead,
  retrieveSources,
  structuredCloneSafe,
  updateLeadIntent,
} = require("./server");

const db = structuredCloneSafe(defaultState);
db.files.push({
  name: "招商项目介绍.txt",
  chunks: ["加盟客户最关心费用、城市保护、开店周期和成功案例。"],
});

const lead = hydrateLead(db, "测试客户");
const intent = updateLeadIntent(lead, "你们费用多少？有没有成功案例？");
const sources = retrieveSources(db, "费用 成功案例");
const answer = generateAiReply(db, "你们费用多少？", sources);

assert(intent.includes("关注价格"));
assert(intent.includes("关注案例"));
assert(lead.score > 12);
assert(sources.length > 0);
assert(answer.includes("费用"));

console.log("smoke test passed");
