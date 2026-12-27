/* Save a story for later. The bookmark on every card and in the story's toolbar keeps a list in this browser only
   (localStorage jpn_saved, newest first). Nothing is sent anywhere and no account is needed. The Saved page at
   /saved/ draws the list from articles.json, so a story that changes its headline or picture stays right. */
(function () {
  "use strict";
  var KEY = "jpn_saved";
  var ICON = '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false"><path d="M6 3.5h12v17l-6-4.6-6 4.6z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>';
  function list() { try { var l = JSON.parse(localStorage.getItem(KEY) || "[]"); return Array.isArray(l) ? l : []; } catch (e) { return []; } }
  function slugOf(href) { var m = /\/articles\/([^/?#]+)/.exec(href || ""); return m && m[1]; }
  function toggle(slug) {
    var l = list(), at = l.indexOf(slug);
    if (at > -1) l.splice(at, 1); else l.unshift(slug);
    try { localStorage.setItem(KEY, JSON.stringify(l)); } catch (e) {}
    paint();
  }
  function paint() {
    var l = list();
    [].forEach.call(document.querySelectorAll("[data-save]"), function (b) {
      var on = l.indexOf(b.getAttribute("data-save")) > -1, w = b.querySelector("span");
      b.setAttribute("aria-pressed", on ? "true" : "false");
      if (w) w.textContent = on ? "Saved" : "Save";
    });
    var n = document.querySelector(".nav-saved");
    if (n) {
      var c = n.querySelector("b");
      if (!c) { c = document.createElement("b"); n.appendChild(c); }
      c.textContent = l.length ? " " + l.length : "";
    }
  }
  function button(slug, title) {
    var b = document.createElement("button");
    b.type = "button"; b.className = "sv"; b.setAttribute("data-save", slug);
    b.setAttribute("aria-label", "Save for later: " + title); b.title = "Save for later"; b.innerHTML = ICON;
    return b;
  }
  function dress(root) {
    [].forEach.call(root.querySelectorAll(".card"), function (c) {
      var a = c.querySelector("h2 a"), m = c.querySelector(".meta"), s = a && slugOf(a.getAttribute("href"));
      if (s && m && !m.querySelector(".sv")) m.appendChild(button(s, a.textContent));
    });
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-save]");
    if (b) { e.preventDefault(); toggle(b.getAttribute("data-save")); }
  });

  /* the Saved page */
  var shelf = document.getElementById("saved");
  function draw(all) {
    var l = list().filter(function (s) { return all[s]; });
    document.getElementById("saved-none").hidden = l.length > 0;
    document.getElementById("saved-note").hidden = !l.length;
    shelf.textContent = "";
    l.forEach(function (s) {
      var x = all[s], li = document.createElement("li"); li.className = "card";
      function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; }
      var th = el("div", "thumb");
      if (x.img) { var i = document.createElement("img"); i.alt = ""; i.width = 1000; i.height = 666; i.decoding = "async"; i.src = x.img; th.appendChild(i); }
      var me = el("p", "meta"); me.appendChild(el("span", "lvl", x.topic || "")); if (x.date) me.appendChild(el("span", "c-date", x.date));
      var h = el("h2"), a = el("a", "", x.title); a.href = "/articles/" + s + "/"; h.appendChild(a);
      li.appendChild(th); li.appendChild(me); li.appendChild(h); shelf.appendChild(li);
    });
    dress(shelf); paint();
  }
  var known = null;
  function refresh() { if (shelf && known) draw(known); else paint(); }

  dress(document); paint();
  if (shelf) fetch("/articles.json").then(function (r) { return r.json(); }).then(function (j) { known = j; draw(j); }).catch(function () {
    document.getElementById("saved-none").hidden = false;
  });
  window.addEventListener("storage", function (e) { if (e.key === KEY) refresh(); });
  window.addEventListener("pageshow", function (e) { if (e.persisted) refresh(); });
})();
