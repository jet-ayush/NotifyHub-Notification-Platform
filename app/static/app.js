const state = {
  notifications: [],
  selectedId: null,
};

const form = document.querySelector("#notification-form");
const formMessage = document.querySelector("#form-message");
const list = document.querySelector("#notification-list");
const attempts = document.querySelector("#attempt-list");
const selectedNotification = document.querySelector("#selected-notification");
const summary = document.querySelector("#summary");
const lastUpdated = document.querySelector("#last-updated");
const scheduleMode = document.querySelector("#schedule-mode");
const delayRow = document.querySelector("#delay-row");
const runAtRow = document.querySelector("#run-at-row");

function formatDate(value) {
  if (!value) {
    return "-";
  }
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function statusBadge(status) {
  return `<span class="status ${status}">${status}</span>`;
}

function setMessage(message, isError = false) {
  formMessage.textContent = message;
  formMessage.style.color = isError ? "var(--danger)" : "var(--muted)";
}

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!response.ok) {
    let message = `Request failed with ${response.status}`;
    try {
      const body = await response.json();
      message = body.detail || message;
    } catch {
      // Keep the status message when the response is not JSON.
    }
    throw new Error(message);
  }

  if (response.status === 204) {
    return null;
  }
  return response.json();
}

function buildPayload() {
  const payload = {
    channel: document.querySelector("#channel").value,
    recipient: document.querySelector("#recipient").value.trim(),
    subject: document.querySelector("#subject").value.trim() || null,
    body: document.querySelector("#body").value.trim(),
    priority: Number(document.querySelector("#priority").value),
    max_attempts: Number(document.querySelector("#max-attempts").value),
  };

  if (scheduleMode.value === "delay") {
    payload.delay_seconds = Number(document.querySelector("#delay-seconds").value);
  }

  if (scheduleMode.value === "run_at") {
    const runAt = document.querySelector("#run-at").value;
    if (runAt) {
      payload.run_at = new Date(runAt).toISOString();
    }
  }

  return payload;
}

function renderSummary() {
  const counts = state.notifications.reduce((acc, notification) => {
    acc[notification.status] = (acc[notification.status] || 0) + 1;
    return acc;
  }, {});

  const total = state.notifications.length;
  const queued = counts.queued || 0;
  const scheduled = counts.scheduled || 0;
  const sent = counts.sent || 0;
  const failed = (counts.failed || 0) + (counts.dead || 0);
  summary.textContent = `${total} total, ${queued} queued, ${scheduled} scheduled, ${sent} sent, ${failed} failed`;
}

function renderNotifications() {
  renderSummary();
  lastUpdated.textContent = `Updated ${formatDate(new Date().toISOString())}`;

  if (state.notifications.length === 0) {
    list.innerHTML = `<div class="empty">No notifications yet.</div>`;
    return;
  }

  list.innerHTML = state.notifications
    .map((notification) => {
      const title = notification.subject || notification.body.slice(0, 56);
      const selected = notification.id === state.selectedId ? " selected" : "";
      const canCancel = !["sent", "dead", "cancelled"].includes(notification.status);
      const canRetry = ["failed", "dead", "cancelled"].includes(notification.status);

      return `
        <article class="notification-row${selected}" data-id="${notification.id}">
          <div class="row-main">
            <div class="row-title">
              <strong>${escapeHtml(title)}</strong>
              <span>${escapeHtml(notification.channel)} to ${escapeHtml(notification.recipient)}</span>
            </div>
            ${statusBadge(notification.status)}
          </div>
          <div class="row-meta">
            priority ${notification.priority} · attempts ${notification.attempt_count}/${notification.max_attempts} · run ${formatDate(notification.run_at)}
          </div>
          <div class="row-actions">
            <button class="row-button" data-action="attempts" data-id="${notification.id}" type="button">Attempts</button>
            <button class="row-button danger" data-action="cancel" data-id="${notification.id}" type="button" ${canCancel ? "" : "disabled"}>Cancel</button>
            <button class="row-button" data-action="retry" data-id="${notification.id}" type="button" ${canRetry ? "" : "disabled"}>Retry</button>
          </div>
        </article>
      `;
    })
    .join("");
}

function renderAttempts(items) {
  if (!items || items.length === 0) {
    attempts.innerHTML = `<div class="empty">No attempts recorded.</div>`;
    return;
  }

  attempts.innerHTML = items
    .map((attempt) => `
      <article class="attempt-row">
        <div class="row-main">
          <strong>Attempt ${attempt.attempt_number}</strong>
          ${statusBadge(attempt.status)}
        </div>
        <div class="row-meta">
          started ${formatDate(attempt.started_at)} · finished ${formatDate(attempt.finished_at)}
        </div>
        ${attempt.error_message ? `<div class="row-meta">${escapeHtml(attempt.error_message)}</div>` : ""}
      </article>
    `)
    .join("");
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

async function loadNotifications() {
  state.notifications = await request("/notifications");
  renderNotifications();
}

async function loadAttempts(notificationId) {
  state.selectedId = notificationId;
  selectedNotification.textContent = notificationId;
  renderNotifications();
  const items = await request(`/notifications/${notificationId}/attempts`);
  renderAttempts(items);
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  setMessage("Creating...");

  try {
    await request("/notifications", {
      method: "POST",
      body: JSON.stringify(buildPayload()),
    });
    form.reset();
    document.querySelector("#priority").value = 5;
    document.querySelector("#max-attempts").value = 3;
    scheduleMode.value = "now";
    updateScheduleInputs();
    setMessage("Created.");
    await loadNotifications();
  } catch (error) {
    setMessage(error.message, true);
  }
});

list.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) {
    return;
  }

  const id = button.dataset.id;
  const action = button.dataset.action;

  try {
    if (action === "attempts") {
      await loadAttempts(id);
      return;
    }

    await request(`/notifications/${id}/${action}`, { method: "POST" });
    await loadNotifications();
    if (state.selectedId === id) {
      await loadAttempts(id);
    }
  } catch (error) {
    setMessage(error.message, true);
  }
});

document.querySelector("#refresh-button").addEventListener("click", async () => {
  await loadNotifications();
  if (state.selectedId) {
    await loadAttempts(state.selectedId);
  }
});

function updateScheduleInputs() {
  delayRow.classList.toggle("hidden", scheduleMode.value !== "delay");
  runAtRow.classList.toggle("hidden", scheduleMode.value !== "run_at");
}

scheduleMode.addEventListener("change", updateScheduleInputs);

updateScheduleInputs();
loadNotifications().catch((error) => {
  summary.textContent = error.message;
});
