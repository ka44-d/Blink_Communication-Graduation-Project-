
/* ========================================
   ENTERTAINMENT PAGE
======================================== */

applyLanguage();

/* ========================================
   ENTERTAINMENT ELEMENTS
======================================== */

const entertainmentCards = document.querySelectorAll(".entertainment-card");

const entertainmentMessage = $("entertainmentMessage");
const entertainmentPlayer = $("entertainmentPlayer");
const playerTitle = $("playerTitle");
const playerContent = $("playerContent");
const closePlayerBtn = $("closePlayerBtn");

/* ========================================
   CLOSE PLAYER
======================================== */
function closeEntertainmentPlayer() {
  entertainmentPlayer.classList.add("hidden");
  playerContent.innerHTML = "";
  document.getElementById("entertainmentPage")
    .classList.remove("youtube-active");
}


/* ========================================
   QURAN PLAYER
======================================== */

const QURAN_AUDIO_BASE = "https://server13.mp3quran.net/husr/";

let quranSurahs = [];
let currentSurahIndex = 0;


async function openQuranPlayer() {
  const page = document.getElementById("entertainmentPage");

  page.classList.add("youtube-active");
  entertainmentPlayer.classList.remove("hidden");
  entertainmentMessage.classList.add("hidden");

  playerTitle.textContent = "";

  playerContent.innerHTML = `
    <div class="quran-player-wrapper">

      <h2 class="quran-player-heading">
        ${lang === "ar" ? "القرآن الكريم" : "Holy Quran"}
      </h2>

      <p class="quran-reciter">
        ${lang === "ar"
          ? "القارئ: محمود خليل الحصري"
          : "Reciter: Mahmoud Khalil Al-Hussary"}
      </p>

      <div class="quran-surah-picker">
        <label for="quranSurahSelect">
          ${lang === "ar" ? "اختر السورة" : "Select Surah"}
        </label>

        <select id="quranSurahSelect">
          <option value="">
            ${lang === "ar" ? "جاري تحميل السور..." : "Loading Surahs..."}
          </option>
        </select>
      </div>

      <audio id="quranAudio" preload="none"></audio>

      <!-- Progress and time -->
      <div class="quran-progress-area">
        <div class="quran-time-row">
          <span id="quranCurrentTime">0:00</span>
          <span id="quranDuration">0:00</span>
        </div>

        <input
          type="range"
          id="quranProgress"
          min="0"
          max="100"
          step="0.1"
          value="0"
          aria-label="Audio progress">
      </div>


<!-- Main controls -->
<div class="quran-main-controls">

  <!-- Play / Pause -->
  <button type="button" id="quranPlayBtn"
    class="quran-control-btn quran-play-btn"
    aria-label="Play">
    ▶
  </button>

  <!-- Mute / Unmute -->
  <button type="button" id="quranMuteBtn"
    class="quran-control-btn"
    aria-label="Mute">
    🔊
  </button>

  <!-- Next Surah -->
  <button type="button" id="quranNextBtn"
    class="quran-control-btn">
    <span>⏭</span>
    <small>${lang === "ar" ? "التالي" : "Next"}</small>
  </button>

  <!-- Previous Surah -->
  <button type="button" id="quranPreviousBtn"
    class="quran-control-btn">
    <span>⏮</span>
    <small>${lang === "ar" ? "السابق" : "Previous"}</small>
  </button>

  <!-- Speed Options -->
  <div class="quran-options">
    <button type="button" id="quranOptionsBtn"
      class="quran-options-btn"
      aria-label="Playback options"
      aria-expanded="false">
      ⋮
    </button>

    <div id="quranSpeedMenu" class="quran-speed-menu hidden">
      <p>${lang === "ar" ? "سرعة التشغيل" : "Playback speed"}</p>

      <button type="button" data-speed="0.75">0.75×</button>
      <button type="button" data-speed="1">1×</button>
      <button type="button" data-speed="1.25">1.25×</button>
      <button type="button" data-speed="1.5">1.5×</button>
      <button type="button" data-speed="2">2×</button>
    </div>
  </div>

</div>


      <!-- Speed menu -->
      <div class="quran-options">
        <button type="button" id="quranOptionsBtn"
          class="quran-options-btn"
          aria-label="Playback options"
          aria-expanded="false">
          ⋮
        </button>

        <div id="quranSpeedMenu" class="quran-speed-menu hidden">
          <p>${lang === "ar" ? "سرعة التشغيل" : "Playback speed"}</p>

          <button type="button" data-speed="0.75">0.75×</button>
          <button type="button" data-speed="1">1×</button>
          <button type="button" data-speed="1.25">1.25×</button>
          <button type="button" data-speed="1.5">1.5×</button>
          <button type="button" data-speed="2">2×</button>
        </div>
      </div>

      <p id="quranPlayerStatus" aria-live="polite"></p>

      <button
        type="button"
        id="returnToEntertainmentBtn"
        class="primary-button youtube-return-btn">
        ${lang === "ar"
          ? "الرجوع إلى الترفيه"
          : "Back to Entertainment"}
      </button>

    </div>
  `;

  const select = document.getElementById("quranSurahSelect");
  const audio = document.getElementById("quranAudio");
  const status = document.getElementById("quranPlayerStatus");

  const playBtn = document.getElementById("quranPlayBtn");
  const muteBtn = document.getElementById("quranMuteBtn");
  const progress = document.getElementById("quranProgress");
  const currentTimeLabel = document.getElementById("quranCurrentTime");
  const durationLabel = document.getElementById("quranDuration");

  const optionsBtn = document.getElementById("quranOptionsBtn");
  const speedMenu = document.getElementById("quranSpeedMenu");

  function formatTime(seconds) {
    if (!Number.isFinite(seconds)) return "0:00";

    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const remainingSeconds = Math.floor(seconds % 60);

    if (hours > 0) {
      return `${hours}:${String(minutes).padStart(2, "0")}:${String(remainingSeconds).padStart(2, "0")}`;
    }

    return `${minutes}:${String(remainingSeconds).padStart(2, "0")}`;
  }

  function updatePlayButton() {
    const playing = !audio.paused;

    playBtn.textContent = playing ? "Ⅱ" : "▶";
    playBtn.setAttribute(
      "aria-label",
      playing
        ? (lang === "ar" ? "إيقاف مؤقت" : "Pause")
        : (lang === "ar" ? "تشغيل" : "Play")
    );
  }

  function updateMuteButton() {
    muteBtn.textContent = audio.muted ? "🔇" : "🔊";
    muteBtn.setAttribute(
      "aria-label",
      audio.muted
        ? (lang === "ar" ? "تشغيل الصوت" : "Unmute")
        : (lang === "ar" ? "كتم الصوت" : "Mute")
    );
  }

  function playSurah(index, autoplay = false) {
    if (index < 0 || index >= quranSurahs.length) return;

    currentSurahIndex = index;

    const surah = quranSurahs[index];
    const surahNumber = String(surah.number).padStart(3, "0");

    select.value = String(surah.number);

    audio.src = `${QURAN_AUDIO_BASE}${surahNumber}.mp3`;
    audio.load();

    currentTimeLabel.textContent = "0:00";
    durationLabel.textContent = "0:00";
    progress.value = 0;

    status.textContent = `${surah.number}. ${surah.name}`;

    if (autoplay) {
      audio.play().catch(error => {
        console.warn("Audio playback was not started:", error);
      });
    }
  }

  // Play / Pause
  playBtn.addEventListener("click", () => {
    if (audio.paused) {
      audio.play().catch(error => {
        console.error("Audio playback error:", error);
      });
    } else {
      audio.pause();
    }
  });

  audio.addEventListener("play", updatePlayButton);
  audio.addEventListener("pause", updatePlayButton);
  audio.addEventListener("ended", updatePlayButton);

  // Mute / Unmute
  muteBtn.addEventListener("click", () => {
    audio.muted = !audio.muted;
    updateMuteButton();
  });

  // Progress and timer
  audio.addEventListener("loadedmetadata", () => {
    durationLabel.textContent = formatTime(audio.duration);
  });

  audio.addEventListener("timeupdate", () => {
    currentTimeLabel.textContent = formatTime(audio.currentTime);

    if (Number.isFinite(audio.duration) && audio.duration > 0) {
      progress.value = (audio.currentTime / audio.duration) * 100;
    }
  });

  progress.addEventListener("input", () => {
    if (Number.isFinite(audio.duration) && audio.duration > 0) {
      audio.currentTime = (Number(progress.value) / 100) * audio.duration;
    }
  });

  // Previous / Next
  document.getElementById("quranPreviousBtn")
    .addEventListener("click", () => {
      playSurah(currentSurahIndex - 1, true);
    });

  document.getElementById("quranNextBtn")
    .addEventListener("click", () => {
      playSurah(currentSurahIndex + 1, true);
    });

  // Automatically play next surah when current one ends
  audio.addEventListener("ended", () => {
    if (currentSurahIndex < quranSurahs.length - 1) {
      playSurah(currentSurahIndex + 1, true);
    }
  });

  // Select a surah
  select.addEventListener("change", () => {
    const index = quranSurahs.findIndex(
      surah => surah.number === Number(select.value)
    );

    playSurah(index, true);
  });

  // Three dots: playback speed options only
  optionsBtn.addEventListener("click", () => {
    const isHidden = speedMenu.classList.toggle("hidden");
    optionsBtn.setAttribute("aria-expanded", String(!isHidden));
  });

  speedMenu.querySelectorAll("[data-speed]").forEach(button => {
    button.addEventListener("click", () => {
      const speed = Number(button.dataset.speed);

      audio.playbackRate = speed;

      speedMenu.classList.add("hidden");
      optionsBtn.setAttribute("aria-expanded", "false");
    });
  });

  // Load surah list
  try {
    const response = await fetch(
      "https://api.mp3quran.net/v4/surahs?locale=ar&all=true"
    );

    if (!response.ok) {
      throw new Error("Could not load Quran surahs");
    }

    const result = await response.json();
    quranSurahs = result.data;

    select.innerHTML = quranSurahs.map(surah => `
      <option value="${surah.number}">
        ${surah.number}. ${surah.name}
      </option>
    `).join("");

    playSurah(0);

  } catch (error) {
    console.error("Quran Player Error:", error);

    select.innerHTML = `
      <option value="">
        ${lang === "ar"
          ? "تعذر تحميل السور"
          : "Could not load surahs"}
      </option>
    `;

    status.textContent =
      lang === "ar"
        ? "تأكد من اتصال الإنترنت وحاول مرة أخرى."
        : "Check your internet connection and try again.";
  }

  // Return to entertainment
  document.getElementById("returnToEntertainmentBtn")
    .addEventListener("click", closeEntertainmentPlayer);

  updatePlayButton();
  updateMuteButton();
}



/* ========================================
   ENTERTAINMENT CARDS
======================================== */

entertainmentCards.forEach(card => {

  card.addEventListener("click", () => {

    const choice = card.dataset.choice;
    const entertainmentTexts = translations[lang].entertainmentPage;

    if (!choice || !entertainmentTexts[choice]) {
      return;
    }

    // Update selected card
    entertainmentCards.forEach(item => {
      item.classList.remove("selected");
    });

    card.classList.add("selected");

    // Update request message
    entertainmentMessage.dataset.choice = choice;

    entertainmentMessage.textContent =
      `${entertainmentTexts.requestPrefix} ${entertainmentTexts[choice]}`;

    entertainmentMessage.classList.remove("hidden");

    // Handle Quran
    if (choice === "quran") {
      openQuranPlayer();
      return;
    }

    // Handle YouTube inside Blink
    if (choice === "youtube") {

      document.getElementById("entertainmentPage")
        .classList.add("youtube-active");

      entertainmentPlayer.classList.remove("hidden");

      playerTitle.textContent = "";

      playerContent.innerHTML = `
        <div class="youtube-player-wrapper">

          <iframe
            src="https://www.youtube-nocookie.com/embed/jfKfPfyJRdk"
            title="YouTube Player"
            referrerpolicy="strict-origin-when-cross-origin"
            allow="autoplay; encrypted-media; picture-in-picture"
            allowfullscreen>
          </iframe>

          <button
            type="button"
            id="returnToEntertainmentBtn"
            class="primary-button youtube-return-btn">
            ${lang === "ar"
              ? "الرجوع إلى الترفيه"
              : "Back to Entertainment"}
          </button>

        </div>
      `;

      document
        .getElementById("returnToEntertainmentBtn")
        .addEventListener("click", closeEntertainmentPlayer);

      entertainmentMessage.classList.add("hidden");

      return;
    }

  });

});


/* ========================================
   CLOSE BUTTON
======================================== */

if (closePlayerBtn) {
  closePlayerBtn.addEventListener("click", closeEntertainmentPlayer);
}
