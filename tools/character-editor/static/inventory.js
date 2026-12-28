"use strict";
// The Inventory tab. It is loaded before editor.js, and uses `pilot`, `api` and `element` from there once the page runs.
const $ = (selector) => document.querySelector(selector);
const MOST_ITEMS = 2147483647;
const MOST_RESULTS = 60;

let itemCatalog = null;     // everything that can be added, and every station
let itemById;
let holdings = null;        // what this character owns
let additions = [];         // { type, quantity, place, where }: not saved yet
let inventoryOpen = false;

const volumeText = (volume) => `${volume.toLocaleString("en-US", volume < 1 ? { maximumSignificantDigits: 3 } : { maximumFractionDigits: 2 })} m³`;
const countText = (count) => count.toLocaleString("en-US");

function chosenPlace() {
  const value = $("#item-place").value;
  if (value === "ship") return { place: "ship", where: `the ${holdings.ship.name}'s cargo hold` };
  if (value !== "other") {
    const place = holdings.places.find((p) => p.id === Number(value));
    return place && { place: place.id, where: place.name };
  }
  const typed = $("#other-station").value.trim().toLowerCase();
  const station = typed && itemCatalog.stations.find((s) => s.name.toLowerCase() === typed);
  return station && { place: station.id, where: station.name };
}

function chosenQuantity() {
  const text = $("#item-quantity").value.replace(/[,\s]/g, "");
  const value = /^\d+$/.test(text) ? Number(text) : 0;
  return value >= 1 && value <= MOST_ITEMS ? value : null;
}

function addItem(type) {
  const quantity = chosenQuantity(), target = chosenPlace();
  if (!quantity) { itemNote(`Quantity has to be a whole number from 1 to ${countText(MOST_ITEMS)}.`); return $("#item-quantity").focus(); }
  if (!target) { itemNote("Pick a station from the list first."); return $("#other-station").focus(); }
  const same = additions.find((a) => a.type === type && a.place === target.place);
  if (same) same.quantity = Math.min(same.quantity + quantity, MOST_ITEMS);
  else additions.push({ type, quantity, ...target });
  itemNote("");
  drawInventory();
  drawPending();
}

function cancelAddition(addition) {
  additions = additions.filter((a) => a !== addition);
  drawInventory();
  drawPending();
}

function itemNote(text) {
  $("#item-note").textContent = text || holdNote();
}

function holdNote() {
  const ship = holdings?.ship;
  const extra = additions.filter((a) => a.place === "ship").reduce((sum, a) => sum + a.quantity * itemById.get(a.type).volume, 0);
  if (!ship || !extra || ship.used + extra <= ship.capacity) return "";
  return `This would put ${volumeText(ship.used + extra)} in the ${ship.name}'s cargo hold, which takes ${volumeText(ship.capacity)} before skills and modules. A station hangar has no limit.`;
}

const itemChanges = () => additions.map(({ type, quantity, place }) => ({ type, quantity, place }));
const itemLines = () => additions.map((a) => `Add ${countText(a.quantity)} × ${itemById.get(a.type).name} to ${a.where}`);

// --- drawing --------------------------------------------------------------

function itemRow({ name, detail = "", group: kind = "", quantity = "", action = null, className = "" }) {
  return element("li", { className: `item ${className}` },
    element("span", { className: "item-name" }, name, detail && element("small", { textContent: detail })),
    element("span", { className: "item-group", textContent: kind }),
    element("span", { className: "item-count", textContent: quantity }),
    action || element("span"));
}

function pendingRow(addition) {
  const item = itemById.get(addition.type);
  const cancel = element("button", { type: "button", className: "quiet remove", textContent: "Cancel", onclick: () => cancelAddition(addition) });
  cancel.setAttribute("aria-label", `Cancel adding ${item.name}`);
  return itemRow({ name: item.name, group: item.group, quantity: `+${countText(addition.quantity)}`, action: cancel, className: "pending" });
}

function ownedRows(items, depth = 0) {
  return items.flatMap((item) => {
    const row = itemRow({
      name: item.custom || item.name, detail: [item.custom && item.name, item.flying && "Current ship", item.slot].filter(Boolean).join(", "),
      group: item.group, quantity: countText(item.quantity),
    });
    row.style.setProperty("--depth", depth);
    const loading = item.flying ? additions.filter((a) => a.place === "ship").map(pendingRow) : [];
    loading.forEach((r) => r.style.setProperty("--depth", depth + 1));
    return [row, ...loading, ...ownedRows(item.contents, depth + 1)];
  });
}

function placeSection(place) {
  const arriving = additions.filter((a) => a.place === place.id);
  const rows = [...arriving.map(pendingRow), ...ownedRows(place.items)];
  const count = place.items.length + arriving.length;
  const section = element("details", { open: !closedPlaces.has(place.id) },
    element("summary", {}, element("span", { textContent: place.name }), element("small", { textContent: `${place.here ? "They are here, " : ""}${countText(count)} item${count === 1 ? "" : "s"}` })),
    element("ul", {}, ...(rows.length ? rows : [element("li", { className: "none", textContent: "Nothing here yet. Search above to add something." })])));
  section.ontoggle = () => { section.open ? closedPlaces.delete(place.id) : closedPlaces.add(place.id); };
  return section;
}
const closedPlaces = new Set();

function drawOwned() {
  const places = [...holdings.places];
  for (const a of additions) {
    if (a.place !== "ship" && !places.some((p) => p.id === a.place)) places.push({ id: a.place, name: a.where, here: false, items: [] });
  }
  $("#item-pane").replaceChildren(...(places.length ? places.map(placeSection)
    : [element("p", { className: "none", textContent: `${pilot.name} does not own anything yet. Search above to add something.` })]));
}

function drawResults(query) {
  const words = query.split(/\s+/);
  const found = itemCatalog.items.filter((item) => words.every((word) => item.search.includes(word)));
  // Names that start with what was typed come first, then the shortest.
  found.sort((a, b) => b.search.startsWith(query) - a.search.startsWith(query) || a.name.length - b.name.length || a.name.localeCompare(b.name));
  const rows = found.slice(0, MOST_RESULTS).map((item) => {
    const adding = additions.filter((a) => a.type === item.id).reduce((sum, a) => sum + a.quantity, 0);
    const button = element("button", { type: "button", textContent: "Add", onclick: () => { addItem(item.id); $(`[data-item="${item.id}"] button`)?.focus({ preventScroll: true }); } });
    button.setAttribute("aria-label", `Add ${item.name}`);
    const row = itemRow({ name: item.name, detail: adding ? `adding ${countText(adding)}` : "", group: item.group, quantity: volumeText(item.volume), action: button, className: adding ? "pending" : "" });
    row.dataset.item = item.id;
    return row;
  });
  if (found.length > MOST_RESULTS) rows.push(element("li", { className: "none", textContent: `${countText(found.length - MOST_RESULTS)} more match. Type more of the name to narrow them down.` }));
  $("#item-pane").replaceChildren(element("ul", {}, ...(rows.length ? rows : [element("li", { className: "none", textContent: "No items match that search." })])));
}

function drawInventory() {
  if (!inventoryOpen || !holdings || !itemCatalog) return;
  const query = $("#item-search").value.trim().toLowerCase(), scroll = $("#item-pane").scrollTop;
  if (query) drawResults(query);
  else drawOwned();
  $("#item-pane").scrollTop = scroll;
  itemNote("");
}

function drawPlaces() {
  const stations = holdings.places.filter((p) => p.kind === "station");
  const options = stations.map((p) => element("option", { value: p.id, textContent: p.name }));
  $("#item-place").replaceChildren(
    ...(holdings.ship ? [element("option", { value: "ship", textContent: `Cargo hold of the ${holdings.ship.name}` })] : []),
    ...options, element("option", { value: "other", textContent: "Another station…" }));
  $("#item-place").value = stations.find((p) => p.here)?.id ?? (holdings.ship ? "ship" : "other");
  $("#other-station").hidden = $("#item-place").value !== "other";
}

// --- loading --------------------------------------------------------------

async function loadInventory() {
  if (!inventoryOpen || !pilot) return;
  const id = pilot.id;
  if (!holdings) $("#item-pane").replaceChildren(element("p", { className: "none", textContent: "Loading…" }));
  try {
    if (!itemCatalog) {
      const loaded = await api("/api/items");
      loaded.items.forEach((item) => { item.search = item.name.toLowerCase(); });
      itemById = new Map(loaded.items.map((item) => [item.id, item]));
      $("#stations").replaceChildren(...loaded.stations.map((s) => element("option", { value: s.name })));
      itemCatalog = loaded;
    }
    const loaded = await api(`/api/characters/${id}/inventory`);
    if (pilot.id !== id) return;    // they picked someone else meanwhile
    holdings = loaded;
    drawPlaces();
    drawInventory();
  } catch (error) {
    if (pilot.id === id) $("#item-pane").replaceChildren(element("p", { className: "none", textContent: error.message }));
  }
}

/** Called whenever a character is opened, saved or undone. */
function resetInventory() {
  additions = [];
  holdings = null;
  $("#item-search").value = "";
  $("#item-quantity").value = "1";
  $("#other-station").value = "";
  loadInventory();
}

function chooseTab(name) {
  inventoryOpen = name === "inventory";
  for (const tab of ["skills", "inventory"]) {
    $(`#${tab}`).hidden = tab !== name;
    $(`#tab-${tab}`).setAttribute("aria-selected", tab === name);
    $(`#tab-${tab}`).tabIndex = tab === name ? 0 : -1;
  }
  if (holdings) drawInventory();
  else loadInventory();
}

for (const tab of ["skills", "inventory"]) {
  $(`#tab-${tab}`).onclick = () => chooseTab(tab);
  $(`#tab-${tab}`).onkeydown = (event) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    const other = tab === "skills" ? "inventory" : "skills";
    chooseTab(other);
    $(`#tab-${other}`).focus();
  };
}
$("#item-search").oninput = () => { drawInventory(); $("#item-pane").scrollTop = 0; };
$("#item-place").onchange = () => {
  $("#other-station").hidden = $("#item-place").value !== "other";
  itemNote("");
  if ($("#item-place").value === "other") $("#other-station").focus();
};
$("#other-station").oninput = () => itemNote("");
$("#item-quantity").oninput = () => itemNote("");
