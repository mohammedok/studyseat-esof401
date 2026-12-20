const $ = selector => document.querySelector(selector);
const filters = $("#filters");
const layout = $("#layout");
const zones = [...document.querySelectorAll(".zone")];
const seats = [...document.querySelectorAll(".seat")];
const views = [...document.querySelectorAll("[data-view]")];
let selected = null;
let matches = [];

function setView(view) {
  if (view !== "list") view = "map";
  layout.className = view === "list" ? "list-mode" : "map-mode";
  for (const button of views) {
    button.setAttribute("aria-pressed", String(button.dataset.view === view));
  }
  renderSelection();
}

function renderSelection() {
  const empty = matches.length === 0;
  const view = layout.classList.contains("map-mode") ? "map" : "list";
  $(".summary").classList.toggle("has-seat", Boolean(selected));
  $("#suggest").hidden = Boolean(selected) || empty;
  const full = empty && seats.every(seat => seat.classList.contains("busy"));
  $("#reset").hidden = !empty || full;
  $("#change-time").hidden = !full;
  $("#review").hidden = $("#clear").hidden = $("#details").hidden = !selected;
  if (selected) {
    const area = selected.closest(".zone").querySelector("h2").textContent.trim();
    $("#choice-title").textContent = "Seat " + selected.dataset.code;
    $("#description").textContent = area;
    $("#amenity").textContent = selected.dataset.outlet === "yes" ? "Power outlet" : "No power outlet";
  } else {
    $("#choice-title").textContent = full ? "Session fully booked" : empty ? "No matching seats" : "No seat selected";
    $("#description").textContent = empty ? "Try another area or a different time slot."
      : "Choose an available seat on the " + view + " or let us suggest one.";
  }
}

function choose(seat) {
  if (selected) {
    selected.setAttribute("aria-pressed", "false");
    selected.querySelector(".list-status").textContent = "Available";
  }
  selected = seat;
  if (selected) {
    selected.setAttribute("aria-pressed", "true");
    selected.querySelector(".list-status").textContent = "Selected";
  }
  renderSelection();
}

function filterSeats() {
  const area = $("#area").value;
  const power = $("#power").checked;
  matches = [];
  for (const zone of zones) {
    const included = !area || zone.dataset.area === area;
    zone.classList.toggle("excluded", !included);
    for (const seat of zone.querySelectorAll(".seat")) {
      const relevant = included && (!power || seat.dataset.outlet === "yes");
      seat.classList.toggle("filtered", !relevant);
      seat.disabled = !relevant || seat.classList.contains("busy");
      if (!seat.disabled) matches.push(seat);
    }
  }
  $("#count").textContent = matches.length + (matches.length === 1 ? " seat available" : " seats available");
  choose(matches.includes(selected) ? selected : null);
}

function updateAddress() {
  const query = new URLSearchParams(new FormData(filters));
  if (!query.get("area")) query.delete("area");
  if (layout.classList.contains("list-mode")) query.set("view", "list");
  history.replaceState(null, "", "/seats?" + query);
}

for (const button of views) {
  button.onclick = () => {
    setView(button.dataset.view);
    updateAddress();
  };
}
filters.onchange = event => {
  updateAddress();
  if (event.target.id === "day" || event.target.id === "start") {
    // Only a new session needs fresh availability from FastAPI.
    window.location.reload();
  } else {
    filterSeats();
  }
};
// Open the native picker even when the user clicks its label or chevron.
for (const field of document.querySelectorAll(".field")) {
  field.onclick = event => {
    const select = field.querySelector("select");
    if (event.target === select || !select.showPicker) return;
    event.preventDefault();
    select.focus();
    try {
      select.showPicker();
    } catch {
      // Embedded browsers can restrict picker access. The select still has focus.
    }
  };
}

for (const seat of seats) {
  seat.onclick = () => choose(seat === selected ? null : seat);
}
$("#clear").onclick = () => {
  const previous = selected;
  choose(null);
  previous.focus({preventScroll: true});
};
$("#reset").onclick = () => {
  $("#area").value = "";
  $("#power").checked = false;
  filterSeats();
  updateAddress();
};
$("#change-time").onclick = () => {
  $("#start").scrollIntoView({block: "center"});
  $("#start").focus();
};
$("#suggest").onclick = () => {
  const match = matches[Math.floor(Math.random() * matches.length)];
  choose(match);
  match.focus({preventScroll: true});
  match.scrollIntoView({block: "center"});
};
$("#guide-open").onclick = () => $("#guide").showModal();
filterSeats();
setView(new URLSearchParams(location.search).get("view"));
