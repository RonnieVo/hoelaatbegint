/* hoelaatbegint.nl — countdowns en statussen die vanzelf meelopen met de tijd */
(function () {
  var DUR = { darts: 240, voetbal: 120, handbal: 100, f1: 120, hockey: 90, schaatsen: 240, veldrijden: 75 };

  function parts(ms) {
    var m = Math.floor(ms / 60000), d = Math.floor(m / 1440), h = Math.floor((m % 1440) / 60), mm = m % 60;
    if (d >= 2) return d + " dagen";
    if (d === 1) return "1 dag en " + h + " uur";
    if (h >= 1) return h + " uur " + mm + " min";
    return mm + " min";
  }
  function sameDay(a, b) {
    var f = function (x) { return x.toLocaleDateString("nl-NL", { timeZone: "Europe/Amsterdam" }); };
    return f(a) === f(b);
  }
  function tick() {
    var now = new Date();
    document.querySelectorAll("[data-start]").forEach(function (el) {
      var start = new Date(el.getAttribute("data-start"));
      var mins = DUR[el.getAttribute("data-sport")] || 120;
      var end = new Date(start.getTime() + mins * 60000);
      var cd = el.querySelector(".countdown"), badge = el.querySelector(".badge");
      if (now < start) {
        if (cd) cd.textContent = "nog " + parts(start - now);
        if (badge && sameDay(now, start)) { badge.className = "badge today"; badge.textContent = "Vandaag"; }
      } else if (now < end) {
        if (cd) cd.textContent = "is bezig";
        if (badge) { badge.className = "badge live"; badge.textContent = "Bezig"; }
      } else {
        if (cd) cd.textContent = "afgelopen";
        if (badge) { badge.className = "badge"; badge.textContent = "Afgelopen"; }
        el.classList.add("is-past");
      }
    });
    // sportkaarten op de homepage: knipperend 'Live' zolang er iets bezig is, daarna door naar de volgende van vandaag
    document.querySelectorAll(".sport-card[data-evs]").forEach(function (card) {
      var evs = JSON.parse(card.getAttribute("data-evs")), live = null, nxt = null;
      evs.forEach(function (x) { var s = new Date(x.s), e = new Date(x.e);
        if (now >= s && now < e && !live) live = x; else if (now < s && !nxt) nxt = x; });
      var show = live || nxt, b = card.querySelector(".sc-badge"), t = card.querySelector(".next b"), w = card.querySelector(".sc-what");
      card.classList.toggle("is-live", !!live);
      if (b) { b.className = "sc-badge" + (live ? " live" : ""); b.textContent = live ? "Live" : (show ? "Vandaag" : "Afgelopen"); }
      if (show && t) t.textContent = show.t;
      if (show && w) w.textContent = show.w;
      if (!show) card.classList.remove("today");
    });
    // tijdlijn: eerstvolgende oranje, nu-lijn
    var tls = document.querySelectorAll(".tl");
    tls.forEach(function (tl) {
      var blocks = Array.prototype.slice.call(tl.querySelectorAll(".tl-b"));
      var next = null;
      blocks.forEach(function (b) { b.classList.remove("next"); var s = new Date(b.getAttribute("data-start")); if (s > now && (!next || s < new Date(next.getAttribute("data-start")))) next = b; });
      if (next) next.classList.add("next");
      if (next && !tl.dataset.scrolled && tl.scrollWidth > tl.clientWidth) { tl.scrollLeft = Math.max(0, next.offsetLeft - 40); tl.dataset.scrolled = "1"; }
      var st = new Date(tl.getAttribute("data-tl-start")), span = +tl.getAttribute("data-tl-span"), line = tl.querySelector(".tl-now");
      var pos = (now - st) / 60000 / span;
      if (line && pos >= 0 && pos <= 1) { line.hidden = false; line.style.left = "calc(var(--chw) + (100% - var(--chw)) * " + pos.toFixed(4) + ")"; } else if (line) { line.hidden = true; }
    });
    // datumblokken zonder tijd (bijv. "14 t/m 22 december") verbergen als ze voorbij zijn
    document.querySelectorAll("[data-end-date]").forEach(function (el) {
      var end = new Date(el.getAttribute("data-end-date") + "T23:59:59+01:00");
      if (now > end) el.classList.add("is-past");
    });
  }
  tick();
  setInterval(tick, 30000);

  // "Meer sporten" sluiten bij klik ernaast of Escape
  var dds = document.querySelectorAll("details.more");
  dds.forEach(function (d) {
    d.addEventListener("toggle", function () { if (d.open) dds.forEach(function (o) { if (o !== d) o.open = false; }); });
  });
  document.addEventListener("click", function (e) { dds.forEach(function (d) { if (d.open && !d.contains(e.target)) d.open = false; }); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") dds.forEach(function (d) { d.open = false; }); });

  // Delen via WhatsApp / native share
  document.querySelectorAll("[data-share]").forEach(function (b) {
    b.addEventListener("click", function (e) {
      var text = b.getAttribute("data-share"), url = location.href;
      if (navigator.share) { e.preventDefault(); navigator.share({ text: text, url: url }).catch(function () {}); }
      else { b.href = "https://wa.me/?text=" + encodeURIComponent(text + " " + url); }
    });
  });

  // Pushmeldingen (OneSignal), alleen als het is ingesteld
  document.querySelectorAll("[data-push]").forEach(function (b) {
    if (!window.OneSignalDeferred) { b.hidden = true; return; }
    b.addEventListener("click", function () {
      window.OneSignalDeferred.push(function (OneSignal) {
        OneSignal.Notifications.requestPermission();
        OneSignal.User.addTag(b.getAttribute("data-push"), "1");
      });
    });
  });

  // Instagram-pop-up: na 5 seconden; na sluiten 14 dagen weg, na klikken 180 dagen
  var igp = document.getElementById("igp");
  if (igp) {
    var KEY = "igp-until", until = 0;
    try { until = +localStorage.getItem(KEY) || 0; } catch (e) {}
    var hide = function (days) {
      igp.hidden = true;
      try { localStorage.setItem(KEY, String(Date.now() + days * 864e5)); } catch (e) {}
    };
    if (Date.now() > until) {
      setTimeout(function () { igp.hidden = false; }, 5000);
      igp.querySelector(".igp-x").addEventListener("click", function () { hide(14); });
      igp.querySelector(".igp-btn").addEventListener("click", function () { hide(180); });
      document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !igp.hidden) hide(14); });
    }
  }

  // Mobiel menu: pijltje rechts zolang er nog meer sporten zijn; tik = verder schuiven
  var box = document.querySelector(".navbox"), nav = box && box.querySelector(".nav");
  if (nav) {
    var upd = function () { box.classList.toggle("more-right", nav.scrollLeft + nav.clientWidth < nav.scrollWidth - 8); };
    nav.addEventListener("scroll", upd, { passive: true }); window.addEventListener("resize", upd); upd();
    box.querySelector(".nav-next").addEventListener("click", function () { nav.scrollBy({ left: nav.clientWidth * 0.7, behavior: "smooth" }); });
  }

  // Mobiel menu-scherm (hamburger / 'Alle sporten')
  var sheet = document.getElementById("sheet"), burger = document.querySelector(".burger");
  if (sheet && burger) {
    var setOpen = function (open) {
      if (open) document.documentElement.style.setProperty("--sheet-top", document.querySelector(".site-head").getBoundingClientRect().bottom + "px");
      sheet.hidden = !open; document.body.classList.toggle("menu-open", open); burger.setAttribute("aria-expanded", open ? "true" : "false");
    };
    burger.addEventListener("click", function () { setOpen(sheet.hidden); });
    var chip = document.querySelector(".all-chip"); if (chip) chip.addEventListener("click", function () { setOpen(true); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !sheet.hidden) setOpen(false); });
    window.addEventListener("resize", function () { if (window.innerWidth > 760 && !sheet.hidden) setOpen(false); });
  }
})();
