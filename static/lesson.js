/* The lesson layout: check the answers in a task, show them, clear them, and open or close the practice tasks.
   Right and wrong carry a tick or a cross as well as a colour. In Key words the dropdown lists each meaning
   next to its letter while it is open, so a phone user does not scroll down to the list for every word.
   The level tabs already show the right set (data-qlevel). Nothing is sent anywhere. */
(function () {
  var root = document.querySelector("article.ls");
  if (!root) return;
  function norm(s) { return (s || "").toLowerCase().trim().replace(/\s+/g, " "); }
  function each(list, fn) { [].forEach.call(list, fn); }

  function mark(el, ok) {              // a tick or a cross after a field, or inside a T/F/NG button
    var group = el.classList.contains("ls-tfn");
    var m = group ? el.querySelector(".ls-mark") : el.nextElementSibling;
    if (!m || !m.classList || !m.classList.contains("ls-mark")) {
      m = document.createElement("span");
      if (group) el.appendChild(m); else el.parentNode.insertBefore(m, el.nextSibling);
    }
    m.className = "ls-mark " + (ok ? "ls-mark-ok" : "ls-mark-no");
    m.setAttribute("role", "img"); m.setAttribute("aria-label", ok ? "Correct" : "Not correct");
  }
  function unmark(body) { each(body.querySelectorAll(".ls-mark"), function (m) { m.parentNode.removeChild(m); }); }
  function pick(sel, answer) {         // choose the option that matches an answer, whatever its capital letter
    var want = norm(answer.split("|")[0]);
    each(sel.options, function (o) { if (norm(o.value) === want) sel.value = o.value; });
  }

  function check(body) {
    var right = 0, total = 0;
    unmark(body);
    each(body.querySelectorAll("select[data-a],input[data-a]"), function (f) {
      total++;
      var ok = f.getAttribute("data-a").split("|").map(norm).indexOf(norm(f.value)) > -1;
      if (ok) right++;
      f.classList.toggle("ls-ok", ok);
      f.classList.toggle("ls-no", !ok && f.value !== "");
      f.setAttribute("aria-invalid", !ok && f.value !== "" ? "true" : "false");
      if (f.value !== "") mark(f, ok);
    });
    each(body.querySelectorAll(".ls-tfn"), function (g) {
      total++;
      var on = g.querySelector('[aria-pressed="true"]');
      var why = g.parentNode.parentNode.querySelector(".ls-why");
      if (!on) return;
      var ok = on.getAttribute("data-v") === g.getAttribute("data-a");
      if (ok) right++;
      on.classList.add(ok ? "ls-ok" : "ls-no");
      mark(g, ok);
      if (why) why.hidden = false;
    });
    var s = body.querySelector(".ls-score");
    s.textContent = right + " of " + total + " correct";
    s.classList.toggle("ls-good", right === total);
    var sum = body.parentNode.querySelector("summary"), d = sum.querySelector(".ls-done");
    if (!d) {
      d = document.createElement("span");
      d.className = "ls-done";
      var sp = sum.querySelector(".ls-sp");
      sp.parentNode.replaceChild(d, sp);
    }
    d.textContent = right + " / " + total;
    var sh = body.querySelector("[data-ls-show]");
    if (sh) sh.hidden = right === total;             // offered once you have tried, unless everything is right
  }

  function showAnswers(body) {
    unmark(body);
    each(body.querySelectorAll("select[data-a],input[data-a]"), function (f) {
      var a = f.getAttribute("data-a");
      if (f.tagName === "SELECT") pick(f, a); else f.value = a.split("|")[0];
      f.classList.remove("ls-no"); f.classList.add("ls-ok"); f.setAttribute("aria-invalid", "false");
    });
    each(body.querySelectorAll(".ls-tfn"), function (g) {
      each(g.querySelectorAll("button"), function (b) {
        var on = b.getAttribute("data-v") === g.getAttribute("data-a");
        b.setAttribute("aria-pressed", on ? "true" : "false"); b.classList.remove("ls-ok", "ls-no");
        if (on) b.classList.add("ls-ok");
      });
      var why = g.parentNode.parentNode.querySelector(".ls-why");
      if (why) why.hidden = false;
    });
    body.querySelector(".ls-score").textContent = "Answers shown";
    body.querySelector(".ls-score").classList.remove("ls-good");
    body.querySelector("[data-ls-show]").hidden = true;
    refreshKw(body);
  }
  function refreshKw(body) { each(body.querySelectorAll(".ls-kw"), function (kw) { try { kw.dispatchEvent(new Event("ls-refresh")); } catch (e) {} }); }

  function reset(body) {
    each(body.querySelectorAll("select,input"), function (f) {
      f.value = ""; f.classList.remove("ls-ok", "ls-no"); f.removeAttribute("aria-invalid");
    });
    each(body.querySelectorAll(".ls-tfn button"), function (b) {
      b.setAttribute("aria-pressed", "false"); b.classList.remove("ls-ok", "ls-no");
    });
    each(body.querySelectorAll(".ls-why"), function (w) { w.hidden = true; });
    unmark(body);
    var sh = body.querySelector("[data-ls-show]"); if (sh) sh.hidden = true;
    refreshKw(body);
    body.querySelector(".ls-score").textContent = "";
    var d = body.parentNode.querySelector(".ls-done");
    if (d) d.textContent = "";
  }

  /* Key words: one box per word takes one letter. Type it, or pick a box and click (or tap) a meaning.
     On touch screens the boxes are read-only so no keyboard covers the list: tap a word, then its meaning. */
  var touch = !!(window.matchMedia && window.matchMedia("(pointer: coarse)").matches);
  each(root.querySelectorAll(".ls-kw"), function (kw) {
    var boxes = [].slice.call(kw.querySelectorAll(".ls-kwi")), active = null;
    /* on a phone the meanings sit under the boxes, so a line that stays in view says which word is being answered */
    var list = kw.querySelector(".ls-kw-m"), now = document.createElement("p");
    now.className = "ls-kw-now"; now.setAttribute("aria-live", "polite"); now.hidden = true;
    list.parentNode.insertBefore(now, list);
    function say() {
      if (!active) { now.hidden = true; return; }
      now.textContent = "Meaning of: ";
      var b = document.createElement("b"); b.textContent = active.parentNode.querySelector("b").textContent; now.appendChild(b);
      now.hidden = false;
    }
    function used() {
      var have = boxes.map(function (b) { return b.value; });
      each(kw.querySelectorAll(".ls-kw-m li"), function (li) { li.classList.toggle("ls-used", have.indexOf(li.getAttribute("data-l")) > -1); });
    }
    function pick(b) {
      active = b;
      boxes.forEach(function (x) { x.parentNode.classList.toggle("ls-on", x === b); });
      say();
    }
    function nextEmpty(from) {
      var at = boxes.indexOf(from);
      for (var k = 1; k <= boxes.length; k++) { var b = boxes[(at + k) % boxes.length]; if (!b.value) return b; }
      return null;
    }
    function put(b, letter) {
      b.value = letter;
      b.classList.remove("ls-ok", "ls-no"); b.removeAttribute("aria-invalid");
      var m = b.nextElementSibling; if (m && m.classList.contains("ls-mark")) m.parentNode.removeChild(m);
      used();
      var n = letter ? nextEmpty(b) : null;
      if (n) { pick(n); if (!touch) n.focus(); }
      else if (letter && !nextEmpty(b)) { pick(null); }          // every box is filled
    }
    boxes.forEach(function (b) {
      if (touch) b.readOnly = true;
      b.addEventListener("focus", function () { pick(b); if (!touch) b.select(); });
      b.addEventListener("click", function () { pick(b); });
      b.addEventListener("input", function () {
        var v = b.value.toUpperCase().replace(/[^A-Z]/g, "");
        if (v > b.getAttribute("data-max")) v = "";          // only the letters on the list
        put(b, v);
      });
      b.addEventListener("keydown", function (e) {
        if (e.key === "Backspace" && !b.value) { var at = boxes.indexOf(b); if (at > 0) { boxes[at - 1].focus(); } }
      });
    });
    kw.querySelector(".ls-kw-m").addEventListener("click", function (e) {
      var li = e.target.closest("li[data-l]"); if (!li) return;
      var b = active || nextEmpty(boxes[boxes.length - 1]) || boxes[0];
      put(b, li.getAttribute("data-l"));
    });
    kw.addEventListener("ls-refresh", function () { used(); if (touch) pick(nextEmpty(boxes[boxes.length - 1])); });
    if (touch) pick(boxes[0]);
  });

  /* Vocabulary and Language focus: a word chosen for a gap is crossed out in the word box */
  function spend(body) {
    var bank = body && body.querySelector(".ls-bank"); if (!bank) return;
    var have = [].map.call(body.querySelectorAll("select.ls-g"), function (f) { return norm(f.value); });
    each(bank.children, function (w) { w.classList.toggle("ls-spent", have.indexOf(norm(w.textContent)) > -1); });
  }
  root.addEventListener("change", function (e) {
    if (!e.target.matches("select.ls-g")) return;
    e.target.classList.remove("ls-ok", "ls-no"); e.target.removeAttribute("aria-invalid");   // a new choice is unchecked
    var m = e.target.nextElementSibling; if (m && m.classList.contains("ls-mark")) m.parentNode.removeChild(m);
    spend(e.target.closest(".ls-body"));
  });
  /* Verb forms: Enter moves to the next gap, and checks the task after the last one */
  root.addEventListener("keydown", function (e) {
    if (e.key !== "Enter" || !e.target.matches("input.ls-g")) return;
    e.preventDefault();
    var body = e.target.closest(".ls-body"), all = [].slice.call(body.querySelectorAll("input.ls-g")), n = all[all.indexOf(e.target) + 1];
    if (n) n.focus(); else check(body);
  });

  root.addEventListener("click", function (e) {
    var all = e.target.closest("[data-ls-all]");
    if (all) {
      var open = all.textContent === "Open all";
      each(root.querySelectorAll('.ls-task[data-ls-task="4"],.ls-task[data-ls-task="5"],.ls-task[data-ls-task="6"],.ls-task[data-ls-task="7"]'),
        function (t) { t.open = open; });
      all.textContent = open ? "Close all" : "Open all";
      return;
    }
    var v = e.target.closest(".ls-tfn button");
    if (v) {
      each(v.parentNode.querySelectorAll("button"), function (b) {
        b.setAttribute("aria-pressed", b === v ? "true" : "false"); b.classList.remove("ls-ok", "ls-no");
      });
      var old = v.parentNode.querySelector(".ls-mark"); if (old) old.parentNode.removeChild(old);   // a new choice is unchecked
      return;
    }
    var body = e.target.closest(".ls-body");
    if (!body) return;
    if (e.target.closest("[data-ls-check]")) check(body);
    else if (e.target.closest("[data-ls-show]")) showAnswers(body);
    else if (e.target.closest("[data-ls-reset]")) reset(body);
    spend(body);
  });
})();
