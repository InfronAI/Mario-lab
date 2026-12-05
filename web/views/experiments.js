import { $, element, label, metrics, num, request, strategyNames } from "../ui.js";

const phases = {
  baseline: [
    "基线对局",
    "对照 1-1 中规则、随机和 Laya 策略的实际动作与结局。不同开局和按键步数分别保留。",
  ],
  policy: [
    "逐关策略拟合",
    "先搜索跑跳参数，再调整遇阻时的动作和管口选择。按通关次数、最差开局和总前进距离选择候选。",
  ],
  detector: [
    "检测器训练",
    "用 RAM 标注画面训练 YOLO。打开一次训练可查看逐轮损失、验证曲线和已记录的批次参数。",
  ],
  geometry: [
    "RGB 几何校正",
    "用连续画面学习角色与地形模板。在同一开局下对照原版 YOLO 和几何校正的结果。",
  ],
  routes: [
    "首轮路线搜索",
    "从正常开局搜索动作分支，重放成功路线，再以画面匹配示范动作。分别评测训练和独立开局。",
  ],
  refined: [
    "路线扩展搜索",
    "在首轮未找到示范的关卡保留多条候选路线。分轮记录包含常规搜索和岔路专项搜索。",
  ],
  castle: [
    "终点城堡专项",
    "在 8-4 按房间搜索管口和水道路线，比较逐关策略与城堡路线模仿在相同开局的表现。",
  ],
  selection: [
    "示范筛选与复测",
    "在训练开局筛选示范，再用冻结的控制器做配对评测。每对记录使用相同关卡和开局等待步数。",
  ],
};
let active = "baseline",
  report,
  version = 0,
  page = 0;
const pageSize = 12;
for (const [key, [name]] of Object.entries(phases)) {
  const a = element("a", name);
  a.href = "/?" + new URLSearchParams({ experiment: key });
  a.dataset.phase = key;
  a.onclick = (event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    openExperiment(key);
  };
  $("phaseNav").append(a);
}

function link(text, key, value) {
  const a = element("a", text);
  a.href = "/?" + new URLSearchParams({ [key]: value });
  return a;
}

function cellContent(value, column) {
  if (column === "模式") return strategyNames[value] || value;
  if (column === "关卡") return link(value, "stages", value);
  if (Array.isArray(value)) return value.join(", ");
  if (value?.episode) return link(label(value.label), "episode", value.episode);
  if (value?.training) return link(value.label, "training", value.training);
  if (value?.details) {
    const d = element("details");
    d.append(element("summary", value.label), element("pre", JSON.stringify(value.details, null, 2)));
    return d;
  }
  if (value && typeof value === "object") return label(value.label);
  if (typeof value === "number") return num(value, 3);
  if (typeof value === "boolean") return value ? "是" : "否";
  return label(value);
}

function renderPage() {
  const table = report.tables[Number($("phaseTable").value)];
  const stage = $("phaseStage").value;
  const rows = stage ? table.rows.filter((r) => r[0] === stage) : table.rows;
  const body = $("phaseBody");
  body.replaceChildren();
  const start = page * pageSize,
    end = Math.min(start + pageSize, rows.length);
  for (const item of rows.slice(start, end)) {
    const tr = body.insertRow();
    item.forEach((value, i) => tr.insertCell().append(cellContent(value, table.columns[i])));
  }
  $("phaseCount").textContent = rows.length
    ? `${start + 1}–${end} / ${num(rows.length, 0)}`
    : "暂无记录";
  $("phasePrev").disabled = page === 0;
  $("phaseNext").disabled = end >= rows.length;
}
function renderTable() {
  const table = report.tables[Number($("phaseTable").value)];
  const old = $("phaseStage").value;
  const stageIds = table.columns[0] === "关卡" ? [...new Set(table.rows.map((r) => r[0]))] : [];
  $("phaseStageLabel").hidden = !stageIds.length;
  $("phaseStage").replaceChildren(new Option("全部关卡", ""), ...stageIds.map((s) => new Option(s, s)));
  if (stageIds.includes(old)) $("phaseStage").value = old;
  const header = element("tr");
  for (const col of table.columns) header.append(element("th", col));
  $("phaseHead").replaceChildren(header);
  page = 0;
  renderPage();
}
function renderComparisons(rows) {
  $("phaseCompare").hidden = !rows.length;
  const bars = $("phaseBars");
  bars.replaceChildren();
  for (const [name, group, wins, total] of rows) {
    const line = element("div", null, "compare-line");
    const track = element("div", null, "compare-track"),
      fill = element("i");
    const rate = total ? wins / total : 0;
    fill.style.width = rate * 100 + "%";
    track.append(fill);
    line.append(
      element("span", (typeof group === "number" ? "等待 " + group + " 步" : group) + " · " + name),
      track,
      element("b", wins + " / " + total + " · " + num(100 * rate, 1) + "%"),
    );
    bars.append(line);
  }
}
export async function openExperiment(key = active) {
  active = Object.hasOwn(phases, key) ? key : "baseline";
  const token = ++version;
  const url = new URL(location.href);
  url.searchParams.set("experiment", active);
  history.replaceState(null, "", url);
  for (const a of $("phaseNav").children) {
    if (a.dataset.phase === active) a.setAttribute("aria-current", "step");
    else a.removeAttribute("aria-current");
  }
  [$("phaseTitle").textContent, $("phaseMethod").textContent] = phases[active];
  $("phaseContent").hidden = true;
  $("phaseStatus").textContent = "正在读取实验记录…";
  try {
    const data = await (await request("/api/experiment?id=" + active)).json();
    if (token !== version) return;
    report = data;
    metrics(
      $("phaseMetrics"),
      Object.entries(data.metrics).map(([k, v]) => [k, num(v, 3)]),
    );
    renderComparisons(data.comparisons);
    $("phaseTable").replaceChildren(...data.tables.map((t, i) => new Option(t.name, String(i))));
    $("phaseStage").value = "";
    renderTable();
    $("phaseSources").replaceChildren(...data.sources.map((s) => element("li", s)));
    $("phaseContent").hidden = false;
    $("phaseStatus").textContent = "";
  } catch (error) {
    if (token !== version) return;
    const button = element("button", "重试", "secondary");
    button.onclick = () => openExperiment(active);
    $("phaseStatus").replaceChildren(element("span", error.message), button);
  }
}
$("phaseTable").onchange = renderTable;
$("phaseStage").onchange = () => {
  page = 0;
  renderPage();
};
$("phasePrev").onclick = () => {
  page--;
  renderPage();
};
$("phaseNext").onclick = () => {
  page++;
  renderPage();
};
