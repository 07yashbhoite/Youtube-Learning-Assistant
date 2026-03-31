/**
 * content.js — YouTube Learning Assistant v3.0
 *
 * How it works:
 *   1. Injects a sidebar + toggle button into every YouTube video page.
 *   2. When user clicks "Analyze", sends ONLY the video_id to the backend.
 *   3. The backend fetches the transcript and runs AI analysis.
 *   4. Results are rendered in the sidebar.
 *
 * No transcript extraction in the browser — avoids all CSP issues.
 */

(function () {
  "use strict";

  // ── Config ──────────────────────────────────────────────────────────────
  var BACKEND = "http://localhost:8000";
  var cache   = {};

  // ── Guard: only inject once ─────────────────────────────────────────────
  if (document.getElementById("yla-root")) return;

  // ── Boot ────────────────────────────────────────────────────────────────
  if (document.body) {
    boot();
  } else {
    document.addEventListener("DOMContentLoaded", boot);
  }

  function boot() {
    if (onVideoPage()) inject();

    // YouTube SPA navigation — watch for URL changes
    var lastUrl = location.href;
    new MutationObserver(function () {
      if (location.href === lastUrl) return;
      lastUrl = location.href;
      if (!onVideoPage()) return;
      var c = document.getElementById("yla-content");
      if (c) { welcome(c); } else { inject(); }
    }).observe(document.documentElement, { childList: true, subtree: true });
  }

  function onVideoPage() {
    return location.pathname === "/watch" && location.search.indexOf("v=") !== -1;
  }

  // ── Inject sidebar + toggle ─────────────────────────────────────────────
  function inject() {
    // Toggle button on right edge
    var btn = document.createElement("button");
    btn.id        = "yla-toggle";
    btn.className = "yla-toggle";
    btn.innerHTML = '<span class="yla-toggle-icon">&#127891;</span><span class="yla-toggle-label">Learn</span>';
    btn.onclick   = toggleSidebar;
    document.body.appendChild(btn);

    // Sidebar
    var sb = document.createElement("div");
    sb.id        = "yla-root";
    sb.className = "yla-sidebar yla-closed";
    sb.innerHTML =
      '<div class="yla-head">' +
        '<span class="yla-head-title">&#127891; Learning Assistant</span>' +
        '<button class="yla-x" id="yla-x">&#x2715;</button>' +
      '</div>' +
      '<div class="yla-body" id="yla-content"></div>';
    document.body.appendChild(sb);

    document.getElementById("yla-x").onclick = closeSidebar;
    welcome(document.getElementById("yla-content"));
  }

  // ── Sidebar open / close ────────────────────────────────────────────────
  function toggleSidebar() {
    var sb  = document.getElementById("yla-root");
    var btn = document.getElementById("yla-toggle");
    if (!sb) return;
    if (sb.classList.contains("yla-closed")) {
      sb.classList.remove("yla-closed");
      btn && btn.classList.add("yla-toggle-open");
    } else {
      closeSidebar();
    }
  }

  function closeSidebar() {
    var sb  = document.getElementById("yla-root");
    var btn = document.getElementById("yla-toggle");
    if (sb)  sb.classList.add("yla-closed");
    if (btn) btn.classList.remove("yla-toggle-open");
  }

  // ── Welcome screen ──────────────────────────────────────────────────────
  function welcome(el) {
    if (!el) return;
    el.innerHTML =
      '<div class="yla-welcome">' +
        '<div class="yla-welcome-emoji">&#127891;</div>' +
        '<h2>Ready to learn?</h2>' +
        '<p>Click the button below to generate AI-powered notes, summary, timestamps and a quiz for this video.</p>' +
        '<button class="yla-btn-primary" id="yla-go">&#128269; Analyze Video</button>' +
        '<p class="yla-small">Needs: video captions (CC) + backend on port 8000</p>' +
      '</div>';
    document.getElementById("yla-go").onclick = analyze;
  }

  // ── Analyze ─────────────────────────────────────────────────────────────
  function analyze() {
    var el  = document.getElementById("yla-content");
    var vid = new URLSearchParams(location.search).get("v");

    if (!vid) { error(el, "No video ID found. Make sure you are on a YouTube watch page."); return; }
    if (cache[vid]) { render(el, cache[vid]); return; }

    loading(el, "Fetching transcript and analyzing with AI\u2026\n(15\u201330 seconds)");

    var title = "";
    var selectors = [
      "h1.ytd-video-primary-info-renderer yt-formatted-string",
      "#title h1 yt-formatted-string",
      "h1.ytd-watch-metadata yt-formatted-string"
    ];
    for (var i = 0; i < selectors.length; i++) {
      var node = document.querySelector(selectors[i]);
      if (node && node.textContent.trim()) { title = node.textContent.trim(); break; }
    }
    if (!title) title = document.title.replace(" - YouTube", "").trim() || "YouTube Video";

    fetch(BACKEND + "/analyze", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ video_id: vid, title: title })
    })
    .then(function (res) {
      if (!res.ok) {
        return res.json().then(function (j) {
          throw new Error(j.detail || ("Server error " + res.status));
        }).catch(function () {
          throw new Error("Server error " + res.status);
        });
      }
      return res.json();
    })
    .then(function (data) {
      cache[vid] = data;
      render(el, data);
    })
    .catch(function (e) {
      var msg = e.message || String(e);
      if (msg.indexOf("fetch") !== -1 || msg.indexOf("Failed") !== -1 || msg.indexOf("NetworkError") !== -1) {
        error(el,
          "Cannot reach backend (localhost:8000).\n\n" +
          "Run these commands:\n" +
          "  cd yla2\\backend\n" +
          "  venv\\Scripts\\activate\n" +
          "  python main.py\n\n" +
          "Then verify: http://localhost:8000/health"
        );
      } else {
        error(el, msg);
      }
    });
  }

  // ── Loading / Error ─────────────────────────────────────────────────────
  function loading(el, msg) {
    el.innerHTML =
      '<div class="yla-loading">' +
        '<div class="yla-spin"></div>' +
        '<p>' + esc(msg) + '</p>' +
      '</div>';
  }

  function error(el, msg) {
    el.innerHTML =
      '<div class="yla-err">' +
        '<div style="font-size:32px">&#9888;</div>' +
        '<h3>Something went wrong</h3>' +
        '<pre>' + esc(msg) + '</pre>' +
        '<button class="yla-btn-primary" id="yla-back">&#8592; Try Again</button>' +
      '</div>';
    document.getElementById("yla-back").onclick = function () {
      welcome(document.getElementById("yla-content"));
    };
  }

  // ── Render results ──────────────────────────────────────────────────────
  function render(el, d) {
    el.innerHTML =
      '<div class="yla-tabs" id="yla-tabs">' +
        '<button class="yla-tab yla-tab-on" data-t="summary">Summary</button>' +
        '<button class="yla-tab" data-t="notes">Notes</button>' +
        '<button class="yla-tab" data-t="timeline">Timeline</button>' +
        '<button class="yla-tab" data-t="quiz">Quiz</button>' +
      '</div>' +
      '<div id="yla-panels">' +
        panelSummary(d) +
        panelNotes(d) +
        panelTimeline(d) +
        panelQuiz(d) +
      '</div>';

    // Tab clicks
    el.querySelectorAll(".yla-tab").forEach(function (tab) {
      tab.addEventListener("click", function () {
        el.querySelectorAll(".yla-tab").forEach(function (t) { t.classList.remove("yla-tab-on"); });
        el.querySelectorAll(".yla-panel").forEach(function (p) { p.style.display = "none"; });
        tab.classList.add("yla-tab-on");
        var panel = el.querySelector('[data-panel="' + tab.dataset.t + '"]');
        if (panel) panel.style.display = "block";
      });
    });

    // Timestamp seek
    el.querySelectorAll(".yla-ts").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var secs = toSecs(btn.dataset.time);
        var v = document.querySelector("video");
        if (v) { v.currentTime = secs; v.play(); }
        el.querySelectorAll(".yla-ts").forEach(function (b) { b.classList.remove("yla-ts-on"); });
        btn.classList.add("yla-ts-on");
      });
    });

    // Quiz
    el.querySelectorAll(".yla-opt").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var qi   = btn.dataset.q;
        var wrap = el.querySelector('[data-qblock="' + qi + '"]');
        var fb   = el.querySelector('[data-fb="' + qi + '"]');
        if (!wrap || btn.disabled) return;
        wrap.querySelectorAll(".yla-opt").forEach(function (b) { b.disabled = true; });
        var ok = btn.dataset.opt === btn.dataset.ans;
        btn.classList.add(ok ? "yla-opt-ok" : "yla-opt-no");
        if (!ok) {
          wrap.querySelectorAll(".yla-opt").forEach(function (b) {
            if (b.dataset.opt === btn.dataset.ans) b.classList.add("yla-opt-ok");
          });
        }
        if (fb) {
          fb.textContent = ok ? "\u2713 Correct!" : "\u2717 Answer: " + btn.dataset.ans;
          fb.className   = "yla-fb " + (ok ? "yla-fb-ok" : "yla-fb-no");
          fb.style.display = "block";
        }
      });
    });
  }

  // ── Panel builders ──────────────────────────────────────────────────────
  function panelSummary(d) {
    var pts = (d.key_points || []).map(function (p) { return "<li>" + esc(p) + "</li>"; }).join("");
    return (
      '<div class="yla-panel" data-panel="summary" style="display:block">' +
        '<div class="yla-sec"><div class="yla-sec-title">Summary</div>' +
          '<p class="yla-text">' + esc(d.summary || "") + '</p></div>' +
        '<div class="yla-sec"><div class="yla-sec-title">Key Points</div>' +
          '<ul class="yla-kp">' + (pts || "<li>None</li>") + '</ul></div>' +
      '</div>'
    );
  }

  function panelNotes(d) {
    var cards = (d.notes || []).map(function (n) {
      return (
        '<div class="yla-card">' +
          '<div class="yla-card-h">' + esc(n.heading) + '</div>' +
          '<p class="yla-text">' + esc(n.content) + '</p>' +
        '</div>'
      );
    }).join("");
    return (
      '<div class="yla-panel" data-panel="notes" style="display:none">' +
        '<div class="yla-sec"><div class="yla-sec-title">Structured Notes</div>' +
          (cards || "<p class='yla-dim'>No notes.</p>") +
        '</div>' +
      '</div>'
    );
  }

  function panelTimeline(d) {
    var rows = (d.timestamps || []).map(function (ts) {
      return (
        '<button class="yla-ts" data-time="' + esc(ts.time) + '">' +
          '<span class="yla-ts-t">' + esc(ts.time) + '</span>' +
          '<span class="yla-ts-topic">' + esc(ts.topic) + '</span>' +
          '<span class="yla-ts-play">&#9654;</span>' +
        '</button>'
      );
    }).join("");
    return (
      '<div class="yla-panel" data-panel="timeline" style="display:none">' +
        '<div class="yla-sec"><div class="yla-sec-title">Timeline</div>' +
          '<p class="yla-dim" style="margin-bottom:10px">Click a row to jump to that moment.</p>' +
          (rows || "<p class='yla-dim'>No timestamps.</p>") +
        '</div>' +
      '</div>'
    );
  }

  function panelQuiz(d) {
    var qs = (d.quiz || []).map(function (q, i) {
      var opts = (q.options || []).map(function (o) {
        return (
          '<button class="yla-opt" data-q="' + i + '" data-opt="' + esc(o) + '" data-ans="' + esc(q.answer) + '">' +
            esc(o) +
          '</button>'
        );
      }).join("");
      return (
        '<div class="yla-qblock" data-qblock="' + i + '">' +
          '<p class="yla-qt"><strong>Q' + (i + 1) + '.</strong> ' + esc(q.question) + '</p>' +
          '<div class="yla-opts">' + opts + '</div>' +
          '<div class="yla-fb" data-fb="' + i + '" style="display:none"></div>' +
        '</div>'
      );
    }).join("");
    return (
      '<div class="yla-panel" data-panel="quiz" style="display:none">' +
        '<div class="yla-sec"><div class="yla-sec-title">Quiz</div>' +
          (qs || "<p class='yla-dim'>No questions.</p>") +
        '</div>' +
      '</div>'
    );
  }

  // ── Utilities ───────────────────────────────────────────────────────────
  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
  }

  function toSecs(t) {
    var p = String(t || "0").split(":").map(Number);
    if (p.length === 3) return p[0] * 3600 + p[1] * 60 + p[2];
    if (p.length === 2) return p[0] * 60 + p[1];
    return p[0] || 0;
  }

}());
