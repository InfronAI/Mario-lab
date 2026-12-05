import {
  $,
  label,
  strategyNames,
  num,
  jsonText,
  element,
  message,
  request,
  options,
  pairs,
  metrics,
} from "../ui.js";
import { live, replayCatalog, syncPolicyForm } from "./player.js";
let coverage = null;
$("stageDetail").addEventListener("close", () => {
  const url = new URL(location.href);
  if (url.searchParams.has("stages")) {
    url.searchParams.set("stages", "1");
    history.replaceState(null, "", url);
  }
});
$("closeStageDetail").onclick = () => $("stageDetail").close();
function showInitialCandidates(trials) {
  $("initialStudy").hidden = !trials?.length;
  $("initialDetails").open = false;
  const rows = $("initialRows");
  rows.replaceChildren();
  if (!trials?.length) return;
  const best = trials[0];
  const openings = best.episodes.map((ep) => ep.delay).join("、");
  const tied = trials.filter(
    (t) => t.clears === best.clears && t.worst_x === best.worst_x && t.total_x === best.total_x,
  ).length;
  $("initialSummary").textContent =
    `从 ${trials.length} 组手写候选中选中「${strategyNames[best.params.mode] || best.params.mode}」。每组使用模拟器 RAM，在等待 ${openings} 步的开局各跑一局。` +
    (tied > 1 ? `${tied} 组并列第一，选中最先测试的一组。` : "");
  $("initialToggle").textContent = `查看 ${trials.length} 组首轮候选及成绩`;
  for (const [i, trial] of trials.entries()) {
    const tr = rows.insertRow();
    const p = trial.params;
    const detail = element("details");
    const name = element("summary", (i === 0 ? "入选 · " : "") + (strategyNames[p.mode] || p.mode));
    const settings = [];
    if (p.mode === "reactive")
      settings.push(`障碍距离 ${p.lead} px`, p.cruise_jump ? "平地也起跳" : "遇障时起跳");
    if (p.mode === "swim") settings.push(`划水触发高度 ${p.depth} px`);
    if (p.mode !== "rules") settings.push(`跳键保持 ${p.hold} / 周期 ${p.period} 次，偏移 ${p.offset}`);
    if (settings.length) name.append(element("small", settings.join(" · ")));
    detail.append(
      name,
      ...trial.episodes.map((ep) =>
        element("p", `等待 ${ep.delay} 步 · ${label(ep.reason)} · 最远 X ${ep.max_x}`),
      ),
    );
    tr.insertCell().append(detail);
    for (const value of [`${trial.clears} / ${trial.episodes.length}`, trial.worst_x, trial.total_x])
      tr.insertCell().textContent = value;
  }
}
function showStageDetail(stage, r) {
  $("stageDetailTitle").textContent = "关卡 " + stage;
  showInitialCandidates(r.initial_candidates);
  pairs(
    $("stageOutcomes"),
    Object.fromEntries(
      r.evaluation.map((ep) => ["等待 " + ep.delay + " 步", label(ep.reason) + " · 最远 X " + ep.max_x]),
    ),
  );
  r.evaluation.forEach((ep, index) => {
    if (ep.log) {
      const link = element("a", "回放");
      link.href = "/?" + new URLSearchParams({ episode: ep.log });
      $("stageOutcomes").children[index].querySelector("dd").append(" · ", link);
    }
  });
  const p = r.params;
  const fitting = {
    训练开局: r.train_delays.map((delay) => delay + " 步").join(" / "),
    训练中通关:
      r.train_flag_episodes == null ? "—" : r.train_flag_episodes + " / " + r.training_episodes,
    起始模式: strategyNames[p.mode] || p.mode,
  };
  if (r.geometry_train_frames != null) fitting["RGB 模板训练画面"] = r.geometry_train_frames;
  if (p.mode !== "rules") fitting["跳键保持 / 周期"] = p.hold + " / " + p.period + " 次决策";
  if (p.mode === "reactive") fitting["障碍触发距离"] = p.lead + " px";
  if (p.mode === "swim") fitting["划水触发高度 Y"] = p.depth + " px";
  if (p.skip_pipes != null) fitting["跳过管口次数"] = p.skip_pipes;
  if (p.schedule?.length) fitting["切换策略的决策序号"] = p.schedule.map((pt) => pt.at).join("、");
  pairs($("fitValues"), fitting);
  $("stageParams").textContent = jsonText(p);
  const selection = r.route_selection;
  $("selectionStudy").hidden = !selection;
  if (selection) {
    const n = selection.fit_delays.length;
    const change = selection.selected
      ? `训练开局通关由 ${selection.baseline_fit_wins} / ${n} 提高到 ${selection.fit_wins} / ${n}。`
      : `沿用原策略，训练开局通关 ${selection.fit_wins} / ${n}。`;
    $("selectionSummary").textContent =
      change + ` 示范来自等待 ${selection.demonstrations.join("、")} 步的开局。`;
    $("selectionBaseline").hidden = !selection.selected;
    const rows = $("selectionRows");
    rows.replaceChildren();
    for (const result of selection.results) {
      const tr = rows.insertRow();
      tr.insertCell().textContent = "等待 " + result.delay + " 步";
      if (selection.selected) visionCell(tr, result.baseline);
      visionCell(tr, result.current);
    }
  }
  $("routeStudy").hidden = !r.route_fit;
  if (r.route_fit) {
    const { search, episodes, previous_search, first_beam_search, width, limit } = r.route_fit;
    const held = episodes.filter((e) => !e.training);
    const count = search.filter((e) => e.cleared).length;
    $("routeSummary").textContent =
      (previous_search
        ? `上一轮在 ${previous_search.length} 个开局中通关 ${previous_search.filter((e) => e.cleared).length} 次。${first_beam_search ? "扩大搜索后仍未通关，本轮针对关内岔路训练。" : ""}本轮每层保留最多 ${width} 条路线，每局上限 ${limit} 次决策。`
        : "") +
      `训练搜索在 ${search.length} 个开局中找到 ${count} 条可复现的通关路线。` +
      (held.length
        ? `视觉策略在 ${held.length} 个独立开局中通关 ${held.filter((e) => e.flag_get).length} 次。`
        : "");
    $("routeResults").hidden = !episodes.length;
    $("routeRows").replaceChildren();
    for (const ep of episodes) {
      const tr = $("routeRows").insertRow();
      tr.insertCell().textContent = ep.delay + " 步 · " + (ep.training ? "训练" : "独立");
      visionCell(tr, ep);
    }
  }
  $("castleStudy").hidden = !r.castle;
  if (r.castle) drawCastle(r.castle);
  const url = new URL(location.href);
  url.searchParams.set("stages", stage);
  history.replaceState(null, "", url);
  $("stageDetail").showModal();
  $("stageDetail").scrollTop = 0;
}
function drawCastle(experiment) {
  const fits = experiment.training;
  const wins = fits.filter((row) => row.cleared).length;
  const held = experiment.results.filter((row) => !row.training);
  $("castleSummary").textContent = `训练搜索通关 ${wins} / ${fits.length} 个开局，共试走 ${num(
    fits.reduce((n, row) => n + row.branches, 0),
    0,
  )} 个动作分支。视觉策略在独立开局中通过 ${held.filter((row) => row.castle.flag_get).length} / ${held.length} 局。每局上限 ${experiment.limit} 次决策。`;
  const fit = {
    每房间搜索上限: experiment.budget_per_room + " 个节点",
    搜索随机种子: experiment.search_seed,
    局部匹配范围: "前 " + experiment.match.back + " 步 / 后 " + experiment.match.ahead + " 步",
    "时间偏移 / 切换示范代价": experiment.match.step_cost + " / " + experiment.match.switch_cost,
  };
  for (const run of fits)
    fit["等待 " + run.delay + " 步"] =
      num(run.branches, 0) +
      " 个分支 · " +
      run.decisions +
      " 次决策 · " +
      (run.cleared ? "通关" : "未通关");
  pairs($("castleFit"), fit);
  const rows = $("castleRows");
  rows.replaceChildren();
  for (const sample of experiment.results) {
    const tr = rows.insertRow();
    tr.insertCell().textContent = sample.delay + " 步 · " + (sample.training ? "训练" : "独立");
    visionCell(tr, sample.baseline);
    visionCell(tr, sample.castle);
    const last = Math.max(0, ...sample.castle.transitions.map((visit) => visit.room));
    tr.insertCell().textContent = ["入口", "高管房", "飞鱼房", "水道", "最终房间"][last];
    const button = element("button", "模拟", "secondary");
    button.disabled = live;
    button.onclick = () => {
      $("stageDetail").close();
      const f = $("runForm").elements;
      f.stage.value = "8-4";
      f.policy.value = "castle";
      f.perception.value = "geometry";
      f.delay.value = sample.delay;
      f.limit.value = experiment.limit;
      f.seed.value = 0;
      syncPolicyForm();
      $("dialog").showModal();
    };
    tr.insertCell().append(button);
  }
}
function visionCell(tr, episode) {
  const cell = tr.insertCell();
  if (!episode) {
    cell.textContent = "无评估记录";
    return;
  }
  const link = element("a", label(episode.reason) + " · X " + episode.max_x);
  link.href = "/?" + new URLSearchParams({ episode: episode.log });
  cell.append(link);
}
function drawStages() {
  const rows = $("stageRows");
  rows.replaceChildren();
  const entries = Object.entries(coverage?.stages || {});
  const sum = (field) => entries.reduce((n, [, r]) => n + r[field], 0);
  metrics($("stageMetrics"), [
    ["已训练关卡", entries.length + " / 32"],
    [
      "有通关回放",
      entries.filter(([stage]) => replayCatalog?.replays[stage]?.some((e) => e.outcome === "flag_get"))
        .length +
        " / " +
        entries.length,
    ],
    ["训练 / 验证图像", num(sum("train_images"), 0) + " / " + num(sum("val_images"), 0)],
    ["RAM 评估通过关卡", entries.filter(([, r]) => r.ram_clears > 0).length + " / " + entries.length],
  ]);
  const delays = [
    ...new Set([...(coverage?.visual_delays || []), ...(coverage?.selection_delays || [])]),
  ];
  const compare = delays.length > 0;
  $("visualDelayPicker").hidden = $("visionSummary").hidden = !compare;
  const showRoutes = compare && entries.some(([, r]) => r.route_selection || r.route_fit || r.castle);
  $("routeCol").hidden = !showRoutes;
  options($("visualDelay"), delays.map(String));
  const delay = Number($("visualDelay").value);
  const hasGeometry = coverage?.visual_delays?.includes(delay);
  $("geometryCol").hidden = !hasGeometry;
  const world = $("stageWorld").value;
  $("mapLegend").textContent = compare
    ? `等待 ${delay} 步 · ✓ 通关 / × 未通关 / — 无记录`
    : "点击关卡查看实验";
  const map = $("stageMap");
  map.replaceChildren();
  const worlds = new Map();
  let count = 0,
    originalWins = 0,
    correctedWins = 0,
    routeRuns = 0,
    routeWins = 0;
  for (const [stage, r] of entries) {
    if (world && !stage.startsWith(world + "-")) continue;
    const sample =
      r.route_selection?.results.find((e) => e.delay === delay)?.current ??
      r.route_fit?.episodes.find((e) => e.delay === delay && !e.training) ??
      r.castle?.results.find((e) => e.delay === delay && !e.training)?.castle;
    const worldId = stage.split("-")[0];
    if (!worlds.has(worldId)) {
      const group = element("div", null, "map-world");
      group.append(element("h3", "世界 " + worldId));
      map.append(group);
      worlds.set(worldId, group);
    }
    const result = sample ? (sample.flag_get ? "通关" : "未通关") : "无评估记录";
    const stageButton = element("button", stage, "map-stage");
    stageButton.append(element("span", sample ? (sample.flag_get ? "✓" : "×") : "—"));
    stageButton.dataset.outcome = sample?.flag_get ? "win" : "other";
    stageButton.setAttribute("aria-label", `${stage}，${result}，查看实验`);
    stageButton.onclick = () => showStageDetail(stage, r);
    worlds.get(worldId).append(stageButton);
    const tr = rows.insertRow();
    for (const value of [
      stage,
      r.training_episodes,
      r.train_images + " / " + r.val_images,
      num(r.precision, 2) + " / " + num(r.recall, 2),
      r.ram_clears + " / " + r.ram_evaluations,
    ])
      tr.insertCell().textContent = value;
    const pair = r.visual_comparisons?.find((p) => p.delay === delay);
    visionCell(tr, pair?.baseline ?? (!compare || r.vision?.delay === delay ? r.vision : null));
    if (hasGeometry) visionCell(tr, pair?.geometry);
    if (showRoutes) {
      visionCell(tr, sample);
      if (sample) {
        routeRuns++;
        routeWins += Number(sample.flag_get);
      }
    }
    if (pair) {
      count++;
      originalWins += Number(pair.baseline.flag_get);
      correctedWins += Number(pair.geometry.flag_get);
    }
    const launch = element("button", "模拟", "secondary");
    launch.disabled = live;
    launch.onclick = () => {
      $("runStage").value = stage;
      const selectedRoute = compare && !pair && r.route_selection;
      $("runForm").elements.policy.value = selectedRoute
        ? stage === "8-4" && !r.route_selection.selected
          ? "castle"
          : "route"
        : "trained";
      $("runForm").elements.perception.value = pair || selectedRoute ? "geometry" : "joint";
      $("runForm").elements.delay.value = compare ? delay : (r.vision?.delay ?? r.evaluation[0].delay);
      if (selectedRoute) {
        $("runForm").elements.seed.value = 0;
        $("runForm").elements.limit.value = replayCatalog?.route_limits?.[stage] ?? 800;
      }
      syncPolicyForm();
      $("dialog").showModal();
    };
    const inspect = element("button", r.castle || r.route_fit ? "参数与路线" : "参数", "secondary");
    inspect.onclick = () => showStageDetail(stage, r);
    const cell = tr.insertCell();
    cell.append(inspect, launch);
  }
  if (compare)
    $("visionSummary").textContent =
      `等待 ${delay} 步出发。` +
      (count
        ? `原版 YOLO 通关 ${originalWins} / ${count} 关，RGB 校正通关 ${correctedWins} / ${count} 关。`
        : "") +
      (routeRuns ? `路线模仿通关 ${routeWins} / ${routeRuns} 关。` : "");
}
$("stageWorld").onchange = $("visualDelay").onchange = drawStages;
export async function openStages(stage) {
  message();

  try {
    coverage = await (await request("/api/stages")).json();
    drawStages();
    if (typeof stage === "string" && coverage.stages?.[stage])
      showStageDetail(stage, coverage.stages[stage]);
  } catch (e) {
    message(e.message);
  }
}
