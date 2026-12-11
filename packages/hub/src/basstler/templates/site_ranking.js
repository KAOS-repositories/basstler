var siteRankingFileUrl = {{ ranking_panel.file_url | tojson }};
var siteRankingRecheckMilliseconds = {{ (ranking_panel.recheck_after_period.total_seconds() * 1000) | int }};
var siteRankingLongestWaitMilliseconds = {{ (ranking_panel.longest_wait_time.total_seconds() * 1000) | int }};

function siteShowHubTab(name) {
  document.querySelectorAll("[{{ vocabulary.ranking_panel_attribute.TAB }}]").forEach(function (tab) {
    var isSelected = tab.getAttribute("{{ vocabulary.ranking_panel_attribute.TAB }}") === name;
    tab.setAttribute("aria-selected", isSelected ? "true" : "false");
  });
  document.querySelectorAll("[{{ vocabulary.ranking_panel_attribute.TAB_PANEL }}]").forEach(function (panel) {
    panel.hidden = panel.getAttribute("{{ vocabulary.ranking_panel_attribute.TAB_PANEL }}") !== name;
  });
}

function siteShowHubTabOfAddress() {
  var name = decodeURIComponent(location.hash.slice(1));
  var panels = document.querySelectorAll("[{{ vocabulary.ranking_panel_attribute.TAB_PANEL }}]");
  var isTab = Array.prototype.some.call(panels, function (panel) {
    return panel.getAttribute("{{ vocabulary.ranking_panel_attribute.TAB_PANEL }}") === name;
  });
  siteShowHubTab(isTab ? name : "{{ vocabulary.hub_tab.REPOSITORIES }}");
}

function siteShowRankingStatus(text, link) {
  var status = document.querySelector("[{{ vocabulary.ranking_panel_attribute.STATUS }}]");
  status.textContent = text;
  if (link) {
    var anchor = document.createElement("a");
    anchor.href = link.address;
    anchor.textContent = link.label;
    status.appendChild(document.createTextNode(" "));
    status.appendChild(anchor);
  }
}

function sitePageRankingBuiltAt() {
  return document.querySelector("[{{ vocabulary.plan_time_attribute.REFRESHED }}]").getAttribute("datetime");
}

// The page's own address, asked for anew past every cache that holds the older ranking.
function siteRankingAddress(builtAt) {
  var address = new URL(location.href);
  address.searchParams.set("{{ vocabulary.ranking_address_parameter.BUILT_AT }}", builtAt);
  return address.toString();
}

function siteReadRanking() {
  return fetch(siteRankingFileUrl, { cache: "no-store" }).then(function (response) {
    if (!response.ok) {
      throw new Error("the ranking's file answered " + response.status);
    }
    return response.json();
  });
}

function siteBuildTimeOf(ranking) {
  return ranking["{{ vocabulary.ranking_build_time_key }}"];
}

function siteRankingIsNewer(ranking) {
  return Date.parse(siteBuildTimeOf(ranking)) > Date.parse(sitePageRankingBuiltAt());
}

function siteShowRankingUnreadable() {
  siteShowRankingStatus("Could not read the latest ranking; this one may be out of date.");
}

function siteOfferNewerRanking() {
  siteReadRanking().then(function (ranking) {
    if (siteRankingIsNewer(ranking)) {
      siteShowRankingStatus("A newer ranking is ready.", {
        address: siteRankingAddress(siteBuildTimeOf(ranking)),
        label: "Show it"
      });
    }
  }, siteShowRankingUnreadable);
}

// The locally served site builds anew when asked; the published one waits for its next build.
function siteAskForRebuild() {
  var form = document.querySelector("[{{ vocabulary.local_build_attribute.REBUILD_FORM }}]");
  if (!form) {
    return Promise.resolve();
  }
  return fetch(form.action || location.href, { method: "POST" }).then(function (response) {
    if (!response.ok) {
      throw new Error("the local server answered " + response.status);
    }
  });
}

function siteWaitForNewerRanking(button) {
  var deadline = Date.now() + siteRankingLongestWaitMilliseconds;
  button.disabled = true;
  siteShowRankingStatus("Waiting for a newer ranking…");

  function stopWaiting(text) {
    button.disabled = false;
    siteShowRankingStatus(text);
  }

  function check() {
    siteReadRanking().then(function (ranking) {
      if (siteRankingIsNewer(ranking)) {
        location.assign(siteRankingAddress(siteBuildTimeOf(ranking)));
      } else if (Date.now() >= deadline) {
        stopWaiting("No newer ranking was built in {{ '%g' | format(ranking_panel.longest_wait_time.total_seconds() / 60) }} minutes.");
      } else {
        setTimeout(check, siteRankingRecheckMilliseconds);
      }
    }, function () {
      button.disabled = false;
      siteShowRankingUnreadable();
    });
  }

  siteAskForRebuild().then(check, function () {
    stopWaiting("The local server did not start a new build.");
  });
}

function siteShowDay(identifier) {
  var days = document.querySelectorAll("[{{ vocabulary.ranking_panel_attribute.DAY_QUEUE }}]");
  var isDay = Array.prototype.some.call(days, function (day) {
    return day.getAttribute("{{ vocabulary.ranking_panel_attribute.DAY_QUEUE }}") === identifier;
  });
  if (!isDay) {
    return;
  }
  days.forEach(function (day) {
    day.hidden = day.getAttribute("{{ vocabulary.ranking_panel_attribute.DAY_QUEUE }}") !== identifier;
  });
  document.querySelector("[{{ vocabulary.ranking_panel_attribute.DAY_CHOICE }}]").value = identifier;
  localStorage.setItem("{{ vocabulary.ranking_storage_key.DAY_CHOICE }}", identifier);
}

function siteShowChosenDay() {
  var chosen = localStorage.getItem("{{ vocabulary.ranking_storage_key.DAY_CHOICE }}");
  if (chosen) {
    siteShowDay(chosen);
  }
}

window.addEventListener("hashchange", siteShowHubTabOfAddress);
siteShowHubTabOfAddress();
siteShowChosenDay();
siteOfferNewerRanking();
