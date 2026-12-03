/* The film clock: one number (seconds) draws every frame.
 *
 * The page owns the clock. An SVG holds no animation of its own: film.js shows,
 * hides and moves its elements from the cue attributes of docs/src/ART.md.
 * Every frame is a pure function of t, so seeking, autoplay, the voice and the
 * offline render (index.html?render=1 -> window.film.renderAt) all agree.
 */
const STAGE_W = 1920, STAGE_H = 1080;
const ENTRY = 0.5;          // seconds an entry takes
const SCENE_FADE = 0.35;    // crossfade between scenes

const state = {
  timeline: null,
  scenes: [],              // { id, title, start, end, el, sentences, slots, items[] }
  t: 0,
  playing: false,
  audio: null,
  render: new URLSearchParams(location.search).has("render"),
  lastCaption: null,
  raf: 0,
};

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smootherstep = (x) => { x = clamp(x); return x * x * x * (x * (x * 6 - 15) + 10); };

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("cannot load " + src));
    img.src = src;
  });
}

async function loadSvg(sceneId) {
  const res = await fetch(`art/${sceneId}.svg`);
  if (!res.ok) throw new Error(`art/${sceneId}.svg: HTTP ${res.status}`);
  const text = await res.text();
  const doc = new DOMParser().parseFromString(text, "image/svg+xml");
  const svg = document.importNode(doc.documentElement, true);
  svg.setAttribute("width", STAGE_W);
  svg.setAttribute("height", STAGE_H);
  svg.setAttribute("viewBox", `0 0 ${STAGE_W} ${STAGE_H}`);
  svg.classList.add("scene-svg");
  return svg;
}

function collectItems(scene) {
  // One item per element that carries a cue, with its enter/exit times resolved.
  const cues = scene.sentences.map((s) => s.start);
  const slots = scene.slots;
  const items = [];
  const soundEls = new Map();
  scene.el.querySelectorAll("[data-sound]").forEach((el) => {
    const id = el.getAttribute("data-sound");
    if (!soundEls.has(id)) soundEls.set(id, []);
    soundEls.get(id).push(el);
  });
  const hits = new Map();
  soundEls.forEach((els, id) => {
    let n = 0;
    els.forEach((el) => { n = Math.max(n, (parseInt(el.getAttribute("data-n"), 10) || 0) + 1); });
    hits.set(id, n);
  });

  scene.el.querySelectorAll("[data-cue],[data-until],[data-sound]").forEach((el) => {
    const item = { el, fx: el.getAttribute("data-fx") || "fade", enter: 0, until: null, pass: null };
    const cue = el.getAttribute("data-cue");
    const until = el.getAttribute("data-until");
    const sound = el.getAttribute("data-sound");
    if (cue !== null) item.enter = cues[parseInt(cue, 10)] ?? scene.start;
    if (until !== null) item.until = cues[parseInt(until, 10)] ?? scene.end;
    if (sound) {
      const slot = slots.find((s) => s.sound === sound);
      if (slot) {
        const n = parseInt(el.getAttribute("data-n"), 10) || 0;
        const count = hits.get(sound) || 1;
        item.enter = slot.start + (count > 1 ? (n * slot.room) / count : 0);
        if (item.fx === "pass") item.pass = [slot.start, slot.start + slot.room];
        if (item.until === null && item.fx !== "pass") item.until = scene.end;
      }
    }
    if (item.fx === "draw") {
      try { item.length = el.getTotalLength ? el.getTotalLength() : 1000; } catch { item.length = 1000; }
      el.style.strokeDasharray = String(item.length);
    }
    if (item.fx === "pop") {
      try {
        const b = el.getBBox();
        el.style.transformOrigin = `${b.x + b.width / 2}px ${b.y + b.height / 2}px`;
      } catch { el.style.transformOrigin = "center"; }
    }
    items.push(item);
  });
  return items;
}

function applyItem(item, t) {
  const { el } = item;
  let opacity = 1, transform = "";
  if (t < item.enter) {
    el.style.display = "none";
    return;
  }
  el.style.display = "";
  if (item.until !== null && t >= item.until) {
    el.style.display = "none";
    return;
  }
  if (item.pass) {
    const [a, b] = item.pass;
    const p = clamp((t - a) / Math.max(b - a, 0.001));
    transform = `translateX(${(-2200 + 4400 * smootherstep(p)).toFixed(1)}px)`;
    el.style.transform = transform;
    el.style.opacity = "1";
    return;
  }
  const p = smootherstep((t - item.enter) / ENTRY);
  switch (item.fx) {
    case "fade": opacity = p; break;
    case "rise": opacity = p; transform = `translateY(${(40 * (1 - p)).toFixed(1)}px)`; break;
    case "pop": opacity = p; transform = `scale(${(0.8 + 0.2 * p).toFixed(3)})`; break;
    case "draw": opacity = 1; el.style.strokeDashoffset = String(item.length * (1 - p)); break;
    case "slide-left": opacity = p; transform = `translateX(${(-120 * (1 - p)).toFixed(1)}px)`; break;
    case "slide-right": opacity = p; transform = `translateX(${(120 * (1 - p)).toFixed(1)}px)`; break;
    default: opacity = p;
  }
  el.style.opacity = opacity.toFixed(3);
  if (transform) el.style.transform = transform;
}

function sceneOpacity(scene, t) {
  const fadeIn = clamp((t - (scene.start - SCENE_FADE)) / SCENE_FADE);
  const fadeOut = scene.end === null ? 1 : clamp((scene.end + SCENE_FADE - t) / SCENE_FADE);
  return Math.min(fadeIn, fadeOut);
}

function captionAt(t) {
  // The sentence being spoken: the last one that started, until its end.
  for (let i = state.scenes.length - 1; i >= 0; i--) {
    const scene = state.scenes[i];
    const sentences = scene.sentences;
    for (let j = sentences.length - 1; j >= 0; j--) {
      const s = sentences[j];
      if (t >= s.start && t <= s.end) return s.say;
      if (t >= s.start) break;
    }
  }
  return "";
}

function render(t) {
  state.t = t;
  for (const scene of state.scenes) {
    const o = sceneOpacity(scene, t);
    scene.el.style.opacity = o.toFixed(3);
    scene.el.style.visibility = o > 0.001 ? "visible" : "hidden";
    if (o > 0.001) {
      for (const item of scene.items) applyItem(item, t);
    }
    const active = t >= scene.start && (scene.end === null || t < scene.end);
    if (active) {
      document.getElementById("scene-title").textContent = scene.title;
    }
  }
  const cap = captionAt(t);
  const capEl = document.getElementById("caption");
  if (cap !== state.lastCaption) {
    state.lastCaption = cap;
    capEl.textContent = cap;
  }
  capEl.style.opacity = cap ? "1" : "0";
  const fill = document.getElementById("progress-fill");
  if (fill) fill.style.width = `${(100 * clamp(t / state.timeline.duration)).toFixed(2)}%`;
  const clock = document.getElementById("clock");
  if (clock) clock.textContent = fmt(t) + " / " + fmt(state.timeline.duration);
}

const fmt = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;

function tick() {
  if (!state.playing) return;
  const a = state.audio;
  if (a && !a.paused && a.readyState >= 2) state.t = a.currentTime;
  else state.t = Math.min(state.t + 1 / 60, state.timeline.duration);
  render(state.t);
  if (state.t >= state.timeline.duration) { pause(); return; }
  state.raf = requestAnimationFrame(tick);
}

function play() {
  if (state.playing) return;
  if (state.t >= state.timeline.duration - 0.05) state.t = 0;
  state.playing = true;
  document.body.classList.add("playing");
  const a = state.audio;
  if (a) {
    a.currentTime = state.t;
    const p = a.play();
    if (p && p.catch) p.catch(() => {});
  }
  state.raf = requestAnimationFrame(tick);
}

function pause() {
  state.playing = false;
  document.body.classList.remove("playing");
  cancelAnimationFrame(state.raf);
  if (state.audio) state.audio.pause();
}

function seek(t) {
  state.t = clamp(t, 0, state.timeline.duration);
  if (state.audio) state.audio.currentTime = state.t;
  render(state.t);
}

function wireControls() {
  document.getElementById("play").addEventListener("click", () => {
    if (!state.playing) { play(); return; }
    const a = state.audio;
    if (a && a.paused) {
      // The picture is running without sound (autoplay was blocked): this click
      // is the gesture that starts the voice, so do not pause the film.
      a.currentTime = state.t;
      const p = a.play();
      if (p && p.catch) p.catch(() => {});
      return;
    }
    pause();
  });
  const bar = document.getElementById("progress");
  bar.addEventListener("click", (event) => {
    const r = bar.getBoundingClientRect();
    seek(((event.clientX - r.left) / r.width) * state.timeline.duration);
  });
  document.addEventListener("keydown", (event) => {
    if (event.code === "Space") { event.preventDefault(); if (state.playing) pause(); else play(); }
    if (event.code === "ArrowRight") seek(state.t + 5);
    if (event.code === "ArrowLeft") seek(state.t - 5);
  });
  if (!state.render) {
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting) && !document.body.classList.contains("started")) {
        document.body.classList.add("started");
        if (!matchMedia("(prefers-reduced-motion: reduce)").matches) play();
      }
    }, { threshold: 0.4 });
    io.observe(document.getElementById("stage"));
  }
}

function buildTranscript() {
  const details = document.getElementById("transcript");
  for (const scene of state.scenes) {
    const h = document.createElement("h3");
    h.textContent = `${fmt(scene.start)}  ${scene.title}`;
    details.appendChild(h);
    const ol = document.createElement("ol");
    for (const s of scene.sentences) {
      const li = document.createElement("li");
      li.textContent = s.say;
      ol.appendChild(li);
    }
    details.appendChild(ol);
  }
}

async function init() {
  const timeline = await fetch("src/timeline.json").then((r) => {
    if (!r.ok) throw new Error("src/timeline.json: HTTP " + r.status);
    return r.json();
  });
  state.timeline = timeline;

  const stage = document.getElementById("stage");
  for (const scene of timeline.scenes) {
    const svg = await loadSvg(scene.id);
    const wrapper = document.createElement("div");
    wrapper.className = "scene";
    wrapper.appendChild(svg);
    stage.appendChild(wrapper);
    const entry = {
      id: scene.id, title: scene.title, start: scene.start, end: scene.end ?? null,
      el: wrapper, sentences: scene.sentences,
      slots: timeline.slots.filter((s) => s.scene === scene.id),
      items: [],
    };
    entry.items = collectItems({ ...entry, el: svg });
    state.scenes.push(entry);
  }

  // The voice is in the DOM at load, so it downloads before anyone presses play.
  const audio = document.getElementById("voice");
  if (audio) {
    audio.src = "film.m4a";
    state.audio = audio;
  }

  buildTranscript();
  wireControls();
  render(0);
  document.body.classList.add("ready");

  if (state.render) {
    window.film = { duration: timeline.duration, renderAt: (t) => render(t) };
  } else {
    document.getElementById("play").disabled = false;
  }
}

init().catch((error) => {
  document.body.classList.add("failed");
  const p = document.getElementById("error");
  if (p) p.textContent = String(error && error.message ? error.message : error);
  console.error(error);
});
