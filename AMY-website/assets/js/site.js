// AMY marketing site: small progressive enhancements. The page works without JS.
(() => {
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Footer year
  const year = document.getElementById("year");
  if (year) year.textContent = String(new Date().getFullYear());

  // Mobile menu
  const toggle = document.querySelector(".nav-toggle");
  const menu = document.getElementById("mobile-menu");
  if (toggle && menu) {
    const set = (open) => {
      menu.hidden = !open;
      toggle.setAttribute("aria-expanded", String(open));
    };
    toggle.addEventListener("click", () => set(menu.hidden));
    menu.addEventListener("click", (e) => { if (e.target.closest("a")) set(false); });
  }

  // Missing media → keep the pixel placeholders visible
  document.querySelectorAll(".shot img").forEach((img) => {
    const hide = () => { img.style.display = "none"; };
    if (img.complete && img.naturalWidth === 0) hide();
    img.addEventListener("error", hide);
  });
  const heroVideo = document.querySelector(".hero-video");
  if (heroVideo) {
    const sources = heroVideo.querySelectorAll("source");
    const last = sources[sources.length - 1];
    if (last) last.addEventListener("error", () => heroVideo.classList.add("missing"));
    if (reduced) heroVideo.removeAttribute("autoplay"), heroVideo.pause();
  }
  const demo = document.querySelector(".demo");
  if (demo) {
    // Check that the demo video exists before showing the player.
    fetch("/assets/video/demo.mp4", { method: "HEAD" })
      .then((r) => { if (!r.ok) demo.classList.add("missing"); })
      .catch(() => demo.classList.add("missing"));
  }

  // Typed command lines in the hero terminal
  const typed = document.querySelector(".typed");
  if (typed) {
    let lines = [];
    try { lines = JSON.parse(typed.dataset.lines || "[]"); } catch { lines = []; }
    if (reduced || !lines.length) {
      typed.textContent = lines[0] || "";
    } else {
      let li = 0, ci = 0, deleting = false;
      const tick = () => {
        const line = lines[li];
        ci += deleting ? -1 : 1;
        typed.textContent = line.slice(0, ci);
        let wait = deleting ? 25 : 55;
        if (!deleting && ci === line.length) { deleting = true; wait = 1800; }
        else if (deleting && ci === 0) { deleting = false; li = (li + 1) % lines.length; wait = 400; }
        setTimeout(tick, wait);
      };
      tick();
    }
  }

  // Reveal sections on scroll
  const items = document.querySelectorAll(".section, .strip, .cta, .card");
  if ("IntersectionObserver" in window && !reduced) {
    items.forEach((el) => el.classList.add("reveal"));
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } });
    }, { threshold: 0.12 });
    items.forEach((el) => io.observe(el));
  }

  // Hero background: drifting pixel stars over an isometric grid floor
  const canvas = document.querySelector(".hero-pixels");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const colors = ["#22d3ee", "#38bdf8", "#a78bfa", "#4ade80", "#e2e8f0"];
  let w = 0, h = 0, stars = [];
  const resize = () => {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = canvas.clientWidth; h = canvas.clientHeight;
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const n = Math.round((w * h) / 9000);
    stars = Array.from({ length: n }, () => ({
      x: Math.random() * w, y: Math.random() * h * 0.7,
      s: Math.random() < 0.85 ? 2 : 3,
      v: 0.05 + Math.random() * 0.2,
      c: colors[(Math.random() * colors.length) | 0],
      p: Math.random() * Math.PI * 2,
    }));
  };
  const grid = (t) => {
    const horizon = h * 0.62;
    ctx.strokeStyle = "rgba(56,189,248,0.14)";
    ctx.lineWidth = 1;
    // receding horizontal lines
    for (let i = 0; i < 16; i++) {
      const k = ((i + (t / 1600) % 1) / 16) ** 2;
      const y = horizon + k * (h - horizon);
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
    }
    // converging vertical lines
    for (let i = -20; i <= 20; i++) {
      ctx.beginPath();
      ctx.moveTo(w / 2 + i * 14, horizon);
      ctx.lineTo(w / 2 + i * w * 0.09, h);
      ctx.stroke();
    }
  };
  const draw = (t) => {
    ctx.clearRect(0, 0, w, h);
    grid(reduced ? 0 : t);
    for (const st of stars) {
      if (!reduced) { st.y -= st.v; if (st.y < 0) { st.y = h * 0.7; st.x = Math.random() * w; } }
      ctx.globalAlpha = 0.35 + 0.45 * Math.abs(Math.sin(t / 900 + st.p));
      ctx.fillStyle = st.c;
      ctx.fillRect(Math.round(st.x), Math.round(st.y), st.s, st.s);
    }
    ctx.globalAlpha = 1;
    if (!reduced) requestAnimationFrame(draw);
  };
  resize();
  window.addEventListener("resize", resize);
  requestAnimationFrame(draw);
})();
