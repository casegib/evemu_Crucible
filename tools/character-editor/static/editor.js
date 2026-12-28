"use strict";
const LEVELS = ["0", "I", "II", "III", "IV", "V"];
const NUMBER_FIELDS = { isk: ["ISK", 0, 1e15], aurum: ["AURUM", 0, 1e12], security: ["Security status", -10, 10], bounty: ["Bounty", 0, 1e15] };
const ATTRIBUTES = ["intelligence", "perception", "charisma", "willpower", "memory"];

let catalog;            // every skill and corporation
let skillById;
let pilot = null;       // the character as saved
let draft = {};         // typeID -> level, or null to remove. Only skills that differ from what is saved.
let group;
let busy = false;

function element(tag, properties = {}, ...children) {
  const node = Object.assign(document.createElement(tag), properties);
  node.append(...children);
  return node;
}

async function api(path, body) {
  const options = body && { method: "POST", headers: { "Content-Type": "application/json", "X-Character-Editor": "1" }, body: JSON.stringify(body) };
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("The editor is not responding. Check that its container is running.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `The editor returned an error (${response.status}). Check its log.`);
  return data;
}

function notice(text, kind = "") {
  $("#notice").textContent = text || "";
  $("#notice").className = kind;
  $("#notice").hidden = !text;
}

// --- skills ---------------------------------------------------------------

function pointsFor(level, rank) {
  return level ? Math.ceil(Math.fround(Math.sqrt(32) ** (level - 1) * 250 * rank)) : 0;
}
const savedLevel = (id) => pilot.skills[id]?.level ?? null;
const levelOf = (id) => (id in draft ? draft[id] : savedLevel(id));
const spOf = (skill) => (skill.id in draft ? pointsFor(draft[skill.id], skill.rank) : pilot.skills[skill.id]?.sp ?? 0);
const listed = (skill) => skill.published || savedLevel(skill.id) !== null;

function setLevel(id, level) {
  if (level === savedLevel(id)) delete draft[id];
  else draft[id] = level;
}

function missing(skill) {
  if (!(levelOf(skill.id) > 0)) return [];
  return skill.requires.filter(([id, level]) => skillById.has(id) && (levelOf(id) ?? 0) < level);
}

function addRequired(skill) {
  for (const [id, level] of skill.requires) {
    if (!skillById.has(id) || id === skill.id) continue;
    if ((levelOf(id) ?? 0) < level) setLevel(id, level);
    addRequired(skillById.get(id));
  }
}

function visibleSkills() {
  const query = $("#search").value.trim().toLowerCase();
  return catalog.skills.filter((skill) =>
    listed(skill)
    && (query ? skill.name.toLowerCase().includes(query) : skill.group === group)
    && (!$("#owned-only").checked || savedLevel(skill.id) !== null || skill.id in draft));
}

function drawGroups() {
  const query = $("#search").value.trim();
  const counts = new Map();
  for (const skill of catalog.skills) {
    if (!listed(skill)) continue;
    const count = counts.get(skill.group) || [0, 0];
    count[0] += levelOf(skill.id) !== null;
    count[1] += 1;
    counts.set(skill.group, count);
  }
  $("#groups").replaceChildren(...[...counts].map(([name, [have, all]]) => {
    const button = element("button", { type: "button", onclick: () => { group = name; $("#search").value = ""; draw(); $("#skill-list").scrollTop = 0; } },
      element("span", { textContent: name }), element("span", { textContent: `${have}/${all}` }));
    if (name === group && !query) button.setAttribute("aria-current", "true");
    return element("li", {}, button);
  }));
}

function drawBulk(skills) {
  const label = $("#search").value.trim() ? `Set these ${skills.length} to` : `Set all ${group} to`;
  $("#bulk").hidden = !skills.length;
  $("#bulk").replaceChildren(element("span", { textContent: label }),
    ...[1, 2, 3, 4, 5].map((level) => element("button", {
      type: "button", className: "quiet", textContent: LEVELS[level], onclick: () => { skills.forEach((s) => setLevel(s.id, level)); draw(); },
    })));
}

function skillRow(skill) {
  const saved = savedLevel(skill.id);
  const level = levelOf(skill.id);
  const row = element("li", { className: [level === null && "absent", skill.id in draft && "pending"].filter(Boolean).join(" ") });
  row.dataset.skill = skill.id;

  const squares = element("div", { className: "squares" });
  squares.setAttribute("role", "group");
  squares.setAttribute("aria-label", `${skill.name}, ${level === null ? "not known" : `level ${level}`}`);
  for (let n = 1; n <= 5; n++) {
    const before = n <= (saved ?? 0), after = n <= (level ?? 0);
    const button = element("button", {
      type: "button", className: before && after ? "on" : after ? "gain" : before ? "loss" : "",
      // Clicking the current level again steps down one, so level 0 can be reached.
      title: `Level ${n}`, onclick: () => { setLevel(skill.id, level === n ? n - 1 : n); draw(); refocus(skill.id, n); },
    });
    button.setAttribute("aria-label", `Set ${skill.name} to level ${n}`);
    squares.append(button);
  }

  const forget = element("button", { type: "button", className: "quiet remove" });
  if (skill.id in draft) {
    forget.textContent = "Reset";
    forget.onclick = () => { delete draft[skill.id]; draw(); };
  } else {
    forget.textContent = "Remove";
    forget.title = "Take this skill away completely";
    forget.onclick = () => { setLevel(skill.id, null); draw(); };
  }
  forget.setAttribute("aria-label", `${forget.textContent} ${skill.name}`);
  forget.style.visibility = level === null && !(skill.id in draft) ? "hidden" : "";

  const points = spOf(skill);
  row.append(
    element("span", { className: "skill-name", title: skill.description }, skill.name, element("small", { textContent: `×${skill.rank}`, title: `Training rank ${skill.rank}` })),
    element("span", { className: "sp", textContent: level === null ? (skill.id in draft ? "removed" : "") : `${points.toLocaleString("en-US")} SP` }),
    squares, forget);

  const needs = missing(skill);
  if (needs.length) {
    row.append(element("div", { className: "needs" },
      `Requires ${needs.map(([id, n]) => `${skillById.get(id).name} ${LEVELS[n]}`).join(", ")}`,
      element("button", { type: "button", className: "quiet", textContent: "Add", onclick: () => { addRequired(skill); draw(); } })));
  }
  return row;
}

function refocus(id, n) {
  $(`[data-skill="${id}"] .squares button:nth-child(${n})`)?.focus();
}

function drawSkills() {
  const skills = visibleSkills();
  const scroll = $("#skill-list").scrollTop;
  drawGroups();
  drawBulk(skills);
  $("#skill-list").replaceChildren(...(skills.length ? skills.map(skillRow)
    : [element("li", { className: "none", textContent: $("#search").value.trim() ? "No skills match that search." : `${pilot.name} has no ${group} skills. Untick the box above to see the ones you can add.` })]));
  $("#skill-list").scrollTop = scroll;
}

// --- everything else ------------------------------------------------------

const corporationLabel = (corp) => `${corp.name} [${corp.ticker}]`;
const formatNumber = (value) => value.toLocaleString("en-US", { maximumFractionDigits: 2 });

function fillRecord() {
  const form = $("#record").elements;
  for (const field in NUMBER_FIELDS) form[field].value = formatNumber(pilot[field]);
  for (const name of ATTRIBUTES) form[name].value = pilot.attributes[name];
  form.title.value = pilot.title;
  const corp = catalog.corporations.find((c) => c.id === pilot.corporation);
  form.corporation.value = corp ? corporationLabel(corp) : `Corporation ${pilot.corporation}`;
  form.corporation.disabled = pilot.ceo;
}

/** Compares the form with what is saved. Returns the changes, their descriptions, and any fields that cannot be read. */
function readRecord() {
  const form = $("#record").elements, changes = {}, lines = [], problems = [];
  const mark = (input, changed, problem) => {
    input.classList.toggle("changed", Boolean(changed) && !problem);
    input.classList.toggle("wrong", Boolean(problem));
    input.setAttribute("aria-invalid", Boolean(problem));
    if (problem) problems.push(problem);
  };
  for (const [field, [label, low, high]] of Object.entries(NUMBER_FIELDS)) {
    const text = form[field].value.replace(/[,\s]/g, "");
    const value = /^-?\d+(\.\d+)?$/.test(text) ? Math.round(Number(text) * 100) / 100 : NaN;
    const valid = value >= low && value <= high;
    mark(form[field], value !== pilot[field], !valid && `${label} has to be a number from ${formatNumber(low)} to ${formatNumber(high)}.`);
    if (valid && value !== pilot[field]) { changes[field] = value; lines.push(`${label} ${formatNumber(pilot[field])} to ${formatNumber(value)}`); }
  }
  for (const name of ATTRIBUTES) {
    const label = name[0].toUpperCase() + name.slice(1), text = form[name].value.trim(), value = Number(text);
    const same = text === String(pilot.attributes[name]);
    const valid = same || (/^\d+$/.test(text) && value >= 1 && value <= 100);
    mark(form[name], !same, !valid && `${label} has to be a whole number from 1 to 100.`);
    if (valid && !same) { (changes.attributes ||= {})[name] = value; lines.push(`${label} ${pilot.attributes[name]} to ${value}`); }
  }
  mark(form.title, form.title.value !== pilot.title);
  if (form.title.value !== pilot.title) { changes.title = form.title.value; lines.push("Title"); }

  let note = pilot.ceo ? "They are the CEO, so hand that over in the game first." : "";
  if (!pilot.ceo) {
    const typed = form.corporation.value.trim().toLowerCase();
    const corp = catalog.corporations.find((c) => corporationLabel(c).toLowerCase() === typed || c.name.toLowerCase() === typed);
    const untouched = !corp && typed === `corporation ${pilot.corporation}`;
    mark(form.corporation, corp && corp.id !== pilot.corporation, !corp && !untouched && "Pick a corporation from the list.");
    if (corp && corp.id !== pilot.corporation) {
      changes.corporation = corp.id;
      lines.push(`Corporation to ${corp.name}`);
      note = "They join as an ordinary member, without roles.";
    }
  }
  $("#corp-note").textContent = note;
  return { changes, lines, problems };
}

function collect() {
  const { changes, lines, problems } = readRecord();
  const ids = Object.keys(draft);
  if (ids.length) changes.skills = { ...draft };
  const skillLines = ids.map((id) => {
    const from = savedLevel(id), to = draft[id], name = skillById.get(Number(id)).name;
    return to === null ? `Remove ${name}` : from === null ? `Add ${name} ${LEVELS[to]}` : `${name} ${LEVELS[from]} to ${LEVELS[to]}`;
  });
  if (additions.length) changes.items = itemChanges();
  return { changes, lines: [...skillLines, ...itemLines(), ...lines], problems, queue: ids.some((id) => pilot.queue.includes(Number(id))) };
}

function drawPending() {
  const { lines, problems, queue } = collect();
  $("#pending").hidden = !lines.length && !problems.length;
  $("#pending-count").textContent = problems.length ? problems[0] : `${lines.length} unsaved change${lines.length === 1 ? "" : "s"}`;
  const shown = lines.slice(0, 40).map((text) => element("li", { textContent: text }));
  if (lines.length > 40) shown.push(element("li", { textContent: `and ${lines.length - 40} more` }));
  if (queue) shown.unshift(element("li", { className: "ingame", textContent: "Saving empties their training queue, because it contains one of these skills." }));
  $("#pending-list").replaceChildren(...shown);
  $("#save").disabled = busy || pilot.online || Boolean(problems.length);
  $("#save").title = pilot.online ? "Log out of the game first" : "";
}

function draw() {
  drawSkills();
  drawPending();
  const total = catalog.skills.reduce((sum, skill) => sum + (levelOf(skill.id) === null ? 0 : spOf(skill)), 0);
  const known = catalog.skills.filter((skill) => levelOf(skill.id) !== null).length;
  $("#pilot-facts").textContent = `${total.toLocaleString("en-US")} skill points in ${known} skills`;
}

function show(state) {
  pilot = state;
  draft = {};
  $("#empty").hidden = true;
  $("#sheet").hidden = false;
  document.title = `${pilot.name} - Character editor`;
  $("#pilot-name").textContent = pilot.name;
  const portrait = $("#portrait");
  if (portrait.dataset.id !== String(pilot.id)) {
    portrait.dataset.id = pilot.id;
    portrait.hidden = true;
    portrait.onload = () => { portrait.hidden = false; };
    portrait.src = `http://${location.hostname}:26001/Character/${pilot.id}_128.jpg`;
  }
  $("#undo").hidden = !pilot.undo;
  if (pilot.undo) $("#undo").replaceChildren("Undo last save", element("small", { textContent: pilot.undo.summary, title: pilot.undo.summary }));
  $("#undo").disabled = pilot.online;
  fillRecord();
  resetInventory();
  draw();
  if (pilot.online) notice(`${pilot.name} is in the game. You can look, but saving has to wait until they log out.`, "wait");
}

// --- actions --------------------------------------------------------------

async function run(action) {
  if (busy) return;
  busy = true;
  if (pilot) drawPending();
  try {
    await action();
  } catch (error) {
    notice(error.message, "bad");
  } finally {
    busy = false;
    if (pilot) drawPending();
  }
}

const mayLeave = () => !pilot || !collect().lines.length || confirm(`Discard the unsaved changes to ${pilot.name}?`);

const confirmUndo = () => confirm(
  `This sets the values from ${new Date(pilot.undo.time * 1000).toLocaleString()} back to what they were before that save. `
  + "Anything gained since in those values, such as ISK, is lost. "
  + (pilot.undo.items ? "Items it added are taken away again, unless they have been moved, used or sold. " : "") + "Undo it?");

async function listPilots() {
  const pilots = await api("/api/characters");
  $("#pilot-list").replaceChildren(...pilots.map((p) => {
    const button = element("button", { type: "button", onclick: () => mayLeave() && open(p.id) },
      element("b", { textContent: p.name }),
      element("small", { textContent: p.online ? "In the game" : p.corporation || "", className: p.online ? "ingame" : "" }));
    button.dataset.id = p.id;
    if (pilot?.id === p.id) button.setAttribute("aria-current", "true");
    return element("li", {}, button);
  }));
  if (!pilots.length) $("#empty").textContent = "There are no characters yet. Create one in the game, then refresh the list.";
  return pilots;
}

function open(id) {
  return run(async () => {
    notice("");
    show(await api(`/api/characters/${id}`));
    await listPilots();
  });
}

$("#save").onclick = () => run(async () => {
  const { changes, lines } = collect();
  const state = await api(`/api/characters/${pilot.id}`, { revision: pilot.revision, changes, summary: lines.join(", ") });
  notice(state.warning || `Saved. ${state.name} will have these changes at the next login.`, state.warning ? "bad" : "");
  show(state);
  await listPilots();
});
$("#undo").onclick = () => mayLeave() && confirmUndo() && run(async () => {
  const state = await api(`/api/characters/${pilot.id}/undo`, { revision: pilot.revision });
  notice(state.warning || "The last save has been undone.", state.warning ? "bad" : "");
  show(state);
  await listPilots();
});
$("#discard").onclick = () => { draft = {}; additions = []; fillRecord(); draw(); drawInventory(); };
$("#refresh").onclick = () => {
  if (pilot && collect().lines.length) return run(listPilots);
  return pilot ? open(pilot.id) : run(listPilots);
};
$("#search").oninput = () => { drawSkills(); $("#skill-list").scrollTop = 0; };
$("#owned-only").onchange = drawSkills;
$("#record").oninput = drawPending;
$("#record").onsubmit = (event) => event.preventDefault();
addEventListener("beforeunload", (event) => { if (pilot && collect().lines.length) event.preventDefault(); });

(async () => {
  try {
    catalog = await api("/api/catalog");
    skillById = new Map(catalog.skills.map((skill) => [skill.id, skill]));
    group = catalog.skills.find((skill) => skill.published)?.group;
    $("#corporations").replaceChildren(...catalog.corporations.map((corp) => element("option", { value: corporationLabel(corp) })));
    const pilots = await listPilots();
    if (pilots.length === 1) await open(pilots[0].id);
  } catch (error) {
    $("#empty").textContent = error.message;
  }
})();
