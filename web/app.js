import { setActivityActive } from "./views/activity.js";
import { initializeLanguage } from "./i18n.js";
import { openExperiment } from "./views/experiments.js";
import { $, catalog, message } from "./ui.js";
import { initializePlayer, enterPlayer, leavePlayer, loadEpisode } from "./views/player.js";
import { openStages } from "./views/stages.js";
import { initializeTraining, setTrainingActive } from "./views/training.js";

initializeLanguage();

function navigate(view, stage) {
  for (const [id, button] of [
    ["simulation", "gameTab"],
    ["experiments", "experimentTab"],
    ["stages", "stagesTab"],
    ["training", "trainTab"],
  ]) {
    const active = view === id;
    $(id).hidden = !active;
    $(button).classList.toggle("active", active);
    $(button).setAttribute("aria-pressed", active);
    if (active) document.title = "Mario Lab · " + $(button).textContent;
  }
  if (view !== "simulation") leavePlayer();
  const url = new URL(location.href);
  if (view !== "experiments") url.searchParams.delete("experiment");
  if (view === "stages") url.searchParams.set("stages", stage || "1");
  else url.searchParams.delete("stages");
  if (view !== "simulation") url.searchParams.delete("episode");
  history.replaceState(null, "", url);
  setActivityActive(view === "experiments");
  setTrainingActive(view === "training");
  if (view === "experiments") return openExperiment(stage);
  if (view === "stages") return openStages(stage);
  if (view === "simulation") enterPlayer();
}
$("gameTab").onclick = () => navigate("simulation");
$("experimentTab").onclick = () => navigate("experiments");
$("stagesTab").onclick = () => navigate("stages");
$("trainTab").onclick = () => navigate("training");
(async () => {
  try {
    const c = await catalog(),
      params = new URLSearchParams(location.search);
    initializePlayer(c, params);
    initializeTraining(c, params);
    $("stageWorld").replaceChildren(
      new Option("全部世界", ""),
      ...Array.from({ length: 8 }, (_, i) => new Option("世界 " + (i + 1), i + 1)),
    );
    if (params.has("experiment")) await navigate("experiments", params.get("experiment"));
    else if (params.has("stages")) await navigate("stages", params.get("stages"));
    else if (params.has("training")) navigate("training");
    else
      await loadEpisode(
        $("episode").value,
        null,
        !params.has("episode") && $("winsOnly").checked && $("chainStages").checked,
      );
  } catch (error) {
    message(error.message);
  }
})();
