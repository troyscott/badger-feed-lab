export const TIMEOUT_MS = 6000;
const labels = {
  current: ["CURRENT", "Job is on schedule"], starting: ["STARTING", "Job is starting up"],
  overdue: ["OVERDUE", "Job missed a check-in"], stopped: ["STOPPED", "Job has stopped"],
};
export function freshSnapshot(data, previous, time = Date.now()) {
  if (!data || data.version !== 1 || data.simulated !== true || data.mode !== "PAPER" ||
      !Object.hasOwn(labels, data.state) || typeof data.run_id !== "string" || !data.run_id ||
      typeof data.stream !== "string" || !data.stream ||
      !Number.isSafeInteger(data.revision) || data.revision < 1 ||
      !Number.isSafeInteger(data.observed_at) || data.observed_at > time + 2000 ||
      time - data.observed_at >= TIMEOUT_MS) return null;
  if (previous && (data.observed_at < previous.observed_at ||
      (data.stream === previous.stream && data.revision <= previous.revision))) return null;
  return data;
}
export function screenState(snapshot, elapsed) {
  if (!snapshot) return ["unknown", "UNKNOWN", "Waiting for a valid update"];
  if (elapsed >= TIMEOUT_MS) return ["stale", "STALE", "Job status may be outdated"];
  return [snapshot.state, ...labels[snapshot.state]];
}

export function previewMessage(snapshot, elapsed) {
  return snapshot && elapsed < TIMEOUT_MS ? snapshot.message || "" : "";
}

if (typeof document !== "undefined") {
  const q = (id) => document.getElementById(id);
  let snapshot = null, acceptedAt = null, busy = false, note = "Waiting for feed";
  function render() {
    const elapsed = acceptedAt === null ? 0 : performance.now() - acceptedAt;
    const [state, title, description] = screenState(snapshot, elapsed);
    q("screen").dataset.state = state;
    if (q("status").textContent !== title) q("status").textContent = title;
    q("detail").textContent = description;
    const message = previewMessage(snapshot, elapsed);
    q("preview-note").hidden = !message;
    if (q("preview-text").textContent !== message) q("preview-text").textContent = message;
    q("run").textContent = snapshot ? "JOB " + snapshot.run_id : "JOB —";
    q("age").textContent = snapshot ? "UPDATED " + Math.floor(elapsed / 1000) + "s ago" : "UPDATED —";
    if (q("transport").textContent !== note) q("transport").textContent = note;
  }
  async function poll() {
    if (busy) return;
    busy = true;
    try {
      const res = await fetch("/api/snapshot", {cache:"no-store", signal:AbortSignal.timeout(1800)});
      if (!res.ok) throw new Error("unavailable");
      const next = freshSnapshot(await res.json(), snapshot);
      if (next) {
        // A replay or outage must never refresh the simulated badge's note.
        snapshot = {...next, message: savedMessage};
        acceptedAt = performance.now();
        note = "New updates arriving";
      } else note = "No new information · timer keeps counting";
    } catch {
      note = "Feed unavailable · retrying automatically";
    } finally {
      busy = false;
      render();
    }
  }
  const buttons = [...document.querySelectorAll("button[data-scenario]")];
  buttons.forEach((button) => button.addEventListener("click", async () => {
    buttons.forEach((b) => { b.disabled = true; });
    try {
      const res = await fetch("/api/scenario", {
        method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({scenario:button.dataset.scenario}), signal:AbortSignal.timeout(1800),
      });
      if (!res.ok) throw new Error("scenario failed");
      buttons.forEach((b) => b.setAttribute("aria-pressed", String(b === button)));
      poll();
    } catch { note = "Could not set the simulation scenario"; render(); }
    finally { buttons.forEach((b) => { b.disabled = false; }); }
  }));
  setInterval(render, 200);
  setInterval(poll, 1000);
  let savedMessage = "";
  let version = 0;
  const form = document.getElementById("compose");
  const input = document.getElementById("message");
  const receipt = document.getElementById("receipt");
  const outgoing = document.getElementById("outgoing");
  const clear = document.getElementById("clear");
  function count() {
    document.getElementById("count").textContent = input.value.length + "/24";
    input.setCustomValidity(/^[ -~]*$/.test(input.value) && (!input.value || input.value.trim())
      ? "" : "Use printable English keyboard characters and include some text.");
  }
  input.addEventListener("input", count);
  function setMessage(message) {
    savedMessage = message;
    outgoing.textContent = message || "No message";
  }
  async function publish(message) {
    version++;
    for (const control of form.elements) control.disabled = true;
    try {
      const res = await fetch("/api/message", {
        method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({message}), signal:AbortSignal.timeout(3000)
      });
      if (!res.ok) throw new Error();
      setMessage((await res.json()).message);
      version++;
      receipt.textContent = message ? "Added to the feed. Check the badge on its next update." : "Cleared from the feed.";
      input.value = "";
      count();
    } catch {
      receipt.textContent = "Could not update the feed. Check that the studio is still running.";
    } finally {
      for (const control of form.elements) control.disabled = false;
      input.focus();
    }
  }
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    publish(input.value.trim());
  });
  clear.addEventListener("click", () => publish(""));
  async function syncMessage() {
    const requested = version;
    try {
      const res = await fetch("/api/message", {cache:"no-store", signal:AbortSignal.timeout(1800)});
      if (!res.ok) return;
      const data = await res.json();
      if (!data.enabled || requested !== version) return;
      setMessage(data.message);
      q("studio").hidden = false;
    } catch { /* A failed message read must not interrupt simulation. */ }
  }
  syncMessage().finally(poll);
  setInterval(syncMessage, 2500);
}
