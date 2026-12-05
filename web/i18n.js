import { english } from "./english.js";

const storageKey = "mario-lab-language";
const han = /[\u3400-\u9fff]/;
const attributes = ["aria-label", "title", "alt", "label", "placeholder"];
const original = new WeakMap();
let locale = "zh-CN";

// These messages include data produced by the emulator or experiment reports.
const formats = [
  [
    /从 (\d+) 组手写候选中选中「(.+?)」。每组使用模拟器 RAM，在等待 (.+?) 步的开局各跑一局。/g,
    "Selected $2 from $1 starting policies. Each candidate ran once per RAM opening at delays of $3 steps. ",
  ],
  [
    /(\d+) 组并列第一，选中最先测试的一组。/g,
    "$1 candidates tied for first. The earliest trial was selected.",
  ],
  [/查看 (\d+) 组首轮候选及成绩/g, "View $1 initial candidates and results"],
  [/跳键保持 (\d+) \/ 周期 (\d+) 次，偏移 (\d+)/g, "Hold jump for $1 of $2 decisions, offset $3"],
  [/障碍距离 ([\d.]+) px/g, "Obstacle distance $1 px"],
  [/划水触发高度 ([\d.]+) px/g, "Swim trigger $1 px"],
  [/训练开局通关由 (\d+ \/ \d+) 提高到 (\d+ \/ \d+)。/g, "Training clears improved from $1 to $2."],
  [/沿用原策略，训练开局通关 (\d+ \/ \d+)。/g, "Retained the original policy with $1 training clears."],
  [/示范来自等待 (.+?) 步的开局。/g, "Demonstrations use opening delays of $1 steps."],
  [/上一轮在 (\d+) 个开局中通关 (\d+) 次。/g, "Previous search cleared $2 of $1 openings. "],
  [
    /扩大搜索后仍未通关，本轮针对关内岔路训练。/g,
    "The wider search also failed. This round targets branches within the stage. ",
  ],
  [
    /本轮每层保留最多 (\d+) 条路线，每局上限 (\d+) 次决策。/g,
    "Retained up to $1 routes per layer, with a limit of $2 decisions per episode. ",
  ],
  [
    /训练搜索在 (\d+) 个开局中找到 (\d+) 条可复现的通关路线。/g,
    "Training found $2 reproducible wins across $1 openings. ",
  ],
  [
    /视觉策略在 (\d+) 个独立开局中通关 (\d+) 次。/g,
    "The visual policy cleared $2 of $1 held-out openings.",
  ],
  [
    /训练搜索通关 (\d+ \/ \d+) 个开局，共试走 ([\d,]+) 个动作分支。视觉策略在独立开局中通过 (\d+ \/ \d+) 局。每局上限 (\d+) 次决策。/g,
    "Search cleared $1 openings across $2 action branches. The visual policy cleared $3 held-out episodes, with a limit of $4 decisions each.",
  ],
  [/前 (\d+) 步 \/ 后 (\d+) 步/g, "$1 steps back / $2 ahead"],
  [/等待 (\d+) 步出发。/g, "Opening delay: $1 steps. "],
  [
    /原版 YOLO 通关 (\d+ \/ \d+) 关，RGB 校正通关 (\d+ \/ \d+) 关。/g,
    "Original YOLO cleared $1 stages. RGB correction cleared $2. ",
  ],
  [/路线模仿通关 (\d+ \/ \d+) 关。/g, "Route imitation cleared $1 stages."],
  [/第 (\d+) 轮 · 批次 (\d+ \/ \d+)/g, "Epoch $1 · batch $2"],
  [/决策观测 · 第 (\d+) 步/g, "Decision observation · step $1"],
  [/第 (\d+)–(\d+) 步/g, "steps $1–$2"],
  [/Laya 为 (\d+) 个候选评分/g, "Laya scored $1 candidate actions"],
  [/(.+) 应在 (\d+–\d+) 之间/g, "$1 must be within $2"],
  [/(\S+) 尚无可用的路线示范模型/g, "No demonstration model available for $1"],
  [/外部训练(\d+)/g, "External runs $1"],
];
// Compound labels join known terms with counts, file names, or a middle dot.
const terms = Object.keys(english)
  .filter((s) => han.test(s))
  .sort((a, b) => b.length - a.length);
const phrasePattern = new RegExp(
  terms.map((s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|"),
  "g",
);
export function displayText(value) {
  if (locale !== "en" || !han.test(value)) return value;
  const text = value.trim().replace(/\s+/g, " ");
  let en = english[text];
  if (en === undefined) {
    en = text;
    for (const [pattern, replacement] of formats) en = en.replace(pattern, replacement);
    en = en
      .replace(phrasePattern, (s) => english[s])
      .replaceAll("、", ", ")
      .replaceAll("，", ", ");
  }
  return value.replace(value.trim(), () => en);
}
function localize(node, key, value, set) {
  if (!value) return;
  let entries = original.get(node);
  const prior = entries?.get(key);
  const source = prior && value === prior.translated ? prior.source : value;
  const translated = displayText(source);
  if (value === translated) return;
  if (!entries) {
    entries = new Map();
    original.set(node, entries);
  }
  entries.set(key, { source, translated });
  set(translated);
}
function translateNode(node) {
  if (node.nodeType === Node.TEXT_NODE) {
    if (node.parentElement?.closest("pre,code,script,style,#language,#jobArgs")) return;
    localize(node, "text", node.data, (v) => (node.data = v));
  } else if (node.nodeType === Node.ELEMENT_NODE) {
    for (const key of attributes)
      localize(node, key, node.getAttribute(key), (v) => node.setAttribute(key, v));
  }
}
function subtree(node) {
  translateNode(node);
  if (node.nodeType !== Node.ELEMENT_NODE) return;
  const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
    acceptNode(n) {
      return n.nodeType === Node.ELEMENT_NODE && n.matches("pre,code,style,script")
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT;
    },
  });
  while (walker.nextNode()) translateNode(walker.currentNode);
}
const observer = new MutationObserver((records) => {
  for (const r of records) {
    if (r.type === "childList") r.addedNodes.forEach(subtree);
    else translateNode(r.target);
  }
});
function activate(value) {
  observer.disconnect();
  locale = value === "en" ? "en" : "zh-CN";
  document.documentElement.lang = locale;
  document.querySelector("#language").value = locale;
  subtree(document.body);
  const tab = document.querySelector(".top .tab.active");
  document.title = "Mario Lab · " + tab.textContent;
  if (locale === "en")
    observer.observe(document.body, {
      subtree: true,
      childList: true,
      characterData: true,
      attributes: true,
      attributeFilter: attributes,
    });
  window.dispatchEvent(new Event("languagechange"));
}
export function initializeLanguage() {
  let stored;
  try {
    stored = localStorage.getItem(storageKey);
  } catch {}
  activate(stored);
  document.querySelector("#language").onchange = (event) => {
    const value = event.target.value;
    try {
      localStorage.setItem(storageKey, value);
    } catch {}
    activate(value);
  };
}
