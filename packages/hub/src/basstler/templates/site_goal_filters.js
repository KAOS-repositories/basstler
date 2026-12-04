// A goal page's milestone filters: one choice per kind (state, lane, repository, wave),
// combined, remembered per viewer, hiding the milestones and waves that do not match.

function goalFiltersMatch(card, chosen) {
  const repositories = (card.dataset.milestoneRepositories || "").split(" ");
  return (!chosen.state || card.dataset.milestoneState === chosen.state)
    && (!chosen.lane || card.dataset.milestoneLane === chosen.lane)
    && (!chosen.repository || repositories.includes(chosen.repository))
    && (!chosen.wave || card.dataset.milestoneWave === chosen.wave);
}

function goalFiltersApply(panel, chosen) {
  for (const button of panel.querySelectorAll("[data-filter-kind]")) {
    const current = chosen[button.dataset.filterKind] || "";
    button.setAttribute("aria-pressed", String(button.dataset.filterValue === current));
  }
  let shown = 0;
  for (const card of document.querySelectorAll(".milestone")) {
    card.hidden = !goalFiltersMatch(card, chosen);
    if (!card.hidden) shown += 1;
  }
  for (const wave of document.querySelectorAll(".goal-wave")) {
    wave.hidden = !wave.querySelector(".milestone:not([hidden])");
  }
  panel.querySelector("[data-goal-filters-empty]").hidden = shown > 0;
}

function goalFiltersStart() {
  const panel = document.querySelector("[data-goal-filters]");
  if (!panel) return;
  const storageKey = "goal-filters:" + location.pathname;
  let chosen = {};
  try {
    chosen = JSON.parse(localStorage.getItem(storageKey) || "{}");
  } catch (error) {
    chosen = {};
  }
  const offered = (kind, value) => Boolean(panel.querySelector(
    `[data-filter-kind="${kind}"][data-filter-value="${CSS.escape(value)}"]`));
  for (const kind of Object.keys(chosen)) {
    if (typeof chosen[kind] !== "string" || !offered(kind, chosen[kind])) delete chosen[kind];
  }
  panel.addEventListener("click", (event) => {
    const button = event.target.closest("[data-filter-kind]");
    if (!button) return;
    chosen[button.dataset.filterKind] = button.dataset.filterValue;
    try {
      localStorage.setItem(storageKey, JSON.stringify(chosen));
    } catch (error) {
      // A viewer without storage keeps the choice for this visit only.
    }
    goalFiltersApply(panel, chosen);
  });
  goalFiltersApply(panel, chosen);
}

goalFiltersStart();
