/* Voyager Bench — vanilla JS. No frameworks, no external calls, no analytics.
   Data source: data/records.js (window.VB_DATA), with an http fetch() refresh
   when served over http(s). Everything renders from the version-controlled JSON. */
(function () {
  "use strict";

  function esc(s) {
    if (s === null || s === undefined) return "";
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function el(id) { return document.getElementById(id); }
  function fmt(x) { return (x === null || x === undefined) ? "n/a" : x; }
  function num(x, d) {
    if (x === null || x === undefined) return "n/a";
    return Number(x).toFixed(d === undefined ? 4 : d);
  }

  // Load bundled data (file:// safe). Try a live fetch when on http for freshness.
  function loadData(cb) {
    var data = window.VB_DATA || null;
    if (location.protocol === "http:" || location.protocol === "https:") {
      var names = ["meta", "leaderboard", "challenges", "datasets", "research"];
      var out = {}, pending = names.length, failed = false;
      names.forEach(function (n) {
        fetch("data/" + n + ".json").then(function (r) { return r.json(); })
          .then(function (j) { out[n] = j; done(); })
          .catch(function () { failed = true; done(); });
      });
      function done() {
        if (--pending === 0) cb(failed ? (data || out) : out);
      }
      return;
    }
    cb(data);
  }

  function dataErr(target) {
    var box = el(target);
    if (box) box.innerHTML = '<p class="err">Data bundle not loaded. Ensure data/records.js is present ' +
      '(or serve over http with <code>python3 -m http.server</code>).</p>';
  }

  // ---- renderers, dispatched by data-page on <body> ----
  var R = {};

  R.meta_notices = function (d, t) {
    var m = d.meta; if (!m) return;
    var box = el(t); if (!box) return;
    box.innerHTML = m.notices.map(function (n) { return '<div class="notice">' + autostrong(n) + '</div>'; }).join("");
  };
  function autostrong(s) {
    return esc(s).replace(/(PENDING|No clearance|placeholder \/ not yet available|NOT a claim)/g, "<strong>$1</strong>");
  }

  R.leaderboard = function (d, t) {
    var lb = d.leaderboard; if (!lb) return dataErr(t);
    var b = lb.benchmark;
    var head = '<div class="panel"><div class="meta-row" style="margin-bottom:8px">' +
      '<span class="badge flagship">FLAGSHIP</span> <span class="badge ver">build-ready</span></div>' +
      '<h2 style="margin-top:4px">' + esc(b.public_title) + '</h2>' +
      '<div class="kv small">' +
      '<dt>Benchmark id</dt><dd class="mono">' + esc(b.id) + '</dd>' +
      '<dt>Version</dt><dd>' + esc(b.version) + '</dd>' +
      '<dt>Metric</dt><dd>' + esc(b.metric) + '</dd>' +
      '<dt>The bar</dt><dd>' + esc(b.the_bar) + '</dd>' +
      '<dt>Reliability</dt><dd>' + esc(b.reliability_note) + '</dd>' +
      '</div>' +
      '<div class="notice"><strong>Comparability.</strong> ' + esc(b.comparability_caveat) + '</div></div>';

    var cols = ["Rank", "Model", "Architecture", "Fidelity (Γ / Δ vs template)", "Generalization",
      "Inference runtime", "Memory", "Hardware", "Bench version", "Verification", "Reproduction"];
    var rows = lb.rows.map(function (r) {
      var cls = (r.rank === "bar") ? "bar" : (r.rank === "floor" ? "floor" : "");
      var f = r.fidelity;
      var fid = "Γ " + num(f.mean_gamma, 4);
      if (f.mean_delta_vs_template !== null && f.mean_delta_vs_template !== undefined) {
        var dv = f.mean_delta_vs_template;
        fid += " &nbsp; Δ " + (dv >= 0 ? "+" : "") + num(dv, 4);
      }
      if (f.delta_ci95) fid += "<br><span class='muted small'>CI [" + num(f.delta_ci95[0], 3) + ", " + num(f.delta_ci95[1], 3) + "]</span>";
      if (f.frac_of_ceiling !== null && f.frac_of_ceiling !== undefined) fid += "<br><span class='muted small'>" + num(f.frac_of_ceiling, 2) + "× ceiling</span>";
      var nsub = [];
      if (f.n_cells !== null && f.n_cells !== undefined) nsub.push("n=" + f.n_cells + " cells");
      else nsub.push("n=available subset");
      if (f.n_above_mde) nsub.push(f.n_above_mde + " > MDE");
      fid += "<br><span class='muted small'>" + esc(nsub.join(" · ")) + "</span>";
      var vbadge = '<span class="badge ver">' + esc(r.verification) + '</span>';
      return '<tr class="' + cls + '">' +
        '<td class="num">' + esc(String(r.rank)) + '</td>' +
        '<td>' + esc(r.model) + '<br><span class="muted small">' + esc(r.role) + '</span></td>' +
        '<td><span class="mono">' + esc(r.architecture) + '</span></td>' +
        '<td class="num">' + fid + '</td>' +
        '<td class="small muted">' + esc(r.generalization) + '</td>' +
        '<td class="small">' + esc(r.inference_runtime) + '</td>' +
        '<td class="small">' + esc(r.memory) + '</td>' +
        '<td class="small">' + esc(r.hardware) + '</td>' +
        '<td class="small">' + esc(r.benchmark_version) + '</td>' +
        '<td>' + vbadge + '</td>' +
        '<td class="small mono">' + esc(r.reproduction) + '</td>' +
        '</tr>';
    }).join("");
    var note = lb.rows.map(function (r) {
      if (!r.fidelity.note) return "";
      return '<li><strong>' + esc(r.model) + ':</strong> ' + esc(r.fidelity.note) + '</li>';
    }).join("");
    el(t).innerHTML = head +
      '<div class="table-scroll" style="margin-top:16px"><table><thead><tr>' +
      cols.map(function (c) { return "<th>" + c + "</th>"; }).join("") +
      '</tr></thead><tbody>' + rows + '</tbody></table></div>' +
      '<section><h3>Per-row notes (verbatim from the committed records)</h3><ul class="tight small">' + note + '</ul></section>';
  };

  R.challenges = function (d, t) {
    var c = d.challenges; if (!c) return dataErr(t);
    var box = el(t);
    var badgeClass = { "flagship-ready": "flagship", "build-ready": "ready", "flagged-positive": "flagged", "null-benchmark": "null", "placeholder": "placeholder" };
    function card(card) {
      var fam = '<span class="badge ' + (card.family === "scientific" ? "sci" : "agent") + '">' + esc(card.family) + '</span>';
      var mb = '<span class="badge ' + (badgeClass[card.maturity] || "placeholder") + '">' + esc(card.maturity) + '</span>';
      var bl = (card.baselines || []).map(function (b) { return "<li>" + esc(b) + "</li>"; }).join("");
      var lb = card.has_leaderboard ? ' &middot; <a href="leaderboard.html">leaderboard &rarr;</a>' : '';
      return '<div class="card" data-family="' + esc(card.family) + '" data-maturity="' + esc(card.maturity) + '">' +
        '<div class="card-head"><h3>' + esc(card.public_title) + (card.flagship ? ' ★' : '') + '</h3></div>' +
        '<div class="meta-row">' + fam + mb + '<span class="badge ver mono">' + esc(card.id) + '</span></div>' +
        '<p class="q">' + esc(card.question) + '</p>' +
        '<dl>' +
        '<dt>Task</dt><dd>' + esc(card.task) + '</dd>' +
        '<dt>Metric</dt><dd>' + esc(card.metric) + '</dd>' +
        '<dt>Bar</dt><dd>' + esc(card.the_bar) + '</dd>' +
        '<dt>Reference</dt><dd>' + esc(card.reference) + '</dd>' +
        '<dt>Headroom</dt><dd>' + esc(card.headroom) + '</dd>' +
        '<dt>Data</dt><dd>' + esc(card.data.provider) + ' · ' + esc(card.data.dataset) + '<br><span class="muted">' + esc(card.data.redistribution) + ' · ' + esc(card.data.compute) + '</span></dd>' +
        '</dl>' +
        '<details><summary class="small muted">baselines</summary><ul class="tight small">' + bl + '</ul></details>' +
        '<div class="scope"><strong>Honest scope:</strong> ' + esc(card.honest_scope) + '</div>' +
        '<div class="small muted mono">repro: ' + esc(card.reproduction) + lb + '</div>' +
        '</div>';
    }
    box.innerHTML = c.cards.map(card).join("");
    // filters
    var fbar = el("filters");
    if (fbar) {
      fbar.addEventListener("click", function (e) {
        if (e.target.tagName !== "BUTTON") return;
        var key = e.target.getAttribute("data-filter");
        [].forEach.call(fbar.querySelectorAll("button"), function (b) { b.classList.toggle("active", b === e.target); });
        [].forEach.call(box.querySelectorAll(".card"), function (cd) {
          var show = key === "all" || cd.getAttribute("data-family") === key || cd.getAttribute("data-maturity") === key;
          cd.style.display = show ? "" : "none";
        });
      });
    }
  };

  R.datasets = function (d, t) {
    var ds = d.datasets; if (!ds) return dataErr(t);
    var leg = Object.keys(ds.redistribution_legend).map(function (k) {
      return "<li><strong>" + esc(k) + ":</strong> " + esc(ds.redistribution_legend[k]) + "</li>";
    }).join("");
    var rows = ds.datasets.map(function (r) {
      return '<tr>' +
        '<td><span class="mono">' + esc(r.id) + '</span><br><span class="small">' + esc(r.name) + '</span></td>' +
        '<td class="small">' + esc(r.provider) + '<br><span class="muted">' + esc(r.species) + '</span></td>' +
        '<td class="small">' + esc(r.modality) + '</td>' +
        '<td class="small mono">' + esc(r.doi) + '</td>' +
        '<td class="small">' + esc(r.license) + '<br><span class="badge ver">' + esc(r.redistribution) + '</span></td>' +
        '<td class="small">' + esc(r.access) + '<br><span class="muted">' + esc(r.size) + '</span></td>' +
        '<td class="small">' + (r.used_by || []).map(esc).join("<br>") + '</td>' +
        '<td class="small"><a href="' + esc(r.repo_url) + '" rel="noopener noreferrer">source ↗</a></td>' +
        '</tr>';
    }).join("");
    el(t).innerHTML =
      '<div class="notice"><strong>Policy.</strong> ' + esc(ds.policy) + '</div>' +
      '<div class="table-scroll"><table><thead><tr>' +
      ['Dataset', 'Provider / species', 'Modality', 'DOI', 'License / redistribution', 'Access / size', 'Used by', 'Link'].map(function (c) { return "<th>" + c + "</th>"; }).join("") +
      '</tr></thead><tbody>' + rows + '</tbody></table></div>' +
      '<section><h3>Redistribution legend</h3><ul class="tight small">' + leg + '</ul></section>';
  };

  R.research = function (d, t) {
    var rs = d.research; if (!rs) return dataErr(t);
    var order = { negative: 0, flagged: 1, positive: 2 };
    var items = rs.findings.slice().sort(function (a, b) { return (order[a.kind] || 9) - (order[b.kind] || 9); });
    var html = items.map(function (f) {
      var kb = { positive: "pos", negative: "neg", flagged: "flagged" }[f.kind] || "ver";
      return '<div class="finding ' + esc(f.kind) + '">' +
        '<div class="meta-row"><span class="badge ' + kb + '">' + esc(f.kind.toUpperCase()) + '</span><span class="badge ver mono">' + esc(f.id) + '</span></div>' +
        '<h3>' + esc(f.title) + '</h3>' +
        '<p class="small">' + esc(f.summary) + '</p>' +
        '<p class="dvb"><strong>Benchmark vs discovery:</strong> ' + esc(f.discovery_vs_benchmark) + '</p>' +
        '<p class="small muted mono">source: ' + esc(f.source) + '</p>' +
        '</div>';
    }).join("");
    el(t).innerHTML = '<div class="notice">' + esc(rs.framing) + '</div>' + html;
  };

  R.verification_scale = function (d, t) {
    var m = d.meta; if (!m) return;
    var box = el(t); if (!box) return;
    box.innerHTML = m.verification_scale.map(function (v) {
      return "<li><span class='badge ver'>" + esc(v.status) + "</span> " + esc(v.meaning) + "</li>";
    }).join("");
  };

  document.addEventListener("DOMContentLoaded", function () {
    var page = document.body.getAttribute("data-page");
    // active nav
    [].forEach.call(document.querySelectorAll("nav.main a"), function (a) {
      if (a.getAttribute("data-nav") === page) a.classList.add("active");
    });
    loadData(function (d) {
      if (!d) { ["mount", "lb", "challenge-cards", "ds", "research-list"].forEach(dataErr); return; }
      // run any renderer whose target exists on the page
      if (el("notices")) R.meta_notices(d, "notices");
      if (el("lb")) R.leaderboard(d, "lb");
      if (el("challenge-cards")) R.challenges(d, "challenge-cards");
      if (el("ds")) R.datasets(d, "ds");
      if (el("research-list")) R.research(d, "research-list");
      if (el("ver-scale")) R.verification_scale(d, "ver-scale");
      // home mini-stats
      if (el("home-counts")) {
        var sci = d.challenges.cards.filter(function (c) { return c.family === "scientific"; }).length;
        var ag = d.challenges.cards.filter(function (c) { return c.family === "agent"; }).length;
        el("home-counts").innerHTML =
          '<div class="card"><h3>' + sci + '</h3><p class="muted small">scientific benchmarks</p></div>' +
          '<div class="card"><h3>' + ag + '</h3><p class="muted small">agent benchmarks</p></div>' +
          '<div class="card"><h3>1</h3><p class="muted small">flagship with a live leaderboard</p></div>' +
          '<div class="card"><h3>$0</h3><p class="muted small">hosting cost (static site)</p></div>';
      }
    });
  });
})();
