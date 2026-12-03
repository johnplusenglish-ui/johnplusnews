/* johnplusnews reading tracker: anonymous counts for the teacher, from every reader, signed in or not.
   It sends one small row per event to news_events (supabase/add_events.sql):
     open    a story was opened, or switched to a level not yet seen on this visit
     finish  the visible text was read to the end, at least 30 seconds after opening (the same rule as My account)
     check   a task's Check button was pressed for the first time on this visit, with the score (skipped if the
             answers were shown first, so the number is a real first try)
     pdf     a worksheet PDF was downloaded
   No name, no id, no cookie, nothing stored on the device. It only sends from johnplusnews.com, so local
   builds send nothing; window.JPN_TRACK_LAST shows the last row it would have sent. */
(function () {
  var cfg = window.JPN_CONFIG || {};
  var m = location.pathname.match(/^\/articles\/([^/]+)/);
  if (!m) return;
  var slug = m[1];
  var live = /(^|\.)johnplusnews\.com$/.test(location.hostname) && cfg.url && cfg.key;
  var device = Math.min(screen.width, screen.height) < 600 ? "phone" : "computer";

  function send(row) {
    row.slug = slug; row.device = device;
    window.JPN_TRACK_LAST = row;
    if (!live) return;
    try {
      fetch(cfg.url + "/rest/v1/news_events", {
        method: "POST", keepalive: true,
        headers: { apikey: cfg.key, "Content-Type": "application/json", Prefer: "return=minimal" },
        body: JSON.stringify(row)
      }).catch(function () {});
    } catch (e) {}
  }

  function level() {
    var t = document.querySelector('[data-tabs] [role=tab][aria-selected="true"]');
    var v = t ? t.getAttribute("data-level") : "";
    return /^(core|intermediate|advanced)$/.test(v || "") ? v : "";
  }
  function levelOf(node) {
    var q = node.closest && node.closest("[data-qlevel]");
    var p = !q && node.closest && node.closest('section.panel[id^="v-"]');
    var v = q ? q.getAttribute("data-qlevel") : p ? p.id.slice(2) : level();
    return /^(core|intermediate|advanced)$/.test(v) ? v : "";
  }

  /* opens: once per level per visit */
  var seen = {};
  function opened() {
    var lv = level();
    if (seen[lv]) return;
    seen[lv] = true;
    send({ kind: "open", level: lv });
  }

  /* finish: once per visit */
  var start = Date.now(), done = false;
  function check() {
    if (done || Date.now() - start < 30000) return;
    var proses = [].slice.call(document.querySelectorAll(".prose")).filter(function (p) { return p.offsetParent; });
    var last = proses[proses.length - 1];
    if (!last) return;
    var bottom = last.getBoundingClientRect().bottom + window.pageYOffset;
    if (window.pageYOffset + window.innerHeight >= bottom - 120) { done = true; send({ kind: "finish", level: level() }); }
  }

  /* tasks: the first Check per task per level; lesson.js has already marked it when this runs */
  var tried = {}, shown = {};
  document.addEventListener("click", function (e) {
    var t = e.target;
    if (!t.closest) return;
    var tab = t.closest("[data-tabs] [role=tab]");
    if (tab) { setTimeout(opened, 0); return; }
    var pdf = t.closest('a[href*="/worksheets/"]');
    if (pdf) {
      var pm = /-(core-b1|intermediate-b2|advanced-c1-c2)\.pdf/.exec(pdf.getAttribute("href") || "");
      send({ kind: "pdf", level: pm ? pm[1].split("-")[0] : level() });
      return;
    }
    var task = t.closest(".ls-task");
    if (!task) return;
    var key = levelOf(task) + ":" + task.getAttribute("data-ls-task");
    if (t.closest("[data-ls-show]")) { shown[key] = true; return; }
    if (!t.closest("[data-ls-check]") || tried[key] || shown[key]) return;
    var s = task.querySelector(".ls-score");
    var sm = s && /(\d+) of (\d+) correct/.exec(s.textContent);
    if (!sm) return;
    tried[key] = true;
    var name = task.querySelector(".ls-t");
    send({ kind: "check", level: levelOf(task), task: (name ? name.textContent : "Task " + task.getAttribute("data-ls-task")).slice(0, 60),
           score: +sm[1], total: +sm[2] });
  });

  function go() {
    opened();
    window.addEventListener("scroll", function () { clearTimeout(check.t); check.t = setTimeout(check, 400); }, { passive: true });
    setInterval(check, 5000);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", go); else go();
})();
