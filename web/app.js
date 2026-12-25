(() => {
  "use strict";

  const state = {
    samples: [],
    activeSampleId: "classic",
    uploadedFile: null,
    activeView: "animated",
    pickMode: null, // null | "start" | "end"
    manualStart: null, // [normX, normY]
    manualEnd: null,   // [normX, normY]
    lastResult: null,
    animFrameId: null,
    baseImageObj: null,
  };

  const els = {
    fileInput: document.getElementById("maze-file-input"),
    uploadZone: document.getElementById("upload-zone"),
    heroUploadBtn: document.getElementById("hero-upload-btn"),
    navUploadBtn: document.getElementById("nav-upload-btn"),
    footerUploadBtn: document.getElementById("footer-upload-btn"),
    sampleList: document.getElementById("sample-list"),
    pickStartBtn: document.getElementById("pick-start-btn"),
    pickEndBtn: document.getElementById("pick-end-btn"),
    resetNodesBtn: document.getElementById("reset-nodes-btn"),
    optCenter: document.getElementById("opt-center"),
    optCrop: document.getElementById("opt-crop"),
    optDiagonals: document.getElementById("opt-diagonals"),
    optInvert: document.getElementById("opt-invert"),
    stageTabs: Array.from(document.querySelectorAll(".stage-tab")),
    replayBtn: document.getElementById("replay-btn"),
    downloadBtn: document.getElementById("download-btn"),
    statusBanner: document.getElementById("status-banner"),
    canvas: document.getElementById("maze-canvas"),
    stageImage: document.getElementById("stage-image"),
    skeletonOverlay: document.getElementById("skeleton-overlay"),
    emptyState: document.getElementById("empty-state"),
    metricGrid: document.getElementById("metric-grid"),
    metricNodes: document.getElementById("metric-nodes"),
    metricPath: document.getElementById("metric-path"),
    metricTime: document.getElementById("metric-time"),
    matrixMeta: document.getElementById("matrix-meta"),
    matrixOutput: document.getElementById("matrix-output"),
    menuToggle: document.getElementById("menu-toggle"),
    mobileMenu: document.getElementById("mobile-menu"),
    legalModal: document.getElementById("legal-modal"),
    legalTitle: document.getElementById("legal-modal-title"),
    legalBody: document.getElementById("legal-modal-body"),
    legalCloseBtn: document.getElementById("legal-close-btn"),
  };

  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function showStatus(message, tone = "info") {
    if (!message) {
      els.statusBanner.classList.remove("is-visible", "is-error", "is-info");
      els.statusBanner.textContent = "";
      return;
    }
    els.statusBanner.textContent = message;
    els.statusBanner.classList.remove("is-error", "is-info");
    els.statusBanner.classList.add("is-visible", tone === "error" ? "is-error" : "is-info");
  }

  function setLoading(isLoading) {
    els.skeletonOverlay.classList.toggle("is-visible", isLoading);
    els.skeletonOverlay.setAttribute("aria-hidden", String(!isLoading));
    els.replayBtn.disabled = isLoading;
  }

  function stopAnimation() {
    if (state.animFrameId !== null) {
      cancelAnimationFrame(state.animFrameId);
      state.animFrameId = null;
    }
  }

  function setPickMode(mode) {
    state.pickMode = state.pickMode === mode ? null : mode;
    els.pickStartBtn.classList.toggle("is-active", state.pickMode === "start");
    els.pickEndBtn.classList.toggle("is-active", state.pickMode === "end");
    els.canvas.classList.toggle("is-picking", state.pickMode !== null);

    if (state.pickMode === "start") {
      setActiveView("animated");
      showStatus("Click anywhere inside the maze canvas to place the start pin.", "info");
    } else if (state.pickMode === "end") {
      setActiveView("animated");
      showStatus("Click anywhere inside the maze canvas to place the end pin.", "info");
    } else {
      showStatus("");
    }
  }

  function setActiveView(view) {
    state.activeView = view;
    els.stageTabs.forEach((tab) => {
      const isMatch = tab.dataset.view === view;
      tab.classList.toggle("is-active", isMatch);
      tab.setAttribute("aria-selected", String(isMatch));
    });

    if (!state.lastResult) return;

    if (view === "animated") {
      els.stageImage.classList.remove("is-visible");
      els.canvas.classList.remove("is-hidden");
      renderCanvasResult(state.lastResult, false);
    } else {
      stopAnimation();
      els.canvas.classList.add("is-hidden");
      els.stageImage.src = state.lastResult.images[view] || state.lastResult.images.solved;
      els.stageImage.classList.add("is-visible");
    }
  }

  function renderMatrixPatch(patch) {
    if (!patch || !Array.isArray(patch.matrix)) return;
    const [ox, oy] = patch.origin;
    els.matrixMeta.textContent = `origin (${ox}, ${oy}) · 0 wall · 1 walkable`;

    const lines = patch.matrix.map((row) =>
      row
        .map((v) =>
          v === 0
            ? '<span class="bit-wall">0</span>'
            : '<span class="bit-path">1</span>'
        )
        .join(" ")
    );
    els.matrixOutput.innerHTML = lines.join("\n");
  }

  function drawMarkers(ctx, w, h, startNorm, endNorm) {
    const sx = startNorm[0] * w;
    const sy = startNorm[1] * h;
    const ex = endNorm[0] * w;
    const ey = endNorm[1] * h;
    const r = Math.max(5, Math.min(w, h) * 0.018);

    // Start pin (emerald)
    ctx.beginPath();
    ctx.arc(sx, sy, r + 2, 0, Math.PI * 2);
    ctx.fillStyle = "#181818";
    ctx.fill();
    ctx.beginPath();
    ctx.arc(sx, sy, r, 0, Math.PI * 2);
    ctx.fillStyle = "#10B981";
    ctx.fill();

    // End pin (amber)
    ctx.beginPath();
    ctx.arc(ex, ey, r + 2, 0, Math.PI * 2);
    ctx.fillStyle = "#181818";
    ctx.fill();
    ctx.beginPath();
    ctx.arc(ex, ey, r, 0, Math.PI * 2);
    ctx.fillStyle = "#FBBF24";
    ctx.fill();
  }

  function drawPathPolyline(ctx, w, h, pathPts, count) {
    if (count < 2) return;
    const strokeW = Math.max(2.5, Math.min(w, h) * 0.012);

    ctx.lineJoin = "round";
    ctx.lineCap = "round";

    // Dark outline for high legibility
    ctx.beginPath();
    ctx.moveTo(pathPts[0][0] * w, pathPts[0][1] * h);
    for (let i = 1; i < count; i++) {
      ctx.lineTo(pathPts[i][0] * w, pathPts[i][1] * h);
    }
    ctx.strokeStyle = "rgba(15, 23, 18, 0.72)";
    ctx.lineWidth = strokeW + 2.5;
    ctx.stroke();

    // Emerald shortest path line
    ctx.strokeStyle = "#10B981";
    ctx.lineWidth = strokeW;
    ctx.stroke();
  }

  function renderCanvasResult(result, animate) {
    stopAnimation();
    const img = new Image();
    img.onload = () => {
      state.baseImageObj = img;
      const w = img.naturalWidth;
      const h = img.naturalHeight;
      els.canvas.width = w;
      els.canvas.height = h;
      const ctx = els.canvas.getContext("2d");

      const explorePts = result.animation.explore || [];
      const pathPts = result.animation.path || [];
      const shouldAnimate = animate && !prefersReducedMotion && (explorePts.length > 0 || pathPts.length > 0);

      if (!shouldAnimate) {
        ctx.drawImage(img, 0, 0, w, h);
        if (result.found && pathPts.length >= 2) {
          drawPathPolyline(ctx, w, h, pathPts, pathPts.length);
        }
        drawMarkers(ctx, w, h, result.start_norm, result.end_norm);
        return;
      }

      const exploreDuration = 780;
      const pathDuration = 480;
      const startTime = performance.now();
      const dotSize = Math.max(2, Math.round(Math.min(w, h) / 145));

      function easeOutCubic(t) {
        return 1 - Math.pow(1 - t, 3);
      }

      function frame(now) {
        const elapsed = now - startTime;
        ctx.drawImage(img, 0, 0, w, h);

        // Phase 1: Dijkstra exploration cloud
        const exploreProgress = Math.min(1, elapsed / exploreDuration);
        const exploreCount = Math.floor(easeOutCubic(exploreProgress) * explorePts.length);

        if (exploreCount > 0) {
          const fadeOut =
            elapsed > exploreDuration
              ? Math.max(0.14, 0.36 * (1 - Math.min(1, (elapsed - exploreDuration) / pathDuration)))
              : 0.36;
          ctx.fillStyle = `rgba(16, 185, 129, ${fadeOut.toFixed(3)})`;
          for (let i = 0; i < exploreCount; i++) {
            const pt = explorePts[i];
            ctx.fillRect(pt[0] * w - dotSize * 0.5, pt[1] * h - dotSize * 0.5, dotSize, dotSize);
          }
        }

        // Phase 2: Trace shortest path polyline
        if (elapsed >= exploreDuration && result.found && pathPts.length >= 2) {
          const pathProgress = Math.min(1, (elapsed - exploreDuration) / pathDuration);
          const pathCount = Math.max(2, Math.floor(easeOutCubic(pathProgress) * pathPts.length));
          drawPathPolyline(ctx, w, h, pathPts, pathCount);
        }

        drawMarkers(ctx, w, h, result.start_norm, result.end_norm);

        if (elapsed < exploreDuration + pathDuration) {
          state.animFrameId = requestAnimationFrame(frame);
        } else {
          state.animFrameId = null;
        }
      }

      state.animFrameId = requestAnimationFrame(frame);
    };
    img.src = result.images.original;
  }

  async function runSolve(animate = true) {
    setLoading(true);
    els.emptyState.classList.remove("is-visible");
    if (!state.pickMode) {
      showStatus("");
    }

    const formData = new FormData();
    if (state.uploadedFile) {
      formData.append("file", state.uploadedFile);
    } else if (state.activeSampleId) {
      formData.append("sample_id", state.activeSampleId);
    } else {
      setLoading(false);
      els.emptyState.classList.add("is-visible");
      return;
    }

    formData.append("center_path", String(els.optCenter.checked));
    formData.append("auto_crop", String(els.optCrop.checked));
    formData.append("allow_diagonals", String(els.optDiagonals.checked));
    formData.append("invert_colors", String(els.optInvert.checked));

    if (state.manualStart && state.manualEnd) {
      formData.append("start_x", String(state.manualStart[0]));
      formData.append("start_y", String(state.manualStart[1]));
      formData.append("end_x", String(state.manualEnd[0]));
      formData.append("end_y", String(state.manualEnd[1]));
    }

    try {
      const response = await fetch("/api/solve", {
        method: "POST",
        body: formData,
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Maze solver returned an unexpected error.");
      }

      state.lastResult = data;

      // Sync manual coordinates with resolved positions so single-point edits preserve the other pin
      if (!state.manualStart) {
        state.manualStart = null;
      }

      els.metricGrid.textContent = `${data.grid_size[0]} x ${data.grid_size[1]}`;
      els.metricNodes.textContent = data.metrics.nodes_explored.toLocaleString();
      els.metricPath.textContent = data.found ? `${data.metrics.path_length_px} px` : "No path";
      els.metricTime.textContent = `${data.metrics.solve_ms} ms`;

      els.downloadBtn.href = data.images.solved;
      els.downloadBtn.download = `solved_${(data.source_name || "maze").replace(/[^a-z0-9]+/gi, "_").toLowerCase()}.png`;

      renderMatrixPatch(data.grid_patch);

      if (!data.found) {
        showStatus(
          "No connected path found between start and end pins. Try setting custom pins or toggling Invert wall polarity.",
          "error"
        );
      } else if (!state.pickMode) {
        showStatus("");
      }

      if (state.activeView === "animated") {
        els.stageImage.classList.remove("is-visible");
        els.canvas.classList.remove("is-hidden");
        renderCanvasResult(data, animate);
      } else {
        setActiveView(state.activeView);
      }
    } catch (err) {
      showStatus(err.message || "Unable to process this image. Upload a clear PNG or JPG maze.", "error");
    } finally {
      setLoading(false);
    }
  }

  function renderSampleButtons() {
    els.sampleList.innerHTML = "";
    state.samples.forEach((sample) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "sample-btn";
      if (!state.uploadedFile && state.activeSampleId === sample.id) {
        btn.classList.add("is-active");
      }

      btn.innerHTML = `
        <img src="${sample.url}" alt="${sample.name}" class="sample-thumb" width="40" height="40" />
        <span class="sample-text">
          <span class="body-4">${sample.name}</span>
          <span class="caption-5 text-secondary">${sample.description}</span>
        </span>
      `;

      btn.addEventListener("click", () => {
        state.uploadedFile = null;
        state.activeSampleId = sample.id;
        state.manualStart = null;
        state.manualEnd = null;
        setPickMode(null);
        renderSampleButtons();
        runSolve(true);
      });

      els.sampleList.appendChild(btn);
    });
  }

  function handleSelectedFile(file) {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      showStatus("Upload failed. Choose a PNG, JPG, or WEBP maze image.", "error");
      return;
    }
    if (file.size > 12 * 1024 * 1024) {
      showStatus("Upload failed. The file is over 12 MB.", "error");
      return;
    }

    state.uploadedFile = file;
    state.manualStart = null;
    state.manualEnd = null;
    setPickMode(null);
    renderSampleButtons();
    document.getElementById("studio").scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth" });
    runSolve(true);
  }

  function setupInteractions() {
    const triggerFilePicker = () => els.fileInput.click();
    els.heroUploadBtn.addEventListener("click", triggerFilePicker);
    els.navUploadBtn.addEventListener("click", triggerFilePicker);
    els.footerUploadBtn.addEventListener("click", triggerFilePicker);

    els.fileInput.addEventListener("change", (e) => {
      const file = e.target.files && e.target.files[0];
      handleSelectedFile(file);
      els.fileInput.value = "";
    });

    ["dragenter", "dragover"].forEach((ev) => {
      els.uploadZone.addEventListener(ev, (e) => {
        e.preventDefault();
        els.uploadZone.classList.add("is-dragover");
      });
    });

    ["dragleave", "drop"].forEach((ev) => {
      els.uploadZone.addEventListener(ev, (e) => {
        e.preventDefault();
        els.uploadZone.classList.remove("is-dragover");
      });
    });

    els.uploadZone.addEventListener("drop", (e) => {
      const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      handleSelectedFile(file);
    });

    els.stageTabs.forEach((tab) => {
      tab.addEventListener("click", () => setActiveView(tab.dataset.view));
    });

    els.replayBtn.addEventListener("click", () => {
      if (!state.lastResult) return;
      setActiveView("animated");
      renderCanvasResult(state.lastResult, true);
    });

    els.pickStartBtn.addEventListener("click", () => setPickMode("start"));
    els.pickEndBtn.addEventListener("click", () => setPickMode("end"));
    els.resetNodesBtn.addEventListener("click", () => {
      state.manualStart = null;
      state.manualEnd = null;
      setPickMode(null);
      runSolve(true);
    });

    els.canvas.addEventListener("click", (e) => {
      if (!state.pickMode || !state.lastResult) return;
      const rect = els.canvas.getBoundingClientRect();
      const normX = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const normY = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));

      if (!state.manualStart) state.manualStart = state.lastResult.start_norm.slice();
      if (!state.manualEnd) state.manualEnd = state.lastResult.end_norm.slice();

      if (state.pickMode === "start") {
        state.manualStart = [normX, normY];
      } else {
        state.manualEnd = [normX, normY];
      }

      setPickMode(null);
      runSolve(true);
    });

    [els.optCenter, els.optCrop, els.optDiagonals, els.optInvert].forEach((input) => {
      input.addEventListener("change", () => runSolve(true));
    });
  }

  function setupMobileMenu() {
    const closeMenu = () => {
      els.menuToggle.setAttribute("aria-expanded", "false");
      els.mobileMenu.classList.remove("is-open");
      els.mobileMenu.setAttribute("aria-hidden", "true");
    };

    els.menuToggle.addEventListener("click", () => {
      const isOpen = els.menuToggle.getAttribute("aria-expanded") === "true";
      els.menuToggle.setAttribute("aria-expanded", String(!isOpen));
      els.mobileMenu.classList.toggle("is-open", !isOpen);
      els.mobileMenu.setAttribute("aria-hidden", String(isOpen));
    });

    els.mobileMenu.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", closeMenu);
    });

    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeMenu();
        closeLegalModal();
      }
    });
  }

  function setupFaqAccordion() {
    document.querySelectorAll(".faq-item").forEach((item) => {
      const trigger = item.querySelector(".faq-trigger");
      trigger.addEventListener("click", () => {
        const isOpen = item.classList.toggle("is-open");
        trigger.setAttribute("aria-expanded", String(isOpen));
      });
    });
  }

  function closeLegalModal() {
    els.legalModal.classList.remove("is-open");
    els.legalModal.setAttribute("aria-hidden", "true");
  }

  function setupLegalModal() {
    const legalContent = {
      privacy: {
        title: "Privacy policy",
        body: "Gridpath processes uploaded maze images strictly inside your local Python FastAPI process in memory. Images are never persisted to disk, logged, or transmitted to third party services.",
      },
      terms: {
        title: "Terms of use",
        body: "Gridpath is provided as an educational computer vision and pathfinding project. You retain full ownership of every maze image you load and every solved overlay you export.",
      },
    };

    document.querySelectorAll("[data-legal]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const info = legalContent[btn.dataset.legal];
        if (!info) return;
        els.legalTitle.textContent = info.title;
        els.legalBody.textContent = info.body;
        els.legalModal.classList.add("is-open");
        els.legalModal.setAttribute("aria-hidden", "false");
        els.legalCloseBtn.focus();
      });
    });

    els.legalCloseBtn.addEventListener("click", closeLegalModal);
    els.legalModal.addEventListener("click", (e) => {
      if (e.target === els.legalModal) closeLegalModal();
    });
  }

  function setupScrollReveals() {
    const sections = document.querySelectorAll(".reveal");
    if (prefersReducedMotion || !("IntersectionObserver" in window)) {
      sections.forEach((sec) => sec.classList.add("is-visible"));
      return;
    }

    const observer = new IntersectionObserver(
      (entries, obs) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.14 }
    );

    sections.forEach((sec) => observer.observe(sec));
  }

  function setupTaglineReveal() {
    const container = document.getElementById("tagline-words");
    if (!container) return;

    const words = container.textContent.trim().split(/\s+/);
    container.innerHTML = words
      .map((word) => `<span class="reveal-word">${word}</span>`)
      .join(" ");

    const wordEls = Array.from(container.querySelectorAll(".reveal-word"));
    if (prefersReducedMotion) {
      wordEls.forEach((el) => el.classList.add("is-lit"));
      return;
    }

    // Throttled through requestAnimationFrame so words light up sequentially as the section scrolls across the trigger zone
    let ticking = false;
    function updateWords() {
      ticking = false;
      const rect = container.getBoundingClientRect();
      const vh = window.innerHeight || 800;
      const startY = vh * 0.86;
      const endY = vh * 0.34;
      const progress = Math.max(0, Math.min(1, (startY - rect.top) / (startY - endY + rect.height * 0.35)));
      const litCount = Math.round(progress * wordEls.length);

      wordEls.forEach((el, idx) => {
        el.classList.toggle("is-lit", idx < litCount);
      });
    }

    window.addEventListener(
      "scroll",
      () => {
        if (!ticking) {
          ticking = true;
          requestAnimationFrame(updateWords);
        }
      },
      { passive: true }
    );

    updateWords();
  }

  function setupActiveNavHighlight() {
    const links = Array.from(document.querySelectorAll(".nav-link"));
    const targets = links
      .map((link) => {
        const id = link.getAttribute("href").slice(1);
        return { link, el: document.getElementById(id) };
      })
      .filter((item) => item.el);

    if (!("IntersectionObserver" in window)) return;

    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            links.forEach((l) => l.removeAttribute("aria-current"));
            const match = targets.find((t) => t.el === entry.target);
            if (match) match.link.setAttribute("aria-current", "page");
          }
        });
      },
      { rootMargin: "-35% 0px -55% 0px" }
    );

    targets.forEach((t) => obs.observe(t.el));
  }

  async function init() {
    setupInteractions();
    setupMobileMenu();
    setupFaqAccordion();
    setupLegalModal();
    setupScrollReveals();
    setupTaglineReveal();
    setupActiveNavHighlight();

    try {
      const res = await fetch("/api/samples");
      const data = await res.json();
      state.samples = data.samples || [];
      renderSampleButtons();
      await runSolve(true);
    } catch {
      els.emptyState.classList.add("is-visible");
      showStatus("Unable to load demo mazes. Confirm the local FastAPI server is running.", "error");
    }
  }

  init();
})();
