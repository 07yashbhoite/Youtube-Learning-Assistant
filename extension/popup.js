// popup.js
var msg     = document.getElementById("msg");
var actions = document.getElementById("actions");

chrome.tabs.query({ active: true, currentWindow: true }, function (tabs) {
  var tab = tabs[0];
  var url = tab ? (tab.url || "") : "";

  if (!url.includes("youtube.com/watch")) {
    msg.innerHTML = '<div class="warn">⚠ Open a YouTube video first, then click this icon.</div>';
    actions.innerHTML =
      '<div class="step"><div class="snum">1</div><div class="stxt"><strong>Go to YouTube</strong><span>Open any video with CC captions</span></div></div>' +
      '<div class="step"><div class="snum">2</div><div class="stxt"><strong>Click this icon</strong><span>The sidebar will appear on the right</span></div></div>' +
      '<div class="step"><div class="snum">3</div><div class="stxt"><strong>Click Analyze Video</strong><span>AI generates your learning materials</span></div></div>';
    return;
  }

  // Inject sidebar if needed, then open it
  chrome.scripting.insertCSS({ target: { tabId: tab.id }, files: ["styles.css"] }, function () {
    chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["content.js"] }, function () {
      setTimeout(function () {
        chrome.scripting.executeScript({
          target: { tabId: tab.id },
          func: function () {
            var sb  = document.getElementById("yla-root");
            var btn = document.getElementById("yla-toggle");
            if (!sb) return "not_found";
            sb.classList.remove("yla-closed");
            if (btn) { btn.classList.add("yla-toggle-open"); }
            return "opened";
          }
        }, function (results) {
          var r = results && results[0] && results[0].result;
          msg.textContent = r === "opened"
            ? "✅ Sidebar opened! Switch to YouTube and click Analyze Video."
            : "⚠ Could not open sidebar. Try refreshing the YouTube tab.";

          var switchBtn = document.createElement("button");
          switchBtn.className   = "btn";
          switchBtn.textContent = "Switch to YouTube Tab →";
          switchBtn.onclick = function () {
            chrome.tabs.update(tab.id, { active: true });
            window.close();
          };
          actions.appendChild(switchBtn);
        });
      }, 400);
    });
  });
});
