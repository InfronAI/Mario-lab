const $ = (id) => document.getElementById(id);
const zh = {
  no_op: "松开按键",
  right: "向右走",
  right_jump: "向右跳",
  right_run: "向右跑",
  right_run_jump: "向右跑跳",
  left: "向左走",
  down: "向下进入",
  rules: "规则",
  random: "随机",
  laya: "Laya",
  trained: "逐关策略",
  castle: "城堡路线模仿",
  route: "逐关路线模仿",
  grounded: "已落地",
  rising: "上升",
  falling: "下落",
  unknown: "未知",
  continuous: "连续地面",
  edge: "边缘",
  gap: "缺口",
  flag_get: "已通关",
  death: "死亡",
  timeout: "超时",
  decision_limit: "达到决策上限",
  mario_missing: "失去角色",
  user_exit: "手动结束",
  terminated: "模拟结束",
};
const label = (key) => zh[key] ?? key ?? "—";
const strategyNames = {
  rules: "基础规则",
  periodic: "周期跑跳",
  reactive: "遇障起跳",
  swim: "水下划水",
};
const num = (n, digits = 1) =>
  Number.isFinite(n) ? n.toLocaleString("en-US", { maximumFractionDigits: digits }) : "—";
const jsonText = (value) => JSON.stringify(value, null, 2);
const element = (tag, text, cls) => {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
function message(text = "") {
  $("notice").textContent = text;
  $("notice").hidden = !text;
}
async function request(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw Error(err.error || res.statusText);
  }
  return res;
}
async function catalog() {
  return (await request("/api/catalog")).json();
}
function options(select, items) {
  if (
    select.options.length === items.length &&
    items.every((item, i) => select.options[i].value === item)
  )
    return;
  const old = select.value;
  select.replaceChildren(...items.map((value) => new Option(value, value)));
  if (items.includes(old)) select.value = old;
}
function pairs(dl, obj) {
  dl.replaceChildren(
    ...Object.entries(obj).map(([k, v]) => {
      const item = element("div");
      item.append(element("dt", k), element("dd", v ?? "—"));
      return item;
    }),
  );
}
function metrics(node, items) {
  node.replaceChildren(
    ...items.map(([k, v, unit, id]) => {
      const box = element("div", null, "metric"),
        value = element("strong", v);
      if (id) value.id = id;
      if (unit) value.append(element("span", unit));
      box.append(element("small", k), value);
      return box;
    }),
  );
}
function tableRow(body, values, selected, activate) {
  const tr = body.insertRow();
  if (selected) tr.className = "current";
  tr.tabIndex = 0;
  for (const v of values) tr.insertCell().textContent = v;
  tr.onclick = activate;
  tr.onkeydown = (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      activate();
    }
  };
}

export {
  $,
  label,
  strategyNames,
  num,
  jsonText,
  element,
  message,
  request,
  catalog,
  options,
  pairs,
  metrics,
  tableRow,
};
