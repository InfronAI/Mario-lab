import { GameSound } from "../sound.js";
import {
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
} from "../ui.js";
const sound = new GameSound();
let replayCatalog,
  recordings = {},
  playableStages = [];
function indexReplays(c, requestedName) {
  replayCatalog = c;
  // A result link or a just-saved live game explicitly opens that recording.
  if (
    requestedName &&
    Object.values(c.replays).some((group) =>
      group.some((row) => row.name === requestedName && row.outcome !== "flag_get"),
    )
  )
    $("winsOnly").checked = false;
  const wins = $("winsOnly").checked;
  recordings = Object.fromEntries(
    c.stages.map((stage) => [
      stage,
      wins ? c.replays[stage].filter((row) => row.outcome === "flag_get") : c.replays[stage],
    ]),
  );
  playableStages = c.stages.filter((stage) => recordings[stage]?.length);
  const select = $("replayStage");
  select.replaceChildren();
  for (let world = 1; world <= 8; world++) {
    const group = document.createElement("optgroup");
    group.label = "世界 " + world;
    for (const stage of c.stages.filter((stage) => stage.startsWith(world + "-"))) {
      const n = recordings[stage]?.length || 0;
      if (wins && !n) continue;
      const option = new Option(stage + " · " + n + " 个回放", stage);
      option.disabled = !n;
      group.append(option);
    }
    if (group.children.length) select.append(group);
  }
}
function firstPlayableFrom(stage) {
  const start = replayCatalog.stages.indexOf(stage);
  return playableStages.find((s) => replayCatalog.stages.indexOf(s) >= start) ?? playableStages[0];
}
function syncReplayNav() {
  const i = playableStages.indexOf($("replayStage").value);
  $("winsOnly").disabled = live || !replayCatalog;
  $("replayStage").disabled = live || !playableStages.length;
  $("episode").disabled = live || !$("episode").options.length;
  $("prevStage").disabled = live || i <= 0;
  $("nextStage").disabled = live || i < 0 || i >= playableStages.length - 1;
  $("chainStages").disabled = live || playableStages.length < 2;
}
function selectReplays(stage, name) {
  const records = recordings[stage] || [];
  $("replayStage").value = stage || "";
  $("episode").replaceChildren(
    ...records.map((row) => {
      const title = label(row.outcome) + " · " + label(row.policy) + " · " + row.name;
      return new Option(title, row.name);
    }),
  );
  if (records.some((row) => row.name === name)) $("episode").value = name;
  syncReplayNav();
}
function openReplay(stage, name, autoplay = false) {
  selectReplays(stage, name);
  const url = new URL(location.href);
  url.search = "";
  if (name) url.searchParams.set("episode", name);
  else if (stage) url.searchParams.set("stage", stage);
  history.replaceState(null, "", url);
  loadEpisode($("episode").value, null, autoplay);
}
function adjacentStage(direction, autoplay) {
  const current = playableStages.indexOf($("replayStage").value);
  const next = playableStages[current + direction];
  if (current < 0 || !next) return false;
  openReplay(next, null, autoplay);
  return true;
}
$("winsOnly").checked = localStorage.getItem("mario-wins-only") === "on";
$("winsOnly").onchange = () => {
  const wins = $("winsOnly").checked,
    oldStage = $("replayStage").value,
    oldName = $("episode").value;
  localStorage.setItem("mario-wins-only", wins ? "on" : "off");
  if (wins) {
    $("chainStages").checked = true;
    localStorage.setItem("mario-chain-stages", "on");
    unlockSound();
  }
  indexReplays(replayCatalog);
  const stage = firstPlayableFrom(oldStage);
  selectReplays(stage, oldName);
  if (source && source === $("episode").value && rows.length) {
    if (wins && !playing) $("play").click();
    return;
  }
  openReplay(stage, null, wins || playing);
};
$("chainStages").checked = localStorage.getItem("mario-chain-stages") !== "off";
$("chainStages").onchange = () =>
  localStorage.setItem("mario-chain-stages", $("chainStages").checked ? "on" : "off");
$("replayStage").onchange = (e) => openReplay(e.target.value, null, playing);
$("prevStage").onclick = () => adjacentStage(-1, playing);
$("nextStage").onclick = () => adjacentStage(1, playing);
let rows = [],
  gameFrames = new Map(),
  header = {},
  position = 0,
  frame = 0,
  availableThrough = -1,
  playing = false,
  live = false,
  receiving = false,
  timer = 0,
  controller = null;
let verified = false,
  renderNumber = 0,
  source = "";
const canvas = $("screen"),
  ctx = canvas.getContext("2d");
const colors = {
  mario: "#fff51a",
  enemy: "#ff684f",
  pipe: "#7cff98",
  block: "#f8bc78",
  ground: "#66ffe0",
  flag: "#fff",
};
function paint(row, boxes) {
  const token = ++renderNumber;
  if (!row) return;
  const image = new Image();
  image.onload = () => {
    if (token !== renderNumber) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(image, 0, 0);
    $("loading").hidden = true;
    if ($("overlay").checked)
      for (const b of boxes || []) {
        ctx.strokeStyle = colors[b.label] || "#fff";
        ctx.lineWidth = 1;
        ctx.strokeRect(
          Math.round(b.left) + 0.5,
          Math.round(b.top) + 0.5,
          Math.round(b.right - b.left),
          Math.round(b.bottom - b.top),
        );
      }
  };
  image.src = "data:image/png;base64," + row.rgb;
}
const observationFrame = (row) => row.frame ?? row.frames;
function currentSample() {
  const row = rows[position];
  return row && observationFrame(row) === frame ? row : gameFrames.get(frame);
}
function updateTransport() {
  const start = rows.length ? observationFrame(rows[0]) : 0;
  $("timeline").min = start;
  $("timeline").max = Math.max(start, availableThrough);
  $("timeline").value = frame;
  $("timeline").disabled = !rows.length;
  $("play").disabled = !rows.length;
  $("play").textContent = playing ? "Ⅱ" : "▶";
  $("play").setAttribute("aria-label", playing ? "暂停" : "播放");
  const byFrame = $("stepUnit").value === "frame";
  $("back").disabled = byFrame ? frame <= start : position === 0 && frame === start;
  $("next").disabled = byFrame ? frame >= availableThrough : position >= rows.length - 1;
  const row = rows[position];
  const state = row?.event === "end" ? label(row.reason) : playing ? "播放中" : "已暂停";
  $("playStatus").textContent = rows.length
    ? state + (receiving ? " · 正在接收" : verified ? " · 已验证" : "")
    : "正在连接";
}
const rewardFormat = new Intl.NumberFormat("zh-CN", {
  signDisplay: "exceptZero",
  maximumFractionDigits: 2,
});
const signedReward = (n) => rewardFormat.format(n);
function showReward(row) {
  const action =
    row.event === "step" ? row : rows.findLast((r, i) => i < position && r.event === "step");
  const hold = action ?? header.start_delay;
  const values = action ? action.reward_components : header.opening_reward_components;
  $("rewardPanel").hidden = !hold || !values;
  if ($("rewardPanel").hidden) return;
  const start = action?.frame ?? 0;
  const which = action ? "决策 #" + action.index : "开局等待";
  $("rewardContext").textContent =
    which + " · " + label(hold.action) + " · 第 " + (start + 1) + "–" + (start + hold.frames) + " 步";
  let raw = 0;
  for (const cell of $("rewardPanel").querySelectorAll("[data-reward]")) {
    const value = values[cell.dataset.reward];
    cell.textContent = signedReward(value);
    raw += value;
  }
  $("rewardRaw").textContent = signedReward(raw);
  $("rewardClipping").textContent = signedReward(hold.reward - raw);
  $("rewardTotal").textContent = $("rewardCredited").textContent = signedReward(hold.reward);
}
function showDecisionOrigin(r) {
  const [modelName, revision] = (header.model || "").split("@");
  const models = {
    laya: modelName || "本地 Laya",
    route: "VisualRoutePolicy · RGB 路线匹配",
    castle: "CastlePolicy · 8-4 路线匹配",
    trained: "StagePolicy · 逐关规则",
    rules: "规则首选动作",
    random: "随机采样",
  };
  const values = { 决策模型或策略: models[header.policy] || label(header.policy) };
  const version = revision || header.route_sha256 || header.castle_sha256;
  if (version) values["版本摘要"] = version.slice(0, 12);
  if (r.event === "step" && header.policy === "laya") {
    const count = r.candidates?.length;
    if (r.model_inferred === false) values["本步决策"] = "唯一候选直接执行";
    else if (count > 1 || r.model_inferred) values["本步决策"] = `Laya 为 ${count} 个候选评分`;
    else if (count === 1) values["本步决策"] = "仅有 1 个候选动作";
  }
  if (r.event === "step" && header.policy === "trained" && header.policy_params) {
    const params = header.policy_params;
    const active = params.schedule?.findLast((point) => point.at <= r.index)?.params ?? params;
    values["本步规则"] =
      r.action === "down" && params.skip_pipes != null
        ? "对齐管口后进入"
        : strategyNames[active.mode] || active.mode;
  }
  pairs($("decisionOrigin"), values);
}
function showFrame(decisionChanged = true) {
  const r = rows[position];
  updateTransport();
  if (!r) return;
  const sample = currentSample();
  paint(sample, frame === observationFrame(r) ? r.boxes : null);
  $("frameTag").textContent = "FRAME " + String(frame).padStart(5, "0");
  if (!decisionChanged) {
    $("worldX").firstChild.nodeValue = num(sample?.x_before ?? sample?.x, 0);
    return;
  }
  const isStep = r.event === "step",
    state = r.state || {};
  showDecisionOrigin(r);
  showReward(r);
  $("stateTitle").textContent = isStep ? "决策观测 · 第 " + r.frame + " 步" : "决策观测";
  $("decisionNo").textContent = r.index == null ? "终局" : "# " + String(r.index).padStart(3, "0");
  $("choice").textContent = isStep ? label(r.action) : r.event === "end" ? label(r.reason) : "失去角色";
  $("actionCode").textContent = r.action || r.reason || r.event;
  $("keys").replaceChildren(
    ...(r.buttons || []).map((k) =>
      element("kbd", { right: "→", left: "←", down: "↓", NOOP: "—" }[k] || k),
    ),
  );
  $("scoreKind").textContent = r.probabilities
    ? header.policy === "random"
      ? "采样概率"
      : "候选概率"
    : ["route", "castle"].includes(header.policy)
      ? "路线匹配顺序"
      : "规则排序";
  $("candidates").replaceChildren();
  (r.candidates || []).forEach((key, i) => {
    const p = r.probabilities?.[key],
      item = element("div", null, "candidate" + (key === r.action ? " selected" : ""));
    const bar = element("div", null, "bar"),
      fill = element("em");
    if (p != null) fill.style.width = p * 100 + "%";
    else bar.style.visibility = "hidden";
    bar.append(fill);
    item.append(
      element("span", label(key)),
      bar,
      element("b", p == null ? "#" + (i + 1) : num(p * 100, 1) + "%"),
    );
    $("candidates").append(item);
  });
  if (!(r.candidates || []).length) $("candidates").textContent = "—";
  $("perceptionName").textContent = header.perception || "";
  pairs($("state"), {
    ...(r.route_step != null
      ? {
          匹配训练开局: r.route_delay + " 步",
          示范决策序号: r.route_step,
          画面匹配误差: num(r.route_error, 3),
        }
      : {}),
    运动: label(state.motion),
    地形: label(state.terrain?.kind),
    "脚底 Y": num(state.feet_y),
    垂直速度: num(state.velocity_y, 2),
    敌人距离: num(state.enemy_dx),
    障碍距离: num(state.obstacle_dx),
  });
  const { rgb, ...details } = r;
  $("raw").textContent = jsonText({ observation: details, episode: header });
  metrics($("gameMetrics"), [
    ["策略", label(header.policy)],
    ["世界坐标 X", num(sample?.x_before ?? sample?.x, 0), "px", "worldX"],
    ["感知耗时", num(r.perception_ms, 1), "ms"],
    ["决策耗时", num(r.decision_ms, 1), "ms"],
  ]);
  const body = $("history");
  body.replaceChildren();
  for (let i = position; i >= Math.max(0, position - 5); i--) {
    const step = rows[i];
    if (step.event !== "step") continue;
    tableRow(
      body,
      [
        String(step.index).padStart(3, "0"),
        step.frame,
        step.x_before,
        label(step.action),
        signedReward(step.reward),
        num(step.perception_ms, 1) + " ms",
        num(step.decision_ms, 1) + " ms",
      ],
      i === position,
      () => seekDecision(i),
    );
  }
}
function decisionAt(target) {
  let lo = 0,
    hi = rows.length;
  while (lo < hi) {
    const mid = Math.floor((lo + hi) / 2);
    if (observationFrame(rows[mid]) <= target) lo = mid + 1;
    else hi = mid;
  }
  return Math.max(0, lo - 1);
}
function move(target, index = decisionAt(target)) {
  const changed = position !== index;
  position = index;
  frame = target;
  showFrame(changed);
}
function pause() {
  sound.stop();
  playing = false;
  cancelAnimationFrame(timer);
  updateTransport();
}
function schedule() {
  cancelAnimationFrame(timer);
  if (!playing || !rows.length) return;
  let last = performance.now(),
    remainder = 0;
  function tick(now) {
    const steps = Math.min(150, now - last) * 0.06 * Number($("speed").value) + remainder;
    last = now;
    remainder = steps % 1;
    if (steps >= 1) {
      const target = Math.min(availableThrough, frame + Math.floor(steps));
      const index = decisionAt(target);
      if (target !== frame || index !== position) move(target, index);
      if (rows[position].event === "end" || (!receiving && frame >= availableThrough)) {
        if (
          !live &&
          $("chainStages").checked &&
          !$("simulation").hidden &&
          rows[position].event === "end"
        ) {
          if (verified && adjacentStage(1, true)) return;
          if (receiving && !verified) {
            timer = requestAnimationFrame(tick);
            return;
          }
        }
        pause();
        return;
      }
    }
    sound.schedule(frame, availableThrough, Number($("speed").value));
    timer = requestAnimationFrame(tick);
  }
  timer = requestAnimationFrame(tick);
}
function seekDecision(index) {
  pause();
  index = Math.min(rows.length - 1, Math.max(0, index));
  if (rows[index]) move(observationFrame(rows[index]), index);
}
function seekFrame(target) {
  pause();
  if (rows.length) move(Math.min(availableThrough, Math.max(observationFrame(rows[0]), target)));
}
function step(direction) {
  if ($("stepUnit").value === "frame") return seekFrame(frame + direction);
  // Inside a hold, stepping back first returns to its decision observation.
  const delta = direction < 0 && frame > observationFrame(rows[position]) ? 0 : direction;
  seekDecision(position + delta);
}
$("timeline").oninput = (e) => seekFrame(Number(e.target.value));
$("back").onclick = () => step(-1);
$("next").onclick = () => step(1);
$("stepUnit").onchange = updateTransport;
function displaySound() {
  $("soundToggle").textContent = sound.enabled ? "声音开" : "声音关";
  $("soundToggle").setAttribute("aria-pressed", String(sound.enabled));
}
function unlockSound() {
  sound.unlock().catch(() => message("浏览器未启用声音，请再次点击声音开关。"));
}
$("soundToggle").onclick = () => {
  sound.enabled = !sound.enabled;
  localStorage.setItem("mario-sound", sound.enabled ? "on" : "off");
  if (sound.enabled) unlockSound();
  else sound.stop();
  displaySound();
};
displaySound();
$("play").onclick = () => {
  unlockSound();
  if (!playing && frame === availableThrough && !receiving) seekDecision(0);
  playing = !playing;
  showFrame();
  schedule();
};
$("speed").onchange = schedule;
$("overlay").onchange = () => showFrame(false);
async function loadEpisode(name, settings, autoplay = false) {
  controller?.abort();
  sound.reset();
  const active = new AbortController();
  controller = active;
  cancelAnimationFrame(timer);
  rows = [];
  gameFrames = new Map();
  header = {};
  position = 0;
  frame = 0;
  availableThrough = -1;
  source = name;
  verified = false;
  live = Boolean(settings);
  playing = live || autoplay;
  if (settings) selectReplays(settings.stage);
  syncReplayNav();
  receiving = true;
  renderNumber++;
  message();
  $("sourceTag").textContent = live ? "实时" : "回放";
  $("stop").hidden = !live;
  $("rewardPanel").hidden = true;
  $("stop").disabled = false;
  $("loading").hidden = false;
  $("loading").textContent = live ? "正在启动模拟器与策略…" : "正在重建游戏画面…";
  ctx.clearRect(0, 0, 256, 240);
  $("newRun").disabled = live;
  for (const id of ["choice", "actionCode", "decisionNo", "frameTag", "perceptionName", "raw"])
    $(id).textContent = "—";
  for (const id of ["state", "history", "keys", "candidates", "gameMetrics", "decisionOrigin"])
    $(id).replaceChildren();
  updateTransport();
  if (!name && !settings) {
    receiving = playing = false;
    $("worldLabel").textContent = "NES";
    $("playStatus").textContent = "没有可播放的回合";
    $("loading").textContent = $("winsOnly").checked
      ? "当前没有已通关的回放"
      : "可新建模拟以查看游戏画面";
    return;
  }
  function receive(text) {
    if (!text.trim()) return;
    const r = JSON.parse(text);
    if (r.event === "error") throw Error(r.message);
    if (r.event === "audio") {
      sound.append(r);
      return;
    }
    if (r.event === "start") {
      header = r;
      $("worldLabel").textContent = "WORLD " + r.env.split("-").slice(1, 3).join("–");
      return;
    }
    if (r.event === "verified") {
      verified = true;
      return;
    }
    if (r.event === "saved") {
      source = r.name;
      return;
    }
    if (r.rgb) {
      const firstObservation = !rows.length && r.event !== "motion";
      gameFrames.set(observationFrame(r), r);
      if (r.event !== "motion") rows.push(r);
      availableThrough = observationFrame(r);
      if (firstObservation) frame = availableThrough;
      if (firstObservation) {
        showFrame();
        schedule();
      } else updateTransport();
    }
  }
  try {
    const res = await request(
      settings
        ? "/api/live?frames=all&audio=1"
        : "/api/replay?frames=all&audio=1&id=" + encodeURIComponent(name),
      settings
        ? {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(settings),
            signal: active.signal,
          }
        : { signal: active.signal },
    );
    const reader = res.body.getReader(),
      decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (active !== controller) return;
      buffer += decoder.decode(value, { stream: !done });
      const lines = buffer.split("\n");
      buffer = lines.pop();
      lines.forEach(receive);
      if (done) {
        receive(buffer);
        break;
      }
    }
    if (live) {
      const c = await catalog();
      if (active !== controller) return;
      indexReplays(c, source);
      selectReplays(settings.stage, source);
      if (!$("simulation").hidden && $("episode").value === source)
        history.replaceState(null, "", "/?" + new URLSearchParams({ episode: source }));
    }
  } catch (err) {
    if (active.signal.aborted) return;
    sound.stop();
    active.abort();
    playing = false;
    cancelAnimationFrame(timer);
    message(err.message);
    $("loading").textContent = "无法读取回合";
  } finally {
    if (active === controller) {
      receiving = false;
      live = false;
      $("stop").hidden = true;
      $("newRun").disabled = false;
      $("episode").disabled = false;
      syncReplayNav();
      updateTransport();
    }
  }
}
$("episode").onchange = (e) => openReplay($("replayStage").value, e.target.value, playing);
function syncPolicyForm() {
  const form = $("runForm").elements;
  const option = form.policy.querySelector('option[value="castle"]');
  option.hidden = option.disabled = form.stage.value !== "8-4";
  if (option.disabled && form.policy.value === "castle") form.policy.value = "trained";
  const route = form.policy.querySelector('option[value="route"]');
  route.hidden = route.disabled = !replayCatalog?.route_stages?.includes(form.stage.value);
  if (route.disabled && form.policy.value === "route") form.policy.value = "trained";
  const match = ["castle", "route"].includes(form.policy.value);
  form.cadence.readOnly = match;
  if (match) form.cadence.value = 5;
  form.mode.disabled = match || form.policy.value === "trained";
  form.device.disabled = form.policy.value !== "laya";
}
$("runStage").onchange = syncPolicyForm;
$("runForm").elements.policy.onchange = () => {
  const form = $("runForm").elements;
  if (form.policy.value === "castle") form.limit.value = 800;
  if (form.policy.value === "route")
    form.limit.value = replayCatalog?.route_limits?.[form.stage.value] ?? 500;
  syncPolicyForm();
};
syncPolicyForm();
$("newRun").onclick = () => $("dialog").showModal();
$("closeDialog").onclick = () => $("dialog").close();
$("runForm").onsubmit = (e) => {
  unlockSound();
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target));
  for (const k of ["cadence", "limit", "seed", "delay"]) data[k] = Number(data[k]);
  if (!$("stages").hidden) $("gameTab").click();
  $("dialog").close();
  loadEpisode("", data);
};
$("stop").onclick = async () => {
  try {
    $("stop").disabled = true;
    await request("/api/stop", { method: "POST" });
  } catch (e) {
    message(e.message);
    $("stop").disabled = false;
  }
};

export function initializePlayer(c, params) {
  indexReplays(c, params.get("episode"));
  options($("runStage"), c.stages);
  syncPolicyForm();
  const requested = params.get("episode");
  const episodeStage = playableStages.find((stage) =>
    recordings[stage].some((r) => r.name === requested),
  );
  const stage = episodeStage || firstPlayableFrom(params.get("stage"));
  selectReplays(stage, requested);
}

export function enterPlayer() {
  if (!controller && $("episode").value && !$("dialog").open) loadEpisode($("episode").value);
}
export function leavePlayer() {
  if (playing) pause();
}

export { loadEpisode, syncPolicyForm, live, replayCatalog };
