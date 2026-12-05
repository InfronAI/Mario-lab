import { displayText } from "../i18n.js";
import { $, num, jsonText, message, request, options, pairs, metrics, tableRow } from "../ui.js";
let selectedTraining = false;
let training = { params: {}, epochs: [] },
  epochIndex = 0,
  batchIndex = null,
  previousRun = "",
  trainingTimer = 0,
  trainVersion = 0;
const palette = ["#587442", "#c56540"];
const batchExample = "随附训练/batch-example";
function chart(id, keys, bounded = false) {
  const canvas = $(id),
    c = canvas.getContext("2d"),
    width = canvas.clientWidth,
    height = canvas.clientHeight;
  if (!width || !height) return;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  c.scale(dpr, dpr);
  const entries = training.epochs,
    values = entries.flatMap((row) => keys.map((k) => row[k]).filter(Number.isFinite));
  if (!values.length) {
    c.fillStyle = "#636a60";
    c.font = "13px sans-serif";
    c.fillText(displayText("等待训练指标"), 15, 95);
    return;
  }
  const left = 43,
    right = width - 13,
    top = 15,
    bottom = height - 25;
  const ymax = bounded ? 1 : Math.max(0.01, ...values) * 1.08;
  const x = (i) => left + (i / Math.max(1, entries.length - 1)) * (right - left),
    y = (v) => bottom - (v / ymax) * (bottom - top);
  c.font = "10px monospace";
  c.fillStyle = "#72786e";
  c.lineWidth = 1;
  for (let i = 0; i <= 4; i++) {
    const v = (ymax * i) / 4;
    c.strokeStyle = "#e0e4da";
    c.beginPath();
    c.moveTo(left, y(v));
    c.lineTo(right, y(v));
    c.stroke();
    c.fillText(v.toFixed(ymax > 10 ? 1 : 2), 2, y(v) + 3);
  }
  const marks = new Set([0, Math.floor((entries.length - 1) / 2), entries.length - 1]);
  marks.forEach((i) => c.fillText("E" + entries[i].epoch, x(i) - 5, height - 6));
  keys.forEach((key, j) => {
    c.strokeStyle = palette[j];
    c.fillStyle = palette[j];
    c.lineWidth = 2;
    c.beginPath();
    let started = false;
    entries.forEach((r, i) => {
      if (!Number.isFinite(r[key])) {
        started = false;
        return;
      }
      if (started) c.lineTo(x(i), y(r[key]));
      else c.moveTo(x(i), y(r[key]));
      started = true;
    });
    c.stroke();
    entries.forEach((r, i) => {
      if (!Number.isFinite(r[key])) return;
      c.beginPath();
      c.arc(x(i), y(r[key]), i === epochIndex ? 3.8 : 2, 0, 2 * Math.PI);
      c.fill();
    });
  });
  canvas.onclick = (e) => {
    epochIndex = Math.max(
      0,
      Math.min(
        entries.length - 1,
        Math.round(((e.offsetX - left) / (right - left)) * (entries.length - 1)),
      ),
    );
    showTraining();
  };
}
function showBatch() {
  const history = training.batches;
  $("batchLink").hidden = !history;
  $("batchPanel").hidden = !history;
  $("batchExample").hidden =
    Boolean(history) || !Array.from($("trainRun").options).some((o) => o.value === batchExample);
  if (!history) return;
  const s = history.sample;
  $("batchLocation").textContent =
    "第 " + s.epoch + " 轮 · 批次 " + s.batch + " / " + s.batches_in_epoch;
  $("batchNumber").textContent = history.index + " / " + history.last;
  $("batchSeek").max = history.last;
  $("batchSeek").value = history.index;
  $("batchFollow").disabled = batchIndex === null;
  $("batchFollow").textContent = batchIndex === null ? "已跟随最新" : "跟随最新";
  pairs($("batchValues"), {
    边界框损失: num(s.losses.box_loss, 5),
    分类损失: num(s.losses.cls_loss, 5),
    分布焦点损失: num(s.losses.dfl_loss, 5),
    优化器: s.optimizer,
    执行参数更新: s.optimizer_step ? "是" : "否",
    目标累积批数: s.accumulate,
    "裁剪后梯度 L2": num(s.clipped_grad_norm, 5),
    批次耗时: num(s.batch_ms) + " ms",
    "图像数 / 标注数": s.images + " / " + s.objects,
    输入尺寸: s.input_size.join(" × "),
  });
  const body = $("batchGroups");
  body.replaceChildren();
  s.groups.forEach((group, i) => {
    const row = body.insertRow();
    for (const value of [
      "pg" + i,
      group.lr,
      group.weight_decay,
      group.momentum ?? group.betas?.[0],
      group.betas?.[1],
    ])
      row.insertCell().textContent = value ?? "—";
  });
}
function showTraining() {
  showBatch();
  const { params: p, epochs: rows } = training,
    last = rows.at(-1) || {};
  const metric = (k) => num(last[k], 3);
  metrics($("trainMetrics"), [
    ["已记录轮次", num(last.epoch, 0), "/ " + (p.epochs ?? "—")],
    ["验证 mAP50", metric("metrics/mAP50(B)")],
    ["验证召回率", metric("metrics/recall(B)")],
    ["训练用时", num(last.time, 1), "s"],
  ]);
  const loss = $("loss").value;
  chart("lossChart", ["train/" + loss, "val/" + loss]);
  chart("mapChart", ["metrics/mAP50(B)", "metrics/mAP50-95(B)"], true);
  const body = $("epochs");
  body.replaceChildren();
  rows.forEach((r, i) =>
    tableRow(
      body,
      [
        r.epoch,
        num(r["train/box_loss"], 4),
        num(r["metrics/precision(B)"], 4),
        num(r["metrics/recall(B)"], 4),
        num(r["metrics/mAP50(B)"], 4),
        num(r["lr/pg0"], 7),
      ],
      i === epochIndex,
      () => {
        epochIndex = i;
        showTraining();
      },
    ),
  );
  pairs($("trainParams"), {
    优化器: p.optimizer,
    初始学习率: p.lr0,
    批大小: p.batch,
    输入尺寸: p.imgsz,
    设备: p.device,
    冻结层: Array.isArray(p.freeze) ? p.freeze.join(", ") : (p.freeze ?? 0),
    动量: p.momentum,
    权重衰减: p.weight_decay,
  });
  $("paramsRaw").textContent = jsonText(p);
  $("epochRaw").textContent = jsonText(rows[epochIndex] || {});
}
async function refreshTraining() {
  clearTimeout(trainingTimer);
  const current = ++trainVersion;
  try {
    const runs = await (await request("/api/training-runs")).json();
    if (current !== trainVersion || !selectedTraining) return;
    options($("trainRun"), runs);
    const id = $("trainRun").value;
    const query = new URLSearchParams({ id });
    if (batchIndex !== null) query.set("batch", batchIndex);
    const data = id
      ? await (await request("/api/training?" + query)).json()
      : { params: {}, epochs: [] };
    if (current !== trainVersion || !selectedTraining) return;
    const follow = previousRun !== id || epochIndex >= training.epochs.length - 1;
    training = data;
    if (batchIndex !== null) batchIndex = data.batches?.index ?? null;
    updateTrainingURL(true);
    epochIndex = follow
      ? Math.max(0, data.epochs.length - 1)
      : Math.min(epochIndex, Math.max(0, data.epochs.length - 1));
    previousRun = id;
    showTraining();
    $("updateTime").textContent =
      "更新于 " + new Date().toLocaleTimeString(document.documentElement.lang);
  } catch (e) {
    if (current === trainVersion) message(e.message);
  } finally {
    if (current === trainVersion && selectedTraining) trainingTimer = setTimeout(refreshTraining, 3000);
  }
}
function updateTrainingURL(train) {
  const url = new URL(location.href);
  if (train) url.searchParams.set("training", $("trainRun").value);
  else url.searchParams.delete("training");
  if (train && batchIndex !== null) url.searchParams.set("batch", batchIndex);
  else url.searchParams.delete("batch");
  if (url.href !== location.href) history.replaceState(null, "", url);
}
$("loss").onchange = showTraining;
$("refresh").onclick = refreshTraining;
$("trainRun").onchange = () => {
  batchIndex = null;
  refreshTraining();
};
$("openBatchExample").onclick = () => {
  $("trainRun").value = batchExample;
  batchIndex = null;
  refreshTraining();
};
$("batchSeek").oninput = (event) => {
  batchIndex = Number(event.target.value);
  trainVersion++;
  clearTimeout(trainingTimer);
  trainingTimer = setTimeout(refreshTraining, 75);
};
$("batchFollow").onclick = () => {
  batchIndex = null;
  refreshTraining();
};
window.addEventListener("resize", () => {
  if (selectedTraining) showTraining();
});

window.addEventListener("languagechange", () => {
  if (selectedTraining) showTraining();
});

export function setTrainingActive(active) {
  selectedTraining = active;
  if (active) {
    message();
    refreshTraining();
  } else {
    clearTimeout(trainingTimer);
    trainVersion++;
    updateTrainingURL(false);
  }
}
export function initializeTraining(c, params) {
  options($("trainRun"), c.training);
  if (c.training.includes("随附训练/final")) $("trainRun").value = "随附训练/final";
  const allStages = [
    "随附训练/all-stages-final",
    "本地训练/all-stages-final",
    "随附训练/all-stages",
    "本地训练/all-stages",
  ].find((k) => c.training.includes(k));
  if (allStages) $("trainRun").value = allStages;

  if (c.training.includes(params.get("training"))) $("trainRun").value = params.get("training");
  const requested = Number(params.get("batch"));
  batchIndex = Number.isSafeInteger(requested) && requested >= 1 ? requested : null;
}
