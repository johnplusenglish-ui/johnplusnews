/* johnplusnews: "Did you enjoy this article?" under every article.
   1 to 5 stars and an optional note for John, sent as one anonymous row to news_feedback
   (supabase/add_feedback.sql). Nothing about the reader is sent. The device remembers only that this story
   was rated (localStorage jpn_fb_<slug>), so the box shows "Thanks" next time instead of asking again.
   It only sends from johnplusnews.com, so local builds send nothing; window.JPN_FEEDBACK_LAST shows the row
   it would have sent. The styles live here so the box needs no change to style.css.
   The public part is only the average: once a story has MIN ratings, a line under the headline shows the
   stars and the count, read through the news_rating function (supabase/add_rating_average.sql). Notes stay private. */
(function () {
  var box = document.querySelector("[data-feedback]");
  var m = location.pathname.match(/^\/articles\/([^/]+)/);
  if (!box || !m) return;
  var slug = m[1], cfg = window.JPN_CONFIG || {};
  var live = /(^|\.)johnplusnews\.com$/.test(location.hostname) && cfg.url && cfg.key;
  var device = Math.min(screen.width, screen.height) < 600 ? "phone" : "computer";
  var KEY = "jpn_fb_" + slug, MIN = 3;

  var css = document.createElement("style");
  css.textContent =
    ".fb{margin:28px 0 0;padding:22px 24px;border:1px solid var(--line,#e6e8ec);border-radius:16px;background:var(--accent-soft,#eef3fd);font-family:var(--sf,inherit)}" +
    ".fb h2{margin:0;font-family:var(--sf,inherit);font-size:1.15rem;font-weight:700;color:var(--ink,#111318);letter-spacing:-.01em}" +
    ".fb-stars{display:flex;gap:6px;margin:12px 0 2px;border:0;padding:0}" +
    ".fb-stars legend{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}" +
    ".fb-stars input{position:absolute;opacity:0;width:1px;height:1px}" +
    ".fb-stars label{display:flex;cursor:pointer;padding:2px;border-radius:var(--r-md,8px);color:#c9ced8;transition:color .12s,transform .12s}" +
    ".fb-stars label svg{width:38px;height:38px;fill:currentColor}" +
    ".fb-stars label.on{color:#f59e0b}" +
    ".fb-stars label:hover{transform:scale(1.08)}" +
    ".fb-stars input:focus-visible+label{outline:2px solid var(--accent,#1d5fe0);outline-offset:2px}" +
    ".fb-word{min-height:1.4em;margin:0;font-size:.9rem;font-weight:600;color:var(--muted,#5f6672)}" +
    ".fb-note{margin-top:14px}" +
    ".fb-note label{display:block;font-size:.95rem;font-weight:600;color:var(--ink,#111318);margin-bottom:6px}" +
    ".fb-note textarea{display:block;width:100%;min-height:88px;padding:10px 12px;border:1px solid var(--line,#e6e8ec);border-radius:var(--r-md,8px);background:#fff;font:inherit;font-family:var(--bf,inherit);font-size:1rem;color:var(--text,#23262d);resize:vertical;box-sizing:border-box}" +
    ".fb-note textarea:focus{outline:none;border-color:var(--accent,#1d5fe0);box-shadow:0 0 0 3px rgb(29 95 224 / 15%)}" +
    ".fb-hint{display:flex;justify-content:space-between;gap:12px;margin:6px 0 0;font-size:.8rem;color:var(--muted,#5f6672)}" +
    ".fb-send{margin-top:14px;min-height:44px;padding:0 22px;border:0;border-radius:var(--r-md,8px);background:var(--accent,#1d5fe0);color:#fff;font:inherit;font-weight:700;font-size:1rem;cursor:pointer}" +
    ".fb-send:hover{background:#174fc0}" +
    ".fb-send:disabled{background:#b8c3d9;cursor:default}" +
    ".fb-thanks{margin:8px 0 0;font-size:1rem;color:var(--text,#23262d)}" +
    "@media (prefers-reduced-motion:reduce){.fb-stars label{transition:none}.fb-stars label:hover{transform:none}}" +
    ".fb-avg{display:flex;align-items:center;gap:8px;margin:10px 0 0;font-family:var(--sf,inherit);font-size:.95rem;font-weight:600;color:var(--muted,#5f6672)}" +
    ".fb-avg .s{display:inline-flex;gap:1px}.fb-avg svg{width:18px;height:18px;fill:#d9dce3}.fb-avg svg.on{fill:#f59e0b}" +
    ".fb-avg b{color:var(--ink,#111318);font-weight:700}" +
    "@media print{.fb,.fb-avg{display:none!important}}";
  document.head.insertBefore(css, document.head.querySelector('link[rel="stylesheet"]'));

  var STAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.6l2.9 6 6.6.8-4.9 4.5 1.3 6.5L12 17.2l-5.9 3.2 1.3-6.5L2.5 9.4l6.6-.8z"/></svg>';
  var WORDS = ["", "Not for me", "It was OK", "Good", "Really good", "Loved it"];

  /* the public average under the headline */
  function showAverage() {
    if (!cfg.url || !cfg.key) return;
    fetch(cfg.url + "/rest/v1/rpc/news_rating", {
      method: "POST", headers: { apikey: cfg.key, "Content-Type": "application/json" },
      body: JSON.stringify({ p_slug: slug })
    }).then(function (r) { return r.ok ? r.json() : []; }).then(function (rows) {
      var r = rows && rows[0], old = document.querySelector(".fb-avg");
      if (!r || r.n < MIN) return;
      var avg = Number(r.avg_stars), full = Math.round(avg), html = "";
      for (var i = 1; i <= 5; i++) html += '<svg viewBox="0 0 24 24" class="' + (i <= full ? "on" : "") + '"><path d="M12 2.6l2.9 6 6.6.8-4.9 4.5 1.3 6.5L12 17.2l-5.9 3.2 1.3-6.5L2.5 9.4l6.6-.8z"/></svg>';
      var line = document.createElement("p");
      line.className = "fb-avg";
      line.innerHTML = '<span class="s" aria-hidden="true">' + html + '</span><span><b>' + avg.toFixed(1) +
        '</b> out of 5 from ' + r.n + (r.n == 1 ? ' reader' : ' readers') + '</span>';
      var dek = document.querySelector(".article-head .dek");
      if (old) old.replaceWith(line); else if (dek) dek.after(line);
    }).catch(function () {});
  }
  showAverage();

  function level() {
    var t = document.querySelector('[data-tabs] [role=tab][aria-selected="true"]');
    var v = t ? t.getAttribute("data-level") : "";
    return /^(core|intermediate|advanced)$/.test(v || "") ? v : "";
  }
  function thanks(stars) {
    box.innerHTML = '<h2>Thanks for your feedback</h2><p class="fb-thanks">You gave this article ' + stars +
      (stars == 1 ? " star" : " stars") + ". John reads every note.</p>";
  }

  var done = null;
  try { done = localStorage.getItem(KEY); } catch (e) {}
  box.hidden = false;
  if (done) { thanks(done); return; }

  var stars = "";
  for (var i = 1; i <= 5; i++) {
    stars += '<input type="radio" name="fb-stars" id="fb-s' + i + '" value="' + i + '">' +
      '<label for="fb-s' + i + '" title="' + WORDS[i] + '">' + STAR + '<span style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)">' +
      i + (i == 1 ? " star" : " stars") + ", " + WORDS[i] + "</span></label>";
  }
  box.innerHTML =
    '<h2 id="fb-title">Did you enjoy this article?</h2>' +
    '<form novalidate>' +
    '<fieldset class="fb-stars"><legend>Your rating, 1 to 5 stars</legend>' + stars + '</fieldset>' +
    '<p class="fb-word" aria-live="polite"></p>' +
    '<div class="fb-note"><label for="fb-note">Leave a note for John <span style="font-weight:400;color:var(--muted,#5f6672)">(optional)</span></label>' +
    '<textarea id="fb-note" maxlength="1000" placeholder="What did you like? What was hard? What should John write about next?"></textarea>' +
    '<p class="fb-hint"><span>Only John sees your note. Please don\'t write your name or email.</span><span class="fb-count">0 / 1000</span></p></div>' +
    '<button type="submit" class="fb-send" disabled>Send</button>' +
    '</form>';

  var form = box.querySelector("form"), word = box.querySelector(".fb-word"), send = box.querySelector(".fb-send");
  var note = box.querySelector("textarea"), count = box.querySelector(".fb-count");
  var labels = [].slice.call(box.querySelectorAll(".fb-stars label"));
  var picked = 0;
  function paint(n) { labels.forEach(function (l, j) { l.classList.toggle("on", j < n); }); }
  labels.forEach(function (l, j) {
    l.addEventListener("mouseenter", function () { paint(j + 1); });
    l.addEventListener("mouseleave", function () { paint(picked); });
  });
  form.addEventListener("change", function (e) {
    if (e.target.name !== "fb-stars") return;
    picked = +e.target.value; paint(picked); word.textContent = WORDS[picked]; send.disabled = false;
    box.classList.add("fb-picked");      // the note opens once there is a rating to send it with
  });
  note.addEventListener("input", function () { count.textContent = note.value.length + " / 1000"; });
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (!picked) return;
    var row = { slug: slug, level: level(), stars: picked, note: note.value.trim().slice(0, 1000), device: device };
    window.JPN_FEEDBACK_LAST = row;
    send.disabled = true; send.textContent = "Sending...";
    function ok() { try { localStorage.setItem(KEY, String(picked)); } catch (e) {} thanks(picked); if (live) setTimeout(showAverage, 800); }
    if (!live) return ok();
    fetch(cfg.url + "/rest/v1/news_feedback", {
      method: "POST",
      headers: { apikey: cfg.key, "Content-Type": "application/json", Prefer: "return=minimal" },
      body: JSON.stringify(row)
    }).then(function (r) {
      if (r.ok) return ok();
      throw new Error();
    }).catch(function () {
      send.disabled = false; send.textContent = "Send";
      word.textContent = "That didn't send. Please try again in a moment.";
    });
  });
})();
