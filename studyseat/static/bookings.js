// seats.js owns the floor plan. This file handles the two server writes.
const booking = $("#booking");
const cancellation = $("#cancel-dialog");
const cancelForm = $("#cancel-form");
let refreshOnClose = false;

function showError(id, message) {
  const error = $(id);
  error.textContent = message;
  error.hidden = !message;
}

async function submitAction(dialog, payload) {
  // Keep the dialog open until a successful response can show its one-time code.
  const trace = dialog.querySelector(".request-id");
  trace.hidden = true;
  dialog.setAttribute("aria-busy", "true");
  dialog.querySelectorAll("button").forEach(button => button.disabled = true);
  try {
    const response = await fetch("/bookings", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(payload),
    });
    const id = response.headers.get("X-Request-ID");
    if (id) {
      trace.querySelector("code").textContent = id;
      trace.hidden = false;
    }
    return {status: response.status, data: await response.json()};
  } catch {
    return {status: 0, data: {detail: "Connection lost. Refresh the seat map to check availability."}};
  } finally {
    dialog.removeAttribute("aria-busy");
    dialog.querySelectorAll("button").forEach(button => button.disabled = false);
  }
}

for (const dialog of [booking, cancellation]) {
  dialog.querySelector(".close").onclick = () => dialog.close();
  dialog.oncancel = event => {
    if (dialog.hasAttribute("aria-busy")) event.preventDefault();
  };
  dialog.onclose = () => {
    dialog.querySelector(".request-id").hidden = true;
    cancelForm.reset();
    $("#private-code").textContent = "";
    $("#reference").textContent = "";
    if (refreshOnClose) location.reload();
  };
}

function review() {
  booking.querySelector(".request-id").hidden = true;
  $("#booking-title").textContent = "Review booking";
  $("#ticket-seat").textContent = $("#choice-title").textContent + " · " + $("#description").textContent;
  const rows = [...$("#details").children].map(row => {
    const p = document.createElement("p");
    p.textContent = row.textContent;
    return p;
  });
  $("#ticket-details").replaceChildren(...rows);
  $("#booking-note").textContent = "Confirm to reserve this seat for two hours.";
  $("#credentials").hidden = $("#accept-alternative").hidden = $("#done").hidden = true;
  $("#confirm").hidden = false;
  showError("#booking-error", "");
  if (!booking.open) booking.showModal();
}

$("#review").onclick = review;
$("#confirm").onclick = async () => {
  const {status, data} = await submitAction(booking, {
    action: "book", seat: selected.dataset.code,
    day: $("#day").value, start: Number($("#start").value),
    area: $("#area").value, power: $("#power").checked,
  });
  if (status !== 201 && status !== 409) {
    showError("#booking-error", data.detail);
    return;
  }
  refreshOnClose = true;
  showError("#booking-error", "");
  $("#confirm").hidden = true;
  if (status === 201) {
    $("#booking-title").textContent = "Booking confirmed";
    $("#booking-note").textContent = "Save both details to cancel later. Your private code is shown only once.";
    $("#reference").textContent = data.reference;
    $("#private-code").textContent = data.code;
    $("#credentials").hidden = $("#done").hidden = false;
    $("#done").textContent = "Done";
    $("#credentials button").focus();
    return;
  }

  $("#booking-title").textContent = "Seat already taken";
  const alternative = seats.find(seat => seat.dataset.code === data.alternative);
  if (!alternative) {
    $("#booking-note").textContent = "No other seats match your filters for this session. Try a different time or area.";
    $("#done").hidden = false;
    $("#done").focus();
    return;
  }
  $("#booking-note").textContent = "Seat " + data.alternative +
    " matches your filters for the same session. Review it before confirming.";
  const offer = $("#accept-alternative");
  offer.textContent = "Review seat " + data.alternative;
  offer.hidden = false;
  offer.onclick = () => {
    choose(alternative);
    review();
    $("#confirm").focus();
  };
  offer.focus();
};
$("#done").onclick = () => booking.close();

for (const button of document.querySelectorAll(".copy")) {
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText(document.getElementById(button.dataset.copy).textContent);
      $("#copy-status").textContent = button.dataset.copy === "reference" ? "Reference copied" : "Code copied";
    } catch {
      $("#copy-status").textContent = "Select the text and copy it manually.";
    }
  };
}

$("#cancel-open").onclick = () => {
  showError("#cancel-error", "");
  cancellation.showModal();
  cancelForm.elements.reference.focus();
};
cancelForm.onsubmit = async event => {
  event.preventDefault();
  const {status, data} = await submitAction(cancellation, {
    action: "cancel", reference: cancelForm.elements.reference.value.trim(),
    code: cancelForm.elements.code.value.trim(),
  });
  cancelForm.elements.code.value = "";
  if (status !== 200) {
    showError("#cancel-error", data.detail);
    cancelForm.elements.code.focus();
    return;
  }
  refreshOnClose = true;
  cancelForm.reset();
  cancelForm.hidden = true;
  $("#cancel-title").textContent = "Booking cancelled";
  $("#cancel-result").textContent = "Seat " + data.seat + " has been released for " +
    data.day + " at " + String(data.start).padStart(2, "0") + ":00 Istanbul time.";
  $("#cancel-success").hidden = false;
  $("#cancel-success button").focus();
};
$("#cancel-success button").onclick = () => cancellation.close();
