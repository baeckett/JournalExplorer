/* JournalExplorer — Reading theme toggle & mobile navigation */
(function () {
  var STORAGE_KEY = "journalexplorer-theme";
  var THEMES = [
    { id: "paper", label: "Paper", tip: "Warm paper theme (default)" },
    { id: "cream", label: "Cream", tip: "Classic archival cream theme" },
    { id: "dark", label: "Dark", tip: "Dark reading theme" }
  ];

  function applyTheme(id) {
    if (id !== "paper" && id !== "cream" && id !== "dark") id = "paper";
    document.documentElement.setAttribute("data-theme", id);
    try { localStorage.setItem(STORAGE_KEY, id); } catch (e) {}
    var btns = document.querySelectorAll(".theme-btn");
    for (var i = 0; i < btns.length; i++) {
      var active = btns[i].getAttribute("data-theme-set") === id;
      btns[i].setAttribute("aria-pressed", active ? "true" : "false");
    }
  }

  function mountThemeSwitcher() {
    var page = document.querySelector(".page");
    if (!page || document.querySelector(".util-bar")) return;
    var bar = document.createElement("div");
    bar.className = "util-bar";
    var group = document.createElement("div");
    group.className = "theme-switcher";
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", "Reading theme");

    var current = document.documentElement.getAttribute("data-theme") || "paper";
    THEMES.forEach(function (t) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "theme-btn";
      btn.textContent = t.label;
      btn.setAttribute("data-theme-set", t.id);
      btn.setAttribute("aria-pressed", t.id === current ? "true" : "false");
      btn.title = t.tip;
      btn.addEventListener("click", function () { applyTheme(t.id); });
      group.appendChild(btn);
    });
    bar.appendChild(group);
    page.insertBefore(bar, page.firstChild);
  }

  function mountIssueFilters() {
    var heads = document.querySelectorAll("article.card h3.sechead");
    if (heads.length < 2) return;
    var sections = [];
    var total = 0;
    for (var i = 0; i < heads.length; i++) {
      var h = heads[i];
      var ul = h.nextElementSibling;
      while (ul && !ul.classList.contains("entries")) ul = ul.nextElementSibling;
      if (!ul) continue;
      var count = ul.querySelectorAll("li.entry").length;
      total += count;
      sections.push({ head: h, list: ul, label: h.textContent.trim(), count: count });
    }
    if (sections.length < 2) return;

    var bar = document.createElement("div");
    bar.className = "filter-bar";
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", "Filter contents by section");

    function setFilter(idx) {
      var pills = bar.querySelectorAll(".filter-pill");
      for (var j = 0; j < pills.length; j++) {
        pills[j].setAttribute("aria-pressed", j === idx ? "true" : "false");
      }
      sections.forEach(function (s, k) {
        var show = idx === 0 || idx === k + 1;
        s.head.hidden = !show;
        s.list.hidden = !show;
      });
    }

    var allBtn = document.createElement("button");
    allBtn.type = "button";
    allBtn.className = "filter-pill";
    allBtn.textContent = "All (" + total + ")";
    allBtn.setAttribute("aria-pressed", "true");
    allBtn.addEventListener("click", function () { setFilter(0); });
    bar.appendChild(allBtn);

    sections.forEach(function (s, k) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "filter-pill";
      btn.textContent = s.label + " (" + s.count + ")";
      btn.setAttribute("aria-pressed", "false");
      btn.addEventListener("click", function () { setFilter(k + 1); });
      bar.appendChild(btn);
    });

    heads[0].parentNode.insertBefore(bar, heads[0]);
  }

  function mountMobileMenu() {
    var nav = document.querySelector('nav[aria-label="Primary"]');
    if (!nav || nav.querySelector(".menu-toggle")) return;
    var menu = nav.querySelector("ul.menu");
    if (!menu) return;
    if (!menu.id) menu.id = "primary-menu";

    var currentLink = menu.querySelector('a[aria-current="page"]');
    var currentLabel = currentLink ? currentLink.textContent.trim() : "Navigation";

    var bar = document.createElement("div");
    bar.className = "menu-bar";

    var label = document.createElement("span");
    label.className = "menu-current";
    label.textContent = currentLabel;

    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "menu-toggle";
    btn.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-controls", menu.id);
    btn.setAttribute("aria-label", "Toggle navigation menu");
    btn.innerHTML =
      '<span class="hamburger" aria-hidden="true">' +
      "<span></span><span></span><span></span>" +
      "</span>" +
      '<span class="menu-toggle-label">Menu</span>';

    function setOpen(open) {
      nav.classList.toggle("menu-open", open);
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    }

    btn.addEventListener("click", function () {
      setOpen(!nav.classList.contains("menu-open"));
    });

    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && nav.classList.contains("menu-open")) {
        setOpen(false);
        btn.focus();
      }
    });

    document.addEventListener("click", function (ev) {
      if (nav.classList.contains("menu-open") && !nav.contains(ev.target)) {
        setOpen(false);
      }
    });

    bar.appendChild(label);
    bar.appendChild(btn);
    nav.insertBefore(bar, menu);
  }

  document.addEventListener("DOMContentLoaded", function () {
    mountThemeSwitcher();
    mountMobileMenu();
    mountIssueFilters();
  });
})();
