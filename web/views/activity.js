import { $, element, request } from "../ui.js";

const states = { running: "运行中", completed: "已完成", interrupted: "已中断", failed: "失败" };
let active = false,
  timer,
  generation = 0;
const stamp = (t) => new Date(t * 1000).toLocaleString(document.documentElement.lang);
async function poll() {
  clearTimeout(timer);
  const token = ++generation;
  if (!active || !$("jobPanel").open) return;
  try {
    const picker = $("jobPicker"),
      id = picker.value;
    const data = await (await request("/api/activity?" + new URLSearchParams({ id }))).json();
    if (token !== generation) return;
    const job = data.jobs.find((j) => j.id === data.selected) || data.jobs[0];
    $("jobStatus").textContent = job
      ? "每 3 秒更新"
      : "尚无任务记录。通过项目命令运行训练或评测后，会在这里显示进度。";
    $("jobData").hidden = !job;
    if (job) {
      const menuVersion = JSON.stringify([
        document.documentElement.lang,
        ...data.jobs.map((j) => [j.id, j.status]),
      ]);
      if (picker.dataset.version !== menuVersion) {
        picker.dataset.version = menuVersion;
        const items = data.jobs.map(
          (j) => new Option(j.command + " · " + stamp(j.started) + " · " + states[j.status], j.id),
        );
        picker.replaceChildren(...items);
      }
      picker.value = job.id;
      $("jobArgs").textContent = [job.command, ...job.arguments.map((a) => JSON.stringify(a))].join(" ");
      $("jobState").textContent = [
        states[job.status],
        stamp(job.started),
        job.ended ? stamp(job.ended) : "",
        job.error,
      ]
        .filter(Boolean)
        .join(" · ");
      const events = job.id === data.selected ? data.events : [];
      $("jobEvents").replaceChildren(
        ...events.map((e) => {
          const li = element("li");
          li.append(element("time", stamp(e.recorded)), " ", element("code", e.message));
          return li;
        }),
      );
    }
  } catch (e) {
    if (token === generation) $("jobStatus").textContent = e.message;
  } finally {
    if (token === generation) timer = setTimeout(poll, 3000);
  }
}
export function setActivityActive(visible) {
  active = visible;
  poll();
}
$("jobPanel").ontoggle = poll;
$("jobPicker").onchange = poll;
window.addEventListener("languagechange", poll);

$("openJobs").onclick = () => {
  $("jobPanel").open = true;
  $("jobPanel").querySelector("summary").focus();
};
