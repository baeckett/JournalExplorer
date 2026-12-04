/* JournalExplorer — Interactive Authors, Themes & Agna-Compatible Networks */
(function () {
  var state = {
    data: null,
    networks: null,
    articleById: {},
    authorByName: {},
    themeByTerm: {},
    discByName: {},
    tab: "themes",
    discipline: "ALL",
    statsDisc: "",
    query: "",
    selected: null, // { kind: "author" | "theme" | "article" | "node" | "discipline", id: ... }
    netMode: "bipartite", // bipartite | coauthorship | topics
    netLayout: "force",   // force | bipartite
    netMinWeight: 1,
    netZoom: 1,
    netPanX: 0,
    netPanY: 0,
    netDragging: false,
    netDragStartX: 0,
    netDragStartY: 0,
    artLang: "ALL",
    artType: "ALL",
    artYear: "ALL",
    artSort: "newest",
    artLimit: 50
  };

  function slugify(s) {
    return String(s || "journal_explorer")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "_")
      .replace(/^_+|_+$/g, "") || "journal_explorer";
  }

  function defaultMinWeight(mode) {
    var net = state.networks && state.networks[mode];
    if (!net || !net.edges || !net.edges.length) return 1;
    var target = mode === "coauthorship" ? 1 : (mode === "topics" ? 3 : 2);
    while (target > 1) {
      var cnt = net.edges.filter(function (e) { return e.weight >= target; }).length;
      if (cnt >= 10) return target;
      target--;
    }
    return 1;
  }

  function maxEdgeWeight(mode) {
    var net = state.networks && state.networks[mode];
    if (!net || !net.edges || !net.edges.length) return 2;
    var mx = 1;
    net.edges.forEach(function (e) { if (e.weight > mx) mx = e.weight; });
    return Math.max(2, Math.min(mx, 10));
  }

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fold(s) {
    return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  }

  function matchesDiscipline(discs) {
    if (state.discipline === "ALL") return true;
    return (discs || []).indexOf(state.discipline) !== -1;
  }

  function matchesQuery(text) {
    if (!state.query) return true;
    return fold(text).indexOf(fold(state.query)) !== -1;
  }

  function renderDisciplines() {
    var bar = document.getElementById("disc-bar");
    var html = '<button type="button" class="disc-pill" data-disc="ALL" aria-pressed="' + (state.discipline === "ALL") + '">All Disciplines (' + state.data.stats.articles + ")</button>";
    state.data.disciplines.forEach(function (d) {
      var active = state.discipline === d.name;
      html += '<button type="button" class="disc-pill" data-disc="' + esc(d.name) + '" aria-pressed="' + active + '">' + esc(d.name) + " &middot; " + d.count + "</button>";
    });
    bar.innerHTML = html;
    bar.querySelectorAll(".disc-pill").forEach(function (b) {
      b.addEventListener("click", function () {
        state.discipline = b.getAttribute("data-disc");
        state.artLimit = 40;
        if (state.discipline !== "ALL") {
          state.selected = { kind: "discipline", id: state.discipline };
          state.statsDisc = state.discipline;
        }
        renderDisciplines();
        renderAll();
      });
    });
  }

  function renderTimelineSVG(byYearMap, label) {
    var years = [];
    for (var y = state.data.stats.year_min; y <= state.data.stats.year_max; y++) years.push(y);
    var totals = state.data.stats.by_year;
    var maxV = 1;
    years.forEach(function (y) {
      var v = byYearMap ? (byYearMap[String(y)] || 0) : (totals[String(y)] || 0);
      if (v > maxV) maxV = v;
    });
    var W = 680, H = 175, padL = 28, padR = 10, padT = 18, padB = 26;
    var bw = (W - padL - padR) / years.length;
    var bars = "";
    years.forEach(function (y, i) {
      var v = byYearMap ? (byYearMap[String(y)] || 0) : (totals[String(y)] || 0);
      var bh = Math.round(((H - padT - padB) * v) / maxV);
      var x = padL + i * bw + 2;
      var yPos = H - padB - bh;
      var cls = "timeline-bar" + (byYearMap && v > 0 ? " hi" : "");
      bars += '<rect class="' + cls + '" x="' + x.toFixed(1) + '" y="' + yPos + '" width="' + Math.max(4, bw - 4).toFixed(1) + '" height="' + Math.max(1, bh) + '" rx="2" data-year="' + y + '"><title>' + y + ": " + v + " works</title></rect>";
      if (i % 2 === 0 || i === years.length - 1) {
        bars += '<text class="timeline-lbl" x="' + (x + (bw - 4) / 2).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle">' + String(y).slice(2) + "</text>";
      }
      if (v > 0 && (byYearMap || v === maxV)) {
        bars += '<text class="timeline-lbl" x="' + (x + (bw - 4) / 2).toFixed(1) + '" y="' + Math.max(11, yPos - 4) + '" text-anchor="middle">' + v + "</text>";
      }
    });
    return (
      '<svg class="timeline-svg" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Publication timeline ' + esc(label) + '">' +
      '<line x1="' + padL + '" y1="' + (H - padB) + '" x2="' + (W - padR) + '" y2="' + (H - padB) + '" stroke="var(--line)" stroke-width="1"/>' +
      bars +
      "</svg>"
    );
  }

  function renderArticleListHTML(ids, maxItems) {
    var slice = ids.slice(0, maxItems || 30);
    if (!slice.length) return '<p class="panel-note">No matching articles.</p>';
    var html = '<ul class="art-list">';
    slice.forEach(function (id) {
      var a = state.articleById[id];
      if (!a) return;
      var auLinks = a.authors.map(function (au) {
        return '<button type="button" class="au-mention" data-author-tip="' + esc(au) + '" data-jump-author="' + esc(au) + '">' + esc(au) + "</button>";
      }).join(", ");
      var hasUrl = a.url && a.url !== "#";
      var titleEl = hasUrl
        ? '<a class="art-title" href="' + esc(a.url) + '" target="_blank" rel="noopener" data-article-tip="' + esc(a.id) + '">' + esc(a.title) + "</a>"
        : '<button type="button" class="art-title" style="background:none;border:0;padding:0;text-align:left;cursor:pointer;font:inherit;font-weight:600;color:var(--brown)" data-article-tip="' + esc(a.id) + '" data-inspect-article="' + esc(a.id) + '">' + esc(a.title) + "</button>";
      html +=
        '<li class="art-item">' +
        '<div class="art-head"><span>' + a.year + (a.vol ? " &middot; Vol. " + esc(a.vol) : "") + " &middot; " + esc(a.disciplines[0] || "") + "</span><span>" + esc(a.lang.toUpperCase()) + "</span></div>" +
        titleEl +
        '<p class="art-au">' + auLinks + "</p>" +
        '<div class="art-links">' +
        (a.pdf ? '<a href="' + esc(a.pdf) + '" target="_blank" rel="noopener">PDF</a>' : "") +
        (a.doi ? '<a href="https://doi.org/' + esc(a.doi) + '" target="_blank" rel="noopener">DOI</a>' : "") +
        '<button type="button" class="chip" data-inspect-article="' + esc(a.id) + '">Inspect &amp; Related</button>' +
        "</div></li>";
    });
    html += "</ul>";
    return html;
  }

  function renderThemesTab() {
    var left = document.getElementById("left-col");
    var filtered = state.data.themes.filter(function (t) {
      return matchesDiscipline(t.disciplines) && matchesQuery(t.term + " " + t.top_authors.join(" "));
    });
    var maxCnt = filtered.length ? filtered[0].count : 1;
    var activeTheme = state.selected && state.selected.kind === "theme" ? state.themeByTerm[state.selected.id] : null;
    var activeDisc = state.selected && state.selected.kind === "discipline" ? state.discByName[state.selected.id] : null;
    var activeDiscObj = activeDisc || (state.discipline !== "ALL" ? state.discByName[state.discipline] : null);

    var discTagsHtml = state.data.disciplines.map(function (d) {
      var sel = activeDisc && activeDisc.name === d.name ? " selected" : "";
      return '<button type="button" class="theme-tag' + sel + '" data-inspect-disc="' + esc(d.name) + '" style="font-size:1.02em;font-weight:600">' + esc(d.name) + '<span class="cnt">' + d.count + "</span></button>";
    }).join("");

    var tagsHtml = filtered.slice(0, 110).map(function (t) {
      var scale = 0.84 + 0.44 * Math.sqrt(t.count / maxCnt);
      var sel = activeTheme && activeTheme.term === t.term ? " selected" : "";
      return '<button type="button" class="theme-tag' + sel + '" data-theme-term="' + esc(t.term) + '" style="font-size:' + scale.toFixed(2) + 'em">' + esc(t.term) + '<span class="cnt">' + t.count + "</span></button>";
    }).join("");

    var yrSpan = state.data.stats.year_min + "–" + state.data.stats.year_max;
    var timelineMap = activeTheme ? activeTheme.by_year : (activeDiscObj ? activeDiscObj.by_year : null);
    var timelineTitle = activeTheme ? "Timeline — " + activeTheme.term : (activeDiscObj ? "Timeline — " + activeDiscObj.name : "Publication Timeline (" + yrSpan + ")");

    left.innerHTML =
      '<div class="panel">' +
      '<div class="panel-head"><h2>Disciplines (Journal Sections)</h2><span class="panel-note">Click any discipline to inspect authors, themes &amp; timeline</span></div>' +
      '<div class="theme-cloud">' + discTagsHtml + "</div>" +
      "</div>" +
      '<div class="panel">' +
      '<div class="panel-head"><h2>Recurring Themes &amp; Concepts</h2><span class="panel-note">' + filtered.length + " themes shown &middot; click any theme to inspect</span></div>" +
      '<div class="theme-cloud">' + (tagsHtml || '<p class="panel-note">No themes match your current filter.</p>') + "</div>" +
      "</div>" +
      '<div class="panel">' +
      '<div class="panel-head"><h2>' + esc(timelineTitle) + '</h2><span class="panel-note">Click any year bar to browse that volume</span></div>' +
      renderTimelineSVG(timelineMap, timelineTitle) +
      "</div>";

    left.querySelectorAll("[data-inspect-disc]").forEach(function (b) {
      b.addEventListener("click", function () {
        var dn = b.getAttribute("data-inspect-disc");
        state.selected = { kind: "discipline", id: dn };
        state.statsDisc = dn;
        renderThemesTab();
        renderInspector();
      });
    });
    left.querySelectorAll(".theme-tag[data-theme-term]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.selected = { kind: "theme", id: b.getAttribute("data-theme-term") };
        renderThemesTab();
        renderInspector();
      });
    });
    left.querySelectorAll(".timeline-bar").forEach(function (r) {
      r.addEventListener("click", function () {
        state.artYear = r.getAttribute("data-year");
        setTab("articles");
      });
    });
  }

  function renderAuthorsTab() {
    var left = document.getElementById("left-col");
    var filtered = state.data.authors.filter(function (a) {
      return matchesDiscipline(a.disciplines) && matchesQuery(a.name + " " + a.aliases.join(" ") + " " + a.top_themes.join(" "));
    });
    var activeAu = state.selected && state.selected.kind === "author" ? state.selected.id : null;
    var cards = filtered.slice(0, 120).map(function (a) {
      var span = a.years[0] === a.years[a.years.length - 1] ? String(a.years[0]) : a.years[0] + "–" + a.years[a.years.length - 1];
      var sel = activeAu === a.name ? " selected" : "";
      return (
        '<button type="button" class="author-card' + sel + '" data-author-name="' + esc(a.name) + '" data-author-tip="' + esc(a.name) + '">' +
        '<span class="author-name">' + esc(a.name) + "</span>" +
        '<span class="author-sub">' + a.count + (a.count === 1 ? " work" : " works") + " &middot; " + span + "</span>" +
        '<span class="author-disc">' + esc(a.disciplines[0] || "Humanities") + "</span>" +
        "</button>"
      );
    }).join("");

    left.innerHTML =
      '<div class="panel">' +
      '<div class="panel-head"><h2>Authors Directory</h2><span class="panel-note">' + filtered.length + " authors &middot; sorted by publications</span></div>" +
      '<div class="authors-grid">' + (cards || '<p class="panel-note">No authors match your filter.</p>') + "</div>" +
      "</div>";

    left.querySelectorAll(".author-card").forEach(function (b) {
      b.addEventListener("click", function () {
        state.selected = { kind: "author", id: b.getAttribute("data-author-name") };
        renderAuthorsTab();
        renderInspector();
      });
    });
  }

  function getFilteredNetwork() {
    var net = state.networks[state.netMode];
    var minW = state.netMinWeight;
    var nodeMap = {};
    net.nodes.forEach(function (n) { nodeMap[n.id] = n; });

    var edges = net.edges.filter(function (e) {
      if (e.weight < minW) return false;
      var u = nodeMap[e.source], v = nodeMap[e.target];
      if (!u || !v) return false;
      if (state.discipline !== "ALL" && u.discipline !== state.discipline && v.discipline !== state.discipline) return false;
      return true;
    });

    var activeIds = {};
    edges.forEach(function (e) { activeIds[e.source] = true; activeIds[e.target] = true; });
    var nodes = net.nodes.filter(function (n) { return !!activeIds[n.id]; });
    return { metrics: net.metrics, nodes: nodes, edges: edges };
  }

  function exportGraphML() {
    var g = getFilteredNetwork();
    var slug = slugify(state.data.journal);
    var lines = [
      '<?xml version="1.0" encoding="UTF-8"?>',
      '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">',
      '  <key id="d0" for="node" attr.name="label" attr.type="string"/>',
      '  <key id="d1" for="node" attr.name="kind" attr.type="string"/>',
      '  <key id="d2" for="node" attr.name="discipline" attr.type="string"/>',
      '  <key id="d3" for="edge" attr.name="weight" attr.type="int"/>',
      '  <graph id="' + esc(slug + "_" + state.netMode) + '" edgedefault="undirected">'
    ];
    g.nodes.forEach(function (n) {
      lines.push('    <node id="' + esc(n.id) + '"><data key="d0">' + esc(n.label) + '</data><data key="d1">' + esc(n.kind) + '</data><data key="d2">' + esc(n.discipline) + "</data></node>");
    });
    g.edges.forEach(function (e, i) {
      lines.push('    <edge id="e' + i + '" source="' + esc(e.source) + '" target="' + esc(e.target) + '"><data key="d3">' + e.weight + "</data></edge>");
    });
    lines.push("  </graph>", "</graphml>");
    var blob = new Blob([lines.join("\n")], { type: "application/xml" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = slug + "_" + state.netMode + "_agna.graphml";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  function renderNetworksTab() {
    var left = document.getElementById("left-col");
    var g = getFilteredNetwork();
    var W = 820, H = 540;

    // Compute screen coordinates (Force-Directed or Bipartite Columns)
    var pos = {};
    if (state.netMode === "bipartite" && state.netLayout === "bipartite") {
      var leftN = g.nodes.filter(function (n) { return n.kind === "author"; }).sort(function (a, b) { return b.wdegree - a.wdegree; });
      var rightN = g.nodes.filter(function (n) { return n.kind === "theme"; }).sort(function (a, b) { return b.wdegree - a.wdegree; });
      leftN.forEach(function (n, i) {
        pos[n.id] = { x: 210, y: 28 + (i * (H - 56)) / Math.max(1, leftN.length - 1) };
      });
      rightN.forEach(function (n, i) {
        pos[n.id] = { x: W - 210, y: 28 + (i * (H - 56)) / Math.max(1, rightN.length - 1) };
      });
    } else {
      g.nodes.forEach(function (n) {
        pos[n.id] = { x: n.x * W, y: n.y * H };
      });
    }

    var selId = state.selected && state.selected.kind === "node" ? state.selected.id : null;
    var neighbors = {};
    if (selId) {
      neighbors[selId] = true;
      g.edges.forEach(function (e) {
        if (e.source === selId) neighbors[e.target] = true;
        if (e.target === selId) neighbors[e.source] = true;
      });
    }

    var edgeSvg = g.edges.map(function (e) {
      var p1 = pos[e.source], p2 = pos[e.target];
      if (!p1 || !p2) return "";
      var mx = (p1.x + p2.x) / 2, my = (p1.y + p2.y) / 2 - 14;
      var cls = "net-edge" + (selId ? ((e.source === selId || e.target === selId) ? " hi" : " dim") : "");
      var sw = Math.min(4, 0.8 + e.weight * 0.65);
      return '<path class="' + cls + '" d="M' + p1.x.toFixed(1) + "," + p1.y.toFixed(1) + " Q" + mx.toFixed(1) + "," + my.toFixed(1) + " " + p2.x.toFixed(1) + "," + p2.y.toFixed(1) + '" stroke-width="' + sw.toFixed(1) + '"/>';
    }).join("");

    var maxDeg = 1;
    g.nodes.forEach(function (n) { if (n.degree > maxDeg) maxDeg = n.degree; });

    var nodeSvg = g.nodes.map(function (n) {
      var p = pos[n.id];
      if (!p) return "";
      var r = 5 + 11 * Math.sqrt(n.degree / maxDeg);
      var isSel = selId === n.id;
      var isDim = selId && !neighbors[n.id];
      var matchQ = state.query && matchesQuery(n.label);
      var fill = n.kind === "author" ? "var(--brown)" : "var(--accent)";
      var stroke = isSel || matchQ ? "#D97706" : "var(--surface)";
      var sw = isSel || matchQ ? 2.8 : 1.4;
      var shape = n.kind === "author"
        ? '<circle cx="0" cy="0" r="' + r.toFixed(1) + '" fill="' + fill + '" stroke="' + stroke + '" stroke-width="' + sw + '"/>'
        : '<rect x="' + (-r).toFixed(1) + '" y="' + (-r).toFixed(1) + '" width="' + (r * 2).toFixed(1) + '" height="' + (r * 2).toFixed(1) + '" rx="3" transform="rotate(45)" fill="' + fill + '" stroke="' + stroke + '" stroke-width="' + sw + '"/>';

      var showLbl = isSel || matchQ || n.degree >= Math.max(3, maxDeg * 0.38) || (state.netLayout === "bipartite" && g.nodes.length <= 70);
      var lblAnchor = "middle", lblX = 0, lblY = -(r + 5);
      if (state.netMode === "bipartite" && state.netLayout === "bipartite") {
        lblY = 3;
        if (n.kind === "author") { lblAnchor = "end"; lblX = -(r + 6); }
        else { lblAnchor = "start"; lblX = r + 6; }
      }
      var lbl = showLbl ? '<text class="net-node-lbl" x="' + lblX + '" y="' + lblY + '" text-anchor="' + lblAnchor + '">' + esc(n.label) + "</text>" : "";
      var auTipAttr = n.kind === "author" ? ' data-author-tip="' + esc(n.label) + '"' : "";
      return '<g class="net-node' + (isDim ? " dim" : "") + '" data-node-id="' + esc(n.id) + '"' + auTipAttr + ' transform="translate(' + p.x.toFixed(1) + "," + p.y.toFixed(1) + ')">' + shape + lbl + "</g>";
    }).join("");

    var tx = state.netPanX, ty = state.netPanY, sc = state.netZoom;
    left.innerHTML =
      '<div class="panel">' +
      '<div class="net-toolbar">' +
        '<div class="net-seg" role="group" aria-label="Network type">' +
          '<button type="button" class="net-btn" data-netmode="bipartite" aria-pressed="' + (state.netMode === "bipartite") + '">2-Mode: Authors &times; Themes</button>' +
          '<button type="button" class="net-btn" data-netmode="coauthorship" aria-pressed="' + (state.netMode === "coauthorship") + '">Authors Co-Authorship</button>' +
          '<button type="button" class="net-btn" data-netmode="topics" aria-pressed="' + (state.netMode === "topics") + '">Topic Co-Occurrence</button>' +
        "</div>" +
        '<div class="net-controls">' +
          '<label>Min weight: <strong id="minw-val">' + state.netMinWeight + '</strong> <input type="range" id="net-minw" min="1" max="' + maxEdgeWeight(state.netMode) + '" value="' + state.netMinWeight + '"></label>' +
          (state.netMode === "bipartite"
            ? '<button type="button" class="net-btn" id="net-layout-btn">' + (state.netLayout === "force" ? "Bipartite Columns" : "Force-Directed") + "</button>"
            : "") +
          '<button type="button" class="net-btn" id="net-export-btn">Export GraphML (Agna)</button>' +
        "</div>" +
      "</div>" +
      '<div class="net-stage" id="net-stage">' +
        '<svg class="net-svg" id="net-svg" viewBox="0 0 ' + W + " " + H + '">' +
          '<g id="net-viewport" transform="translate(' + tx + "," + ty + ") scale(" + sc + ')">' +
            edgeSvg + nodeSvg +
          "</g>" +
        "</svg>" +
        '<div class="net-legend">' +
          '<span>&#9679; Author</span><span>&#9670; Theme</span><span>' + g.nodes.length + " nodes &middot; " + g.edges.length + " edges</span>" +
        "</div>" +
        '<div class="net-zoom">' +
          '<button type="button" id="z-in" title="Zoom in">+</button>' +
          '<button type="button" id="z-out" title="Zoom out">&minus;</button>' +
          '<button type="button" id="z-rst" title="Reset view">&#8634;</button>' +
        "</div>" +
      "</div>" +
      "</div>";

    left.querySelectorAll("[data-netmode]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.netMode = b.getAttribute("data-netmode");
        state.netMinWeight = defaultMinWeight(state.netMode);
        state.netZoom = 1; state.netPanX = 0; state.netPanY = 0;
        state.selected = null;
        renderNetworksTab();
        renderInspector();
      });
    });
    var minw = document.getElementById("net-minw");
    if (minw) {
      minw.addEventListener("input", function () {
        state.netMinWeight = parseInt(minw.value, 10) || 1;
        renderNetworksTab();
        renderInspector();
      });
    }
    var layBtn = document.getElementById("net-layout-btn");
    if (layBtn) {
      layBtn.addEventListener("click", function () {
        state.netLayout = state.netLayout === "force" ? "bipartite" : "force";
        renderNetworksTab();
      });
    }
    document.getElementById("net-export-btn").addEventListener("click", exportGraphML);

    // Zoom & pan
    function updateTransform() {
      var vp = document.getElementById("net-viewport");
      if (vp) vp.setAttribute("transform", "translate(" + state.netPanX + "," + state.netPanY + ") scale(" + state.netZoom + ")");
    }
    document.getElementById("z-in").addEventListener("click", function () { state.netZoom = Math.min(3.2, state.netZoom * 1.25); updateTransform(); });
    document.getElementById("z-out").addEventListener("click", function () { state.netZoom = Math.max(0.5, state.netZoom / 1.25); updateTransform(); });
    document.getElementById("z-rst").addEventListener("click", function () { state.netZoom = 1; state.netPanX = 0; state.netPanY = 0; state.selected = null; renderNetworksTab(); renderInspector(); });

    var stage = document.getElementById("net-stage");
    stage.addEventListener("mousedown", function (ev) {
      if (ev.target.closest(".net-node") || ev.target.closest(".net-zoom")) return;
      state.netDragging = true;
      state.netDragStartX = ev.clientX - state.netPanX;
      state.netDragStartY = ev.clientY - state.netPanY;
    });

    left.querySelectorAll(".net-node").forEach(function (el) {
      el.addEventListener("click", function (ev) {
        ev.stopPropagation();
        state.selected = { kind: "node", id: el.getAttribute("data-node-id") };
        renderNetworksTab();
        renderInspector();
      });
    });
  }

  function renderArticlesTab() {
    var left = document.getElementById("left-col");
    var years = Object.keys(state.data.stats.by_year).sort().reverse();
    var filtered = state.data.articles.filter(function (a) {
      if (!matchesDiscipline(a.disciplines)) return false;
      if (state.artLang !== "ALL" && a.lang !== state.artLang) return false;
      if (state.artType !== "ALL" && a.type !== state.artType) return false;
      if (state.artYear !== "ALL" && String(a.year) !== String(state.artYear)) return false;
      if (state.query && !matchesQuery(a.title + " " + a.title_en + " " + a.authors.join(" ") + " " + a.keywords.join(" ") + " " + a.doi)) return false;
      return true;
    });

    // Sort results
    filtered.sort(function (a, b) {
      if (state.artSort === "oldest") return a.year - b.year || a.id.localeCompare(b.id);
      if (state.artSort === "title") return a.title.localeCompare(b.title);
      if (state.artSort === "author") return (a.authors[0] || "").localeCompare(b.authors[0] || "");
      return b.year - a.year || a.id.localeCompare(b.id);
    });

    var hasActiveFilter = state.discipline !== "ALL" || state.artYear !== "ALL" || state.artLang !== "ALL" || state.artType !== "ALL" || !!state.query;
    var activeBits = [];
    if (state.discipline !== "ALL") activeBits.push(state.discipline);
    if (state.artYear !== "ALL") activeBits.push("Year: " + state.artYear);
    if (state.artLang !== "ALL") activeBits.push("Lang: " + state.artLang.toUpperCase());
    if (state.artType !== "ALL") activeBits.push(state.artType === "article" ? "Articles only" : "Book Reviews only");
    if (state.query) activeBits.push('Search: "' + state.query + '"');

    var yrSpan = state.data.stats.year_min + "–" + state.data.stats.year_max;
    var yrOpts = '<option value="ALL">All Years (' + yrSpan + ")</option>" + years.map(function (y) {
      return '<option value="' + y + '"' + (String(state.artYear) === y ? " selected" : "") + ">" + y + "</option>";
    }).join("");

    var langLabels = { en: "English (EN)", ro: "Romanian (RO)", fr: "French (FR)", de: "German (DE)", es: "Spanish (ES)", it: "Italian (IT)", pt: "Portuguese (PT)", pl: "Polish (PL)", hu: "Hungarian (HU)" };
    var langOpts = '<option value="ALL">All Languages</option>' + Object.keys(state.data.stats.languages || {}).map(function (code) {
      var lbl = langLabels[code] || code.toUpperCase();
      return '<option value="' + esc(code) + '"' + (state.artLang === code ? " selected" : "") + ">" + esc(lbl) + "</option>";
    }).join("");

    var shown = Math.min(filtered.length, state.artLimit);
    var noteText = "Showing " + shown + " of " + filtered.length + " matching works (out of " + state.data.articles.length + " total)";

    left.innerHTML =
      '<div class="panel">' +
      '<div class="panel-head"><h2>Article Browser</h2><span class="panel-note">' + esc(noteText) + "</span></div>" +
      '<div class="browser-filters">' +
        '<select id="f-year" aria-label="Filter by year">' + yrOpts + "</select>" +
        '<select id="f-lang" aria-label="Filter by language">' + langOpts + "</select>" +
        '<select id="f-type" aria-label="Filter by type">' +
          '<option value="ALL">Articles &amp; Reviews</option>' +
          '<option value="article"' + (state.artType === "article" ? " selected" : "") + ">Articles only</option>" +
          '<option value="review"' + (state.artType === "review" ? " selected" : "") + ">Book Reviews only</option>" +
        "</select>" +
        '<select id="f-sort" aria-label="Sort works">' +
          '<option value="newest"' + (state.artSort === "newest" ? " selected" : "") + ">Newest first</option>" +
          '<option value="oldest"' + (state.artSort === "oldest" ? " selected" : "") + ">Oldest first</option>" +
          '<option value="title"' + (state.artSort === "title" ? " selected" : "") + ">Title A–Z</option>" +
          '<option value="author"' + (state.artSort === "author" ? " selected" : "") + ">Author A–Z</option>" +
        "</select>" +
        (hasActiveFilter ? '<button type="button" class="net-btn" id="f-reset-btn">Reset all filters</button>' : "") +
      "</div>" +
      (hasActiveFilter ? '<p class="panel-note" style="margin:-6px 0 12px">Active filters: <strong>' + esc(activeBits.join(" · ")) + "</strong></p>" : "") +
      renderArticleListHTML(filtered.map(function (a) { return a.id; }), state.artLimit) +
      (filtered.length > state.artLimit
        ? '<p style="margin-top:14px;display:flex;gap:8px;flex-wrap:wrap"><button type="button" class="btn btn-ghost" id="load-more-btn">Show 50 more (' + (filtered.length - state.artLimit) + ' remaining)</button><button type="button" class="btn btn-ghost" id="load-all-btn">Show all ' + filtered.length + "</button></p>"
        : "") +
      "</div>";

    document.getElementById("f-year").addEventListener("change", function (e) { state.artYear = e.target.value; state.artLimit = 50; renderArticlesTab(); });
    document.getElementById("f-lang").addEventListener("change", function (e) { state.artLang = e.target.value; state.artLimit = 50; renderArticlesTab(); });
    document.getElementById("f-type").addEventListener("change", function (e) { state.artType = e.target.value; state.artLimit = 50; renderArticlesTab(); });
    document.getElementById("f-sort").addEventListener("change", function (e) { state.artSort = e.target.value; renderArticlesTab(); });
    var rst = document.getElementById("f-reset-btn");
    if (rst) {
      rst.addEventListener("click", function () {
        state.discipline = "ALL";
        state.artYear = "ALL";
        state.artLang = "ALL";
        state.artType = "ALL";
        state.query = "";
        state.artLimit = 50;
        var se = document.getElementById("exp-search");
        if (se) se.value = "";
        var sc = document.getElementById("exp-search-clear");
        if (sc) sc.hidden = true;
        renderDisciplines();
        renderArticlesTab();
      });
    }
    var lm = document.getElementById("load-more-btn");
    if (lm) lm.addEventListener("click", function () { state.artLimit += 50; renderArticlesTab(); });
    var la = document.getElementById("load-all-btn");
    if (la) la.addEventListener("click", function () { state.artLimit = filtered.length; renderArticlesTab(); });
    bindInspectorArticleClicks(left);
  }

  function renderStackedYearSVG() {
    var byY = state.data.stats.by_year_type || {};
    var years = Object.keys(byY).sort();
    var maxV = 1;
    years.forEach(function (y) {
      var tot = (byY[y].articles || 0) + (byY[y].reviews || 0);
      if (tot > maxV) maxV = tot;
    });
    var W = 680, H = 205, padL = 30, padR = 10, padT = 18, padB = 26;
    var bw = (W - padL - padR) / Math.max(1, years.length);
    var bars = "";
    years.forEach(function (y, i) {
      var a = byY[y].articles || 0;
      var r = byY[y].reviews || 0;
      var tot = a + r;
      var x = padL + i * bw + 2;
      var w = Math.max(5, bw - 4);
      var aH = Math.round(((H - padT - padB) * a) / maxV);
      var rH = Math.round(((H - padT - padB) * r) / maxV);
      var aY = H - padB - aH;
      var rY = aY - rH;
      bars +=
        '<g class="timeline-grp" data-year="' + y + '" style="cursor:pointer">' +
        '<title>' + y + ": " + a + " articles, " + r + " book reviews (" + tot + " total)</title>" +
        '<rect x="' + x.toFixed(1) + '" y="' + aY + '" width="' + w.toFixed(1) + '" height="' + Math.max(0, aH) + '" rx="2" fill="var(--brown)"/>' +
        (rH > 0 ? '<rect x="' + x.toFixed(1) + '" y="' + rY + '" width="' + w.toFixed(1) + '" height="' + rH + '" rx="2" fill="var(--accent)"/>' : "") +
        '<text class="timeline-lbl" x="' + (x + w / 2).toFixed(1) + '" y="' + Math.max(11, rY - 4) + '" text-anchor="middle">' + tot + "</text>" +
        (i % 2 === 0 || i === years.length - 1 ? '<text class="timeline-lbl" x="' + (x + w / 2).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle">' + String(y).slice(2) + "</text>" : "") +
        "</g>";
    });
    var yrSpan = state.data.stats.year_min + "–" + state.data.stats.year_max;
    return (
      '<svg class="timeline-svg" style="height:205px" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Articles and book reviews per year (' + yrSpan + ')">' +
      '<line x1="' + padL + '" y1="' + (H - padB) + '" x2="' + (W - padR) + '" y2="' + (H - padB) + '" stroke="var(--line)" stroke-width="1"/>' +
      bars +
      "</svg>"
    );
  }

  function renderHBarList(items, opts) {
    var maxV = items.length ? items[0].value : 1;
    return '<div class="hbar-list">' + items.map(function (it) {
      var pct = Math.max(4, Math.round((100 * it.value) / maxV));
      var extra = it.authorTip ? ' data-author-tip="' + esc(it.authorTip) + '"' : "";
      var act = it.actionAttr ? " " + it.actionAttr : "";
      return (
        '<button type="button" class="hbar-row"' + extra + act + ">" +
        '<span class="hbar-lbl" title="' + esc(it.label) + '">' + esc(it.label) + "</span>" +
        '<span class="hbar-track"><span class="hbar-fill' + (opts && opts.primary ? " primary" : "") + '" style="width:' + pct + '%"></span></span>' +
        '<span class="hbar-val">' + esc(it.display || it.value) + "</span>" +
        "</button>"
      );
    }).join("") + "</div>";
  }

  function renderStatsTab() {
    var left = document.getElementById("left-col");
    var st = state.data.stats;
    var yrSpan = st.year_min + "–" + st.year_max;
    var multiPct = Math.round((100 * (st.multi_author_works || 0)) / Math.max(1, st.articles));
    var langCount = Object.keys(st.languages || {}).length;

    var discItems = state.data.disciplines.map(function (d) {
      return { label: d.name, value: d.count, actionAttr: 'data-stat-disc="' + esc(d.name) + '"' };
    });
    var langNames = { en: "English (EN)", ro: "Romanian (RO)", fr: "French (FR)", de: "German (DE)", es: "Spanish (ES)", it: "Italian (IT)", pt: "Portuguese (PT)", pl: "Polish (PL)", hu: "Hungarian (HU)" };
    var langItems = Object.keys(st.languages).map(function (k) {
      var v = st.languages[k];
      return { label: langNames[k] || k.toUpperCase(), value: v, display: v + " (" + Math.round((100 * v) / Math.max(1, st.articles)) + "%)", actionAttr: 'data-stat-lang="' + esc(k) + '"' };
    });
    var topAuItems = state.data.authors.slice(0, 15).map(function (a) {
      return { label: a.name, value: a.count, authorTip: a.name, actionAttr: 'data-jump-author="' + esc(a.name) + '"' };
    });
    var topThItems = state.data.themes.slice(0, 15).map(function (t) {
      return { label: t.term, value: t.count, actionAttr: 'data-jump-theme="' + esc(t.term) + '"' };
    });

    var activeStatsDisc = state.discByName[state.statsDisc] || state.data.disciplines[0];
    var discSwitchBtns = state.data.disciplines.map(function (d) {
      var active = activeStatsDisc && d.name === activeStatsDisc.name;
      return '<button type="button" class="disc-pill" data-stats-disc-tab="' + esc(d.name) + '" aria-pressed="' + active + '">' + esc(d.name) + " (" + d.count + ")</button>";
    }).join("");
    var discAuthorItems = ((activeStatsDisc && activeStatsDisc.top_authors) || []).slice(0, 12).map(function (a) {
      var disp = a.articles + " art" + (a.reviews ? " / " + a.reviews + " rev" : "");
      return { label: a.name, value: a.count, display: disp, authorTip: a.name, actionAttr: 'data-jump-author="' + esc(a.name) + '"' };
    });

    left.innerHTML =
      '<div class="panel">' +
        '<div class="panel-head">' +
          '<h2>Journal Output &amp; Editorial Metrics (' + yrSpan + ')</h2>' +
          '<div class="chart-legend"><span><i class="chart-dot" style="background:var(--brown)"></i>Articles (' + st.articles_only + ')</span><span><i class="chart-dot" style="background:var(--accent)"></i>Book Reviews (' + st.reviews_only + ")</span></div>" +
        "</div>" +
        '<div class="stats-mini-grid">' +
          '<div class="stats-mini"><strong>' + st.avg_per_volume + "</strong><span>Avg. Works / Vol</span></div>" +
          '<div class="stats-mini"><strong>' + st.articles_only + " / " + st.reviews_only + "</strong><span>Articles / Reviews</span></div>" +
          '<div class="stats-mini"><strong>' + langCount + "</strong><span>" + (langCount === 1 ? "Language" : "Languages") + "</span></div>" +
          '<div class="stats-mini"><strong>' + multiPct + "%</strong><span>Co-Authored Works</span></div>" +
        "</div>" +
        renderStackedYearSVG() +
      "</div>" +
      '<div class="panel">' +
        '<div class="panel-head"><h2>Top Authors by Discipline — ' + esc(activeStatsDisc ? activeStatsDisc.name : "") + '</h2><span class="panel-note">Hover any author for profile &middot; click to inspect</span></div>' +
        '<div class="disc-bar" style="margin-bottom:12px">' + discSwitchBtns + "</div>" +
        renderHBarList(discAuthorItems, { primary: true }) +
      "</div>" +
      '<div class="charts-2col">' +
        '<div class="panel"><div class="panel-head"><h2>Works by Discipline</h2><span class="panel-note">Click to inspect</span></div>' + renderHBarList(discItems, { primary: true }) + "</div>" +
        '<div class="panel"><div class="panel-head"><h2>Publication Languages</h2><span class="panel-note">Click to browse</span></div>' + renderHBarList(langItems, {}) + "</div>" +
      "</div>" +
      '<div class="charts-2col">' +
        '<div class="panel"><div class="panel-head"><h2>Top 15 Authors (Overall)</h2><span class="panel-note">Hover for profile</span></div>' + renderHBarList(topAuItems, { primary: true }) + "</div>" +
        '<div class="panel"><div class="panel-head"><h2>Top 15 Recurring Themes</h2><span class="panel-note">Click to inspect</span></div>' + renderHBarList(topThItems, {}) + "</div>" +
      "</div>";

    left.querySelectorAll(".timeline-grp").forEach(function (g) {
      g.addEventListener("click", function () { state.artYear = g.getAttribute("data-year"); setTab("articles"); });
    });
    left.querySelectorAll("[data-stats-disc-tab]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.statsDisc = b.getAttribute("data-stats-disc-tab");
        state.selected = { kind: "discipline", id: state.statsDisc };
        renderStatsTab();
        renderInspector();
      });
    });
    left.querySelectorAll("[data-stat-disc]").forEach(function (b) {
      b.addEventListener("click", function () {
        var dn = b.getAttribute("data-stat-disc");
        state.statsDisc = dn;
        state.selected = { kind: "discipline", id: dn };
        renderStatsTab();
        renderInspector();
      });
    });
    left.querySelectorAll("[data-stat-lang]").forEach(function (b) {
      b.addEventListener("click", function () { state.artLang = b.getAttribute("data-stat-lang"); setTab("articles"); });
    });
    left.querySelectorAll("[data-jump-author]").forEach(function (b) {
      b.addEventListener("click", function () { state.selected = { kind: "author", id: b.getAttribute("data-jump-author") }; renderInspector(); });
    });
    left.querySelectorAll("[data-jump-theme]").forEach(function (b) {
      b.addEventListener("click", function () { state.selected = { kind: "theme", id: b.getAttribute("data-jump-theme") }; renderInspector(); });
    });
  }

  function bindInspectorArticleClicks(container) {
    container.querySelectorAll("[data-inspect-article]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.selected = { kind: "article", id: b.getAttribute("data-inspect-article") };
        renderInspector();
      });
    });
    container.querySelectorAll("[data-jump-author]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.selected = { kind: "author", id: b.getAttribute("data-jump-author") };
        renderInspector();
      });
    });
  }

  function renderInspector() {
    var right = document.getElementById("right-col");

    // Network summary panel when in Networks tab
    var netSummaryHtml = "";
    if (state.tab === "networks") {
      var m = state.networks[state.netMode].metrics;
      var topD = m.top_degree[0] ? m.top_degree[0].label + " (" + m.top_degree[0].value + ")" : "—";
      var topB = m.top_betweenness[0] ? m.top_betweenness[0].label + " (" + m.top_betweenness[0].value + ")" : "—";
      netSummaryHtml =
        '<div class="panel">' +
        '<p class="insp-kicker">SNA Summary (Agna / NetworkX)</p>' +
        '<div class="insp-metrics">' +
          '<div class="insp-stat"><strong>' + m.nodes + "</strong><span>Nodes</span></div>" +
          '<div class="insp-stat"><strong>' + m.edges + "</strong><span>Edges</span></div>" +
          '<div class="insp-stat"><strong>' + m.density + "</strong><span>Density</span></div>" +
        "</div>" +
        '<p class="insp-meta"><strong>Components:</strong> ' + m.components + "<br><strong>Top Degree Hub:</strong> " + esc(topD) + "<br><strong>Top Betweenness:</strong> " + esc(topB) + "</p>" +
        "</div>";
    }

    var sel = state.selected;
    // Default selection if none chosen yet
    if (!sel && state.data.authors.length) {
      sel = { kind: "author", id: state.data.authors[0].name };
    }

    var detailHtml = "";
    if (!sel) {
      detailHtml = '<div class="panel"><p class="panel-note">Select a discipline, theme, author, or network node to inspect details.</p></div>';
    } else if (sel.kind === "node") {
      var net = state.networks[state.netMode];
      var node = net.nodes.find(function (n) { return n.id === sel.id; });
      if (node) {
        var neighIds = [];
        net.edges.forEach(function (e) {
          if (e.source === node.id) neighIds.push({ id: e.target, w: e.weight });
          if (e.target === node.id) neighIds.push({ id: e.source, w: e.weight });
        });
        neighIds.sort(function (a, b) { return b.w - a.w; });
        var nMap = {};
        net.nodes.forEach(function (x) { nMap[x.id] = x; });

        var neighChips = neighIds.slice(0, 16).map(function (nb) {
          var target = nMap[nb.id];
          if (!target) return "";
          return '<button type="button" class="chip" data-jump-node="' + esc(target.id) + '">' + esc(target.label) + " (" + nb.w + ")</button>";
        }).join("");

        var linkedArtIds = node.kind === "author"
          ? ((state.authorByName[node.label] || {}).article_ids || [])
          : ((state.themeByTerm[node.label] || {}).article_ids || []);

        detailHtml =
          '<div class="panel">' +
          '<p class="insp-kicker">Network Node &middot; ' + esc(node.kind) + "</p>" +
          '<h3 class="insp-title">' + esc(node.label) + "</h3>" +
          '<p class="insp-meta">' + esc(node.discipline || "Multidisciplinary") + " &middot; " + node.count + " works in corpus</p>" +
          '<div class="insp-metrics">' +
            '<div class="insp-stat"><strong>' + node.degree + "</strong><span>Degree</span></div>" +
            '<div class="insp-stat"><strong>' + node.wdegree + "</strong><span>Weighted</span></div>" +
            '<div class="insp-stat"><strong>' + node.betweenness + "</strong><span>Betweenness</span></div>" +
          "</div>" +
          '<p class="insp-kicker">Connected Neighbors</p>' +
          '<div class="chip-group">' + (neighChips || '<span class="panel-note">None</span>') + "</div>" +
          '<p class="insp-kicker">Linked Publications</p>' +
          renderArticleListHTML(linkedArtIds, 12) +
          "</div>";
      }
    } else if (sel.kind === "discipline") {
      var dc = state.discByName[sel.id];
      if (dc) {
        var dcAuChips = (dc.top_authors || []).slice(0, 10).map(function (a) {
          return '<button type="button" class="chip" data-author-tip="' + esc(a.name) + '" data-jump-author="' + esc(a.name) + '">' + esc(a.name) + " (" + a.count + ")</button>";
        }).join("");
        var dcThChips = (dc.top_themes || []).slice(0, 10).map(function (t) {
          return '<button type="button" class="chip" data-jump-theme="' + esc(t) + '">' + esc(t) + "</button>";
        }).join("");
        detailHtml =
          '<div class="panel">' +
          '<p class="insp-kicker">Discipline</p>' +
          '<h3 class="insp-title">' + esc(dc.name) + "</h3>" +
          '<div class="insp-metrics">' +
            '<div class="insp-stat"><strong>' + dc.count + "</strong><span>Total Works</span></div>" +
            '<div class="insp-stat"><strong>' + (dc.articles_count || 0) + "</strong><span>Articles</span></div>" +
            '<div class="insp-stat"><strong>' + (dc.reviews_count || 0) + "</strong><span>Reviews</span></div>" +
          "</div>" +
          '<p class="insp-kicker">Top Authors in ' + esc(dc.name) + "</p>" +
          '<div class="chip-group">' + dcAuChips + "</div>" +
          '<p class="insp-kicker">Top Themes</p>' +
          '<div class="chip-group">' + dcThChips + "</div>" +
          '<p class="insp-kicker">Recent Publications</p>' +
          renderArticleListHTML(dc.article_ids || [], 18) +
          "</div>";
      }
    } else if (sel.kind === "theme") {
      var th = state.themeByTerm[sel.id];
      if (th) {
        var auChips = th.top_authors.map(function (a) {
          return '<button type="button" class="chip" data-author-tip="' + esc(a) + '" data-jump-author="' + esc(a) + '">' + esc(a) + "</button>";
        }).join("");
        detailHtml =
          '<div class="panel">' +
          '<p class="insp-kicker">Recurring Theme</p>' +
          '<h3 class="insp-title">' + esc(th.term) + "</h3>" +
          '<p class="insp-meta">' + th.count + " articles &middot; " + esc(th.disciplines.join(", ")) + "</p>" +
          '<p class="insp-kicker">Key Authors</p>' +
          '<div class="chip-group">' + auChips + "</div>" +
          '<p class="insp-kicker">Articles</p>' +
          renderArticleListHTML(th.article_ids, 20) +
          "</div>";
      }
    } else if (sel.kind === "author") {
      var au = state.authorByName[sel.id];
      if (au) {
        var span = au.years[0] === au.years[au.years.length - 1] ? String(au.years[0]) : au.years[0] + "–" + au.years[au.years.length - 1];
        var thChips = au.top_themes.map(function (t) {
          return '<button type="button" class="chip" data-jump-theme="' + esc(t) + '">' + esc(t) + "</button>";
        }).join("");
        var coChips = au.coauthors.map(function (c) {
          return '<button type="button" class="chip" data-author-tip="' + esc(c.name) + '" data-jump-author="' + esc(c.name) + '">' + esc(c.name) + " (" + c.count + ")</button>";
        }).join("");
        var orcidHtml = au.orcid
          ? '<p style="margin:0 0 10px"><a class="orcid-badge" href="https://orcid.org/' + esc(au.orcid) + '" target="_blank" rel="noopener">iD &middot; ' + esc(au.orcid) + "</a></p>"
          : "";
        detailHtml =
          '<div class="panel">' +
          '<p class="insp-kicker">Author Profile</p>' +
          '<h3 class="insp-title">' + esc(au.name) + "</h3>" +
          (au.affiliation ? '<p class="insp-meta" style="margin-bottom:6px">' + esc(au.affiliation) + "</p>" : "") +
          orcidHtml +
          '<div class="insp-metrics">' +
            '<div class="insp-stat"><strong>' + (au.articles_count != null ? au.articles_count : au.count) + "</strong><span>Articles</span></div>" +
            '<div class="insp-stat"><strong>' + (au.reviews_count || 0) + "</strong><span>Reviews</span></div>" +
            '<div class="insp-stat"><strong>' + span + "</strong><span>Active</span></div>" +
          "</div>" +
          '<p class="insp-kicker">Top Themes</p>' +
          '<div class="chip-group">' + (thChips || '<span class="panel-note">—</span>') + "</div>" +
          (coChips ? '<p class="insp-kicker">Co-Authors</p><div class="chip-group">' + coChips + "</div>" : "") +
          '<p class="insp-kicker">Publications</p>' +
          renderArticleListHTML(au.article_ids, 20) +
          "</div>";
      }
    } else if (sel.kind === "article") {
      var art = state.articleById[sel.id];
      if (art) {
        var kwChips = art.keywords.map(function (k) {
          return '<button type="button" class="chip" data-jump-theme="' + esc(k) + '">' + esc(k) + "</button>";
        }).join("");
        var auChips2 = art.authors.map(function (a) {
          return '<button type="button" class="chip" data-author-tip="' + esc(a) + '" data-jump-author="' + esc(a) + '">' + esc(a) + "</button>";
        }).join("");
        var relIds = (art.related || []).map(function (r) { return r.id; });
        detailHtml =
          '<div class="panel">' +
          '<p class="insp-kicker">Article &middot; ' + art.year + " (Vol. " + art.vol + ")</p>" +
          '<h3 class="insp-title">' + esc(art.title) + "</h3>" +
          (art.title_en ? '<p class="insp-meta"><em>' + esc(art.title_en) + "</em></p>" : "") +
          '<div class="chip-group">' + auChips2 + "</div>" +
          '<p style="margin:0 0 12px">' +
          (art.url && art.url !== "#" ? '<a class="btn" href="' + esc(art.url) + '" target="_blank" rel="noopener">Open Article Page</a> ' : "") +
          (art.pdf ? '<a class="btn btn-ghost" href="' + esc(art.pdf) + '" target="_blank" rel="noopener">PDF</a> ' : "") +
          (art.doi ? '<a class="btn btn-ghost" href="https://doi.org/' + esc(art.doi) + '" target="_blank" rel="noopener">DOI</a>' : "") + "</p>" +
          '<p class="insp-kicker">Themes &amp; Keywords</p>' +
          '<div class="chip-group">' + kwChips + "</div>" +
          '<p class="insp-kicker">Semantically Related Works (TF-IDF Cosine)</p>' +
          renderArticleListHTML(relIds, 5) +
          "</div>";
      }
    }

    right.innerHTML = netSummaryHtml + detailHtml;

    right.querySelectorAll("[data-jump-author]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.selected = { kind: "author", id: b.getAttribute("data-jump-author") };
        renderInspector();
      });
    });
    right.querySelectorAll("[data-jump-theme]").forEach(function (b) {
      b.addEventListener("click", function () {
        var term = b.getAttribute("data-jump-theme");
        if (state.themeByTerm[term]) {
          state.selected = { kind: "theme", id: term };
          renderInspector();
        } else {
          state.query = term;
          document.getElementById("exp-search").value = term;
          setTab("articles");
        }
      });
    });
    right.querySelectorAll("[data-jump-node]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.selected = { kind: "node", id: b.getAttribute("data-jump-node") };
        renderNetworksTab();
        renderInspector();
      });
    });
    bindInspectorArticleClicks(right);
  }

  function setTab(tabName) {
    state.tab = tabName;
    document.querySelectorAll(".mode-tab").forEach(function (b) {
      b.setAttribute("aria-selected", b.getAttribute("data-tab") === tabName ? "true" : "false");
    });
    renderAll();
  }

  function renderAll() {
    if (state.tab === "themes") renderThemesTab();
    else if (state.tab === "authors") renderAuthorsTab();
    else if (state.tab === "networks") renderNetworksTab();
    else if (state.tab === "stats") renderStatsTab();
    else if (state.tab === "articles") renderArticlesTab();
    renderInspector();
  }

  function setupAuthorPopover() {
    var pop = document.getElementById("author-popover");
    if (!pop) return;
    var activeKey = null;

    function fillAuthorPopover(name) {
      var au = state.authorByName[name];
      if (!au) return false;
      pop.classList.remove("article-mode");
      var span = au.years[0] === au.years[au.years.length - 1] ? String(au.years[0]) : au.years[0] + "–" + au.years[au.years.length - 1];
      var aCnt = au.articles_count != null ? au.articles_count : au.count;
      var rCnt = au.reviews_count || 0;
      var breakdown = aCnt + (aCnt === 1 ? " article" : " articles") + (rCnt ? ", " + rCnt + (rCnt === 1 ? " review" : " reviews") : "");
      pop.innerHTML =
        '<p class="ap-name">' + esc(au.name) + "</p>" +
        (au.affiliation ? '<p class="ap-affil">' + esc(au.affiliation) + "</p>" : "") +
        (au.orcid ? '<span class="ap-orcid">ORCID: ' + esc(au.orcid) + "</span>" : "") +
        '<div class="ap-stats"><span>' + esc(breakdown) + "</span><span>&middot;</span><span>" + esc(span) + "</span><span>&middot;</span><span>" + esc(au.disciplines[0] || "Humanities") + "</span></div>" +
        (au.top_themes && au.top_themes.length ? '<p class="ap-themes"><strong>Top themes:</strong> ' + esc(au.top_themes.slice(0, 5).join(", ")) + "</p>" : "");
      return true;
    }

    function fillArticlePopover(artId) {
      var a = state.articleById[artId];
      if (!a) return false;
      pop.classList.add("article-mode");
      var orcids = [];
      (a.authors || []).forEach(function (auName) {
        var auObj = state.authorByName[auName];
        if (auObj && auObj.orcid && orcids.indexOf(auObj.orcid) === -1) {
          orcids.push(auObj.orcid);
        }
      });
      var metaBits = [];
      if (a.year) metaBits.push(String(a.year));
      if (a.vol) metaBits.push("Vol. " + a.vol);
      if (a.pages) metaBits.push("pp. " + a.pages);
      if (a.lang) metaBits.push(String(a.lang).toUpperCase());

      pop.innerHTML =
        '<p class="ap-name">' + esc(a.title) + "</p>" +
        (a.title_en && a.title_en !== a.title ? '<p class="ap-affil"><em>' + esc(a.title_en) + "</em></p>" : "") +
        (a.authors && a.authors.length ? '<p class="ap-affil"><strong>' + esc(a.authors.join(", ")) + "</strong></p>" : "") +
        (orcids.length ? '<span class="ap-orcid">ORCID: ' + esc(orcids.join(" · ")) + "</span>" : "") +
        '<div class="ap-stats"><span>' + esc(metaBits.join(" · ")) + "</span></div>" +
        (a.doi ? '<span class="ap-doi">DOI: ' + esc(a.doi) + "</span>" : "") +
        (a.abstract ? '<p class="ap-abstract">' + esc(a.abstract) + "</p>" : "") +
        (a.keywords && a.keywords.length ? '<p class="ap-themes"><strong>Keywords:</strong> ' + esc(a.keywords.slice(0, 6).join(", ")) + "</p>" : "");
      return true;
    }

    function positionPopover(x, y) {
      var pad = 14;
      var pw = pop.offsetWidth || 320;
      var ph = pop.offsetHeight || 160;
      var left = x + pad;
      var top = y + pad;
      if (left + pw > window.innerWidth - 12) left = Math.max(12, x - pw - pad);
      if (top + ph > window.innerHeight - 12) top = Math.max(12, y - ph - pad);
      pop.style.left = left + "px";
      pop.style.top = top + "px";
    }

    function findTipTarget(node) {
      return node && node.closest ? node.closest("[data-author-tip], [data-article-tip]") : null;
    }

    function showFor(el, x, y) {
      var artId = el.getAttribute("data-article-tip");
      var auName = el.getAttribute("data-author-tip");
      var key = artId ? "art:" + artId : "au:" + auName;
      if (key !== activeKey) {
        var ok = artId ? fillArticlePopover(artId) : fillAuthorPopover(auName);
        if (!ok) return;
        activeKey = key;
      }
      pop.hidden = false;
      positionPopover(x, y);
    }

    document.addEventListener("mouseover", function (ev) {
      var el = findTipTarget(ev.target);
      if (!el) return;
      showFor(el, ev.clientX, ev.clientY);
    });

    document.addEventListener("mousemove", function (ev) {
      if (pop.hidden) return;
      positionPopover(ev.clientX, ev.clientY);
    });

    document.addEventListener("mouseout", function (ev) {
      var el = findTipTarget(ev.target);
      if (!el) return;
      var rel = findTipTarget(ev.relatedTarget);
      if (rel === el) return;
      pop.hidden = true;
      activeKey = null;
    });

    document.addEventListener("focusin", function (ev) {
      var el = findTipTarget(ev.target);
      if (!el) return;
      var r = el.getBoundingClientRect();
      showFor(el, r.left, r.bottom);
    });

    document.addEventListener("focusout", function (ev) {
      var el = findTipTarget(ev.target);
      if (!el) return;
      pop.hidden = true;
      activeKey = null;
    });
  }

  function init() {
    window.addEventListener("mousemove", function (ev) {
      if (!state.netDragging) return;
      state.netPanX = ev.clientX - state.netDragStartX;
      state.netPanY = ev.clientY - state.netDragStartY;
      var vp = document.getElementById("net-viewport");
      if (vp) vp.setAttribute("transform", "translate(" + state.netPanX + "," + state.netPanY + ") scale(" + state.netZoom + ")");
    });
    window.addEventListener("mouseup", function () { state.netDragging = false; });

    Promise.all([
      fetch("data/explorer_data.json?v=3").then(function (r) { return r.json(); }),
      fetch("data/networks_data.json?v=3").then(function (r) { return r.json(); })
    ]).then(function (res) {
      state.data = res[0];
      state.networks = res[1];
      state.data.articles.forEach(function (a) { state.articleById[a.id] = a; });
      state.data.authors.forEach(function (a) { state.authorByName[a.name] = a; });
      state.data.themes.forEach(function (t) { state.themeByTerm[t.term] = t; });
      state.data.disciplines.forEach(function (d) { state.discByName[d.name] = d; });

      document.getElementById("kpi-articles").textContent = state.data.stats.articles;
      document.getElementById("kpi-authors").textContent = state.data.stats.authors;
      document.getElementById("kpi-themes").textContent = state.data.themes.length;
      document.getElementById("kpi-coauth").textContent = state.data.stats.coauthorships;

      renderDisciplines();

      document.querySelectorAll(".mode-tab").forEach(function (b) {
        b.addEventListener("click", function () { setTab(b.getAttribute("data-tab")); });
      });

      var searchEl = document.getElementById("exp-search");
      var clearEl = document.getElementById("exp-search-clear");
      searchEl.addEventListener("input", function () {
        state.query = searchEl.value.trim();
        clearEl.hidden = !state.query;
        renderAll();
      });
      clearEl.addEventListener("click", function () {
        searchEl.value = "";
        state.query = "";
        clearEl.hidden = true;
        renderAll();
      });

      // Auto-calibrate initial network min weight based on corpus size
      state.netMinWeight = defaultMinWeight(state.netMode);

      // Support deep-link tabs via URL hash (#networks, #stats, #authors, #articles, #themes)
      function syncFromHash() {
        var h = (window.location.hash || "").replace("#", "").toLowerCase();
        if (["themes", "authors", "networks", "stats", "articles"].indexOf(h) !== -1) {
          state.tab = h;
          document.querySelectorAll(".mode-tab").forEach(function (b) {
            b.setAttribute("aria-selected", b.getAttribute("data-tab") === h ? "true" : "false");
          });
          return true;
        }
        return false;
      }
      syncFromHash();
      window.addEventListener("hashchange", function () {
        if (syncFromHash()) renderAll();
      });

      // Default select first top theme
      if (state.data.themes.length) {
        state.selected = { kind: "theme", id: state.data.themes[0].term };
      }
      setupAuthorPopover();
      renderAll();
    }).catch(function (err) {
      document.getElementById("left-col").innerHTML =
        '<div class="panel"><p class="panel-note">Could not load explorer data (' + esc(err.message) + '). Note: when testing locally, serve the folder over HTTP (e.g. <code>python3 -m http.server</code>).</p></div>';
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
