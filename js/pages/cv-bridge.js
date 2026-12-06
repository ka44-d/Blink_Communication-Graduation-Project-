/* ========================================
   BLINK CV BRIDGE
   Listens to CV events on the backend WebSocket
   and drives the keyboard page:
     blink       -> click the highlighted item
     left / up   -> highlight previous item
     right/down  -> highlight next item
======================================== */

(function () {
  const WS_URL = "ws://127.0.0.1:8000/ws";
  const AUTO_SCAN_MS = 0;       // 0 = off. e.g. 1500 = auto-move highlight every 1.5s
  const BLINK_COOLDOWN_MS = 700; // ignore repeated blinks inside this window

  /* ---------- styles ---------- */
  const style = document.createElement("style");
  style.textContent = `
    .cv-focus {
      outline: 4px solid #ffb300 !important;
      outline-offset: 3px;
      box-shadow: 0 0 0 6px rgba(255, 179, 0, 0.35) !important;
      transition: outline 0.1s;
    }
    #cvStatusDot {
      position: fixed; bottom: 10px; left: 10px; z-index: 99999;
      width: 12px; height: 12px; border-radius: 50%;
      background: #d32f2f; opacity: 0.85;
    }
    #cvStatusDot.on { background: #2e7d32; }
  `;
  document.head.appendChild(style);

  const dot = document.createElement("div");
  dot.id = "cvStatusDot";
  dot.title = "CV connection";
  document.body.appendChild(dot);

  /* ---------- scannable items ---------- */
  function visible(el) {
    return el && !el.disabled && el.offsetParent !== null;
  }

  function getItems() {
    const dialog = document.getElementById("letterDialog");
    const emergency = document.getElementById("emergencyDialog");
    let list;

    if (emergency && emergency.open) {
      list = [
        emergency.querySelector(".primary-button"),
        emergency.querySelector(".modal-close")
      ];
    } else if (dialog && dialog.open) {
      list = [
        ...document.querySelectorAll("#letterGrid .letter-button"),
        document.getElementById("popupSpaceBtn"),
        document.getElementById("popupDeleteBtn"),
        document.getElementById("letterExitBtn")
      ];
    } else {
      list = [
        ...document.querySelectorAll(".keyboard-group"),
        ...document.querySelectorAll(
          "#keyboardSuggestions button, #keyboardSuggestions [role='button']"
        ),
        document.getElementById("keyboardSpeakBtn"),
        document.getElementById("keyboardClearBtn"),
        document.getElementById("keyboardBackBtn"),
        document.getElementById("keyboardNextBtn"),
        document.getElementById("keyboardEmergencyBtn")
      ];
    }

    return list.filter(visible);
  }

  let current = null;

  function setFocus(el) {
    document.querySelectorAll(".cv-focus").forEach(x => x.classList.remove("cv-focus"));
    current = el;
    if (el) {
      el.classList.add("cv-focus");
      el.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  }

  function move(step) {
    const items = getItems();
    if (!items.length) return;

    let index = items.indexOf(current);
    if (index === -1) {
      index = step > 0 ? 0 : items.length - 1;
    } else {
      index = (index + step + items.length) % items.length;
    }
    setFocus(items[index]);
  }

  let lastBlink = 0;

  function select() {
    const now = Date.now();
    if (now - lastBlink < BLINK_COOLDOWN_MS) return;
    lastBlink = now;

    const items = getItems();
    if (!current || !items.includes(current)) {
      move(1); // nothing highlighted yet: first blink just starts the scan
      return;
    }

    const target = current;
    target.click();

    // the dialog opened/closed or the list changed: restart from the first item
    setTimeout(() => {
      const after = getItems();
      if (!after.includes(target) || document.getElementById("letterDialog")?.open ||
          document.getElementById("emergencyDialog")?.open) {
        setFocus(after[0] || null);
      }
    }, 150);
  }

  /* ---------- event handling ---------- */
  let lastState = "";

  function handle(raw) {
    let data = null;
    try {
      data = typeof raw === "string" ? JSON.parse(raw) : raw;
    } catch (e) {
      data = null;
    }

    let name = "";

    if (data && typeof data === "object") {
      if (data.type === "status") {
        // status heartbeat repeats every second: act only when the state changes
        const state = String(data.state || "");
        const changed = state !== lastState;
        lastState = state;
        if (!changed) return;
        name = state;
      } else {
        name = data.event || data.action || data.gesture || data.name ||
               data.direction || data.type || "";
      }
    } else {
      name = String(raw);
    }

    name = String(name).toLowerCase();
    if (!name || name === "idle" || name === "cooldown") return;

    console.log("[CV] event:", name);

    if (name.includes("blink") || /(select|click|confirm|press|activate)/.test(name)) return select();
    if (/(left|up|prev|back)/.test(name)) return move(-1);
    if (/(right|down|next|forward)/.test(name)) return move(1);

    console.log("[CV] unhandled event:", name);
  }

  /* ---------- websocket with auto-reconnect ---------- */
  let ws = null;
  let retry = 1000;

  function connect() {
    ws = new WebSocket(WS_URL);

    ws.onopen = () => {
      retry = 1000;
      dot.classList.add("on");
      console.log("[CV] connected to", WS_URL);
    };

    ws.onmessage = (event) => {
      handle(event.data);
    };

    ws.onclose = () => {
      dot.classList.remove("on");
      setTimeout(connect, retry);
      retry = Math.min(retry * 2, 8000);
    };

    ws.onerror = () => ws.close();
  }

  connect();

  if (AUTO_SCAN_MS > 0) {
    setInterval(() => move(1), AUTO_SCAN_MS);
  }

  // manual testing from the browser console: BlinkCV.handle("blink")
  window.BlinkCV = { handle, move, select };
})();