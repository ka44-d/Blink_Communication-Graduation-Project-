
/* ========================================
   ROOM PAGE
======================================== */

applyLanguage();

/* ========================================
   ROOM DEVICES
======================================== */

// Initial states
const roomStates = {
  light: false,
  fan: false,
  door: false
};

// Get current room language
function getRoomTranslations() {
  const currentLang = document.documentElement.lang;
  return translations[currentLang].roomPage;
}

// Update one device
function updateRoomDevice(device) {
  const roomTranslations = getRoomTranslations();

  const elements = {
    light: {
      button: document.getElementById("roomLightBtn"),
      state: document.getElementById("roomLightState"),
      icon: "💡"
    },
    fan: {
      button: document.getElementById("roomFanBtn"),
      state: document.getElementById("roomFanState"),
      icon: "🌀"
    },
    door: {
      button: document.getElementById("roomDoorBtn"),
      state: document.getElementById("roomDoorState"),
      icon: "🚪"
    }
  };

  const item = elements[device];
  if (!item || !item.button || !item.state) return;

  const isActive = roomStates[device];

  // Update state text
  if (device === "door") {
    item.state.textContent = isActive
      ? roomTranslations.open
      : roomTranslations.closed;
  } else {
    item.state.textContent = isActive
      ? roomTranslations.on
      : roomTranslations.off;
  }

  // Update button appearance
  item.button.classList.toggle("is-active", isActive);
  item.button.classList.toggle("is-open", device === "door" && isActive);

  // Accessibility
  item.button.setAttribute("aria-pressed", String(isActive));
}

// Toggle device
function toggleRoomDevice(device) {
  roomStates[device] = !roomStates[device];
  updateRoomDevice(device);
}

// Button events
document.getElementById("roomLightBtn")
  .addEventListener("click", () => toggleRoomDevice("light"));

document.getElementById("roomFanBtn")
  .addEventListener("click", () => toggleRoomDevice("fan"));

document.getElementById("roomDoorBtn")
  .addEventListener("click", () => toggleRoomDevice("door"));

// Refresh translations after language change
document.getElementById("languageBtn")
  .addEventListener("click", () => {
    updateRoomDevice("light");
    updateRoomDevice("fan");
    updateRoomDevice("door");
  });

// Initial display
updateRoomDevice("light");
updateRoomDevice("fan");
updateRoomDevice("door");
