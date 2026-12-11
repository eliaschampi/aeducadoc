(() => {
  'use strict';

  const root = document.documentElement;
  const countFmt = new Intl.NumberFormat('es-PE');

  /* 1. Theme toggle */
  const themeBtn = document.getElementById('theme-toggle');
  const themeLabel = document.getElementById('theme-label');

  function applyTheme(theme) {
    if (theme === 'dark') {
      root.setAttribute('data-theme', 'dark');
    } else {
      root.removeAttribute('data-theme');
    }
    if (themeBtn && themeLabel) {
      const isDark = theme === 'dark';
      themeBtn.setAttribute('aria-pressed', String(isDark));
      themeLabel.textContent = isDark ? 'Modo claro' : 'Modo oscuro';
    }
  }

  try {
    const saved = localStorage.getItem('aeducadoc-theme');
    if (saved === 'dark' || saved === 'light') {
      applyTheme(saved);
    } else {
      applyTheme('light');
    }
  } catch {
    applyTheme('light');
  }

  if (themeBtn) {
    themeBtn.addEventListener('click', () => {
      const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      applyTheme(next);
      try {
        localStorage.setItem('aeducadoc-theme', next);
      } catch {
        // Ignore private browsing storage limits
      }
    });
  }

  /* 2. Print button */
  const printBtn = document.getElementById('print-report');
  if (printBtn) {
    printBtn.addEventListener('click', () => window.print());
  }

  /* 3. Lightbox native <dialog> */
  const lightbox = document.getElementById('lightbox');
  const lbImg = document.getElementById('lb-img');
  const lbTitle = document.getElementById('lb-title');
  const lbCaption = document.getElementById('lb-caption');
  const lbLink = document.getElementById('lb-link');
  const lbCounter = document.getElementById('lb-counter');
  const lbPrev = document.getElementById('lb-prev');
  const lbNext = document.getElementById('lb-next');
  const lbClose = document.getElementById('lb-close');

  const gallery = [];
  let galleryIdx = 0;
  let lastTrigger = null;

  function collectGallery() {
    gallery.length = 0;
    const seen = new Set();
    document.querySelectorAll('[data-gallery-item]').forEach((el) => {
      const src = el.dataset.src;
      if (!src || seen.has(src)) return;
      seen.add(src);
      gallery.push({
        src,
        title: el.dataset.title || '',
        caption: el.dataset.caption || '',
        url: el.dataset.url || 'https://carrioneduca.edu.pe/',
        route: el.dataset.route || '/',
      });
    });
  }

  function renderLightbox(index) {
    if (!gallery.length) return;
    galleryIdx = (index + gallery.length) % gallery.length;
    const item = gallery[galleryIdx];
    lbImg.src = item.src;
    lbImg.alt = item.title;
    lbTitle.textContent = item.title;
    lbCaption.textContent = item.caption;
    lbLink.href = item.url;
    lbLink.querySelector('span').textContent = `carrioneduca.edu.pe${item.route}`;
    lbCounter.textContent = `${galleryIdx + 1} / ${gallery.length}`;
  }

  function openLightbox(itemData, triggerEl) {
    if (!lightbox || typeof lightbox.showModal !== 'function') return;
    lastTrigger = triggerEl || document.activeElement;
    collectGallery();
    let idx = gallery.findIndex((g) => g.src === itemData.src);
    if (idx === -1) {
      gallery.unshift(itemData);
      idx = 0;
    }
    renderLightbox(idx);
    lightbox.showModal();
  }

  if (lightbox) {
    lbClose?.addEventListener('click', () => lightbox.close());
    lbPrev?.addEventListener('click', () => renderLightbox(galleryIdx - 1));
    lbNext?.addEventListener('click', () => renderLightbox(galleryIdx + 1));

    lightbox.addEventListener('click', (e) => {
      if (e.target === lightbox) lightbox.close();
    });

    lightbox.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowLeft') {
        e.preventDefault();
        renderLightbox(galleryIdx - 1);
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        renderLightbox(galleryIdx + 1);
      }
    });

    lightbox.addEventListener('close', () => {
      if (lastTrigger && typeof lastTrigger.focus === 'function') {
        lastTrigger.focus();
      }
    });
  }

  document.addEventListener('click', (e) => {
    const trigger = e.target.closest('[data-open-lightbox]');
    if (!trigger) return;
    openLightbox(
      {
        src: trigger.dataset.src,
        title: trigger.dataset.title || '',
        caption: trigger.dataset.caption || '',
        url: trigger.dataset.url || 'https://carrioneduca.edu.pe/',
        route: trigger.dataset.route || '/',
      },
      trigger,
    );
  });

  /* 4. Reusable Frame Switcher (Hero Showcase + Control de avance + Daily Ops thumbs) */
  function bindFrameSwitcher(containerSelector) {
    document.querySelectorAll(containerSelector).forEach((rootEl) => {
      const triggers = [...rootEl.querySelectorAll('[data-frame-tab]')];
      const img = rootEl.querySelector('[data-frame-img]');
      const triggerBtn = rootEl.querySelector('[data-frame-lightbox]');
      const urlText = rootEl.querySelector('[data-frame-url-text]');
      const openLink = rootEl.querySelector('[data-frame-open]');
      const titleEl = rootEl.querySelector('[data-frame-title]');
      const captionEl = rootEl.querySelector('[data-frame-caption]');

      if (!triggers.length || !img) return;

      function activate(btn) {
        for (const t of triggers) {
          const active = t === btn;
          if (t.hasAttribute('aria-selected')) t.setAttribute('aria-selected', String(active));
          if (t.hasAttribute('aria-pressed')) t.setAttribute('aria-pressed', String(active));
        }
        const { src, title, caption, url, route } = btn.dataset;
        img.src = src;
        img.alt = title;
        if (urlText) urlText.textContent = `carrioneduca.edu.pe${route}`;
        if (openLink) openLink.href = url;
        if (titleEl) titleEl.textContent = title;
        if (captionEl) captionEl.textContent = caption;
        if (triggerBtn) {
          triggerBtn.dataset.src = src;
          triggerBtn.dataset.title = title;
          triggerBtn.dataset.caption = caption;
          triggerBtn.dataset.url = url;
          triggerBtn.dataset.route = route;
        }
      }

      for (const btn of triggers) {
        btn.addEventListener('click', () => activate(btn));
      }
    });
  }

  bindFrameSwitcher('[data-frame-switcher]');

  /* 5. Milestone chart point jump */
  const milestoneDetails = document.getElementById('detalle-hitos');
  const milestonePointBtns = [...document.querySelectorAll('[data-milestone-jump]')];

  function focusMilestone(targetId, activeBtn) {
    if (milestoneDetails) milestoneDetails.open = true;
    document.querySelectorAll('.milestone-row.is-focused').forEach((el) => el.classList.remove('is-focused'));
    milestonePointBtns.forEach((b) => b.setAttribute('aria-pressed', String(b === activeBtn)));
    const row = document.getElementById(targetId);
    if (row) {
      row.classList.add('is-focused');
      row.scrollIntoView({ behavior: 'smooth', block: 'center' });
      row.focus({ preventScroll: true });
    }
  }

  for (const btn of milestonePointBtns) {
    btn.addEventListener('click', () => focusMilestone(btn.dataset.milestoneJump, btn));
  }

  /* 6. Control de avance interactive rule simulator */
  const simRange = document.getElementById('sim-minutes');
  const simMinutesOut = document.getElementById('sim-minutes-out');
  const simDeclare = document.getElementById('sim-declare');
  const simFill = document.getElementById('sim-fill-b');
  const simStatus = document.getElementById('sim-status-b');
  const simBadge = document.getElementById('sim-badge-b');
  const simCourseOut = document.getElementById('sim-course-out');

  function updateSimulator() {
    if (!simRange || !simDeclare || !simFill || !simStatus) return;
    const planned = 240;
    const mins = Number(simRange.value);
    const pct = Math.round((mins / planned) * 100);
    const reachedThreshold = mins >= 216; // Exact 90% domain rule
    const declared = simDeclare.checked;
    const concluded = reachedThreshold || declared;

    simFill.style.width = `${Math.min(100, pct)}%`;
    simFill.classList.toggle('is-done', concluded);

    if (simMinutesOut) {
      const diff = mins - planned;
      const diffText = diff === 0 ? '0 min' : diff > 0 ? `+${diff} min` : `${diff} min`;
      simMinutesOut.textContent = `${mins} de ${planned} min (${pct} % · diferencia ${diffText})`;
    }

    if (reachedThreshold) {
      simStatus.textContent = 'Concluido automáticamente (≥ 90 % de horas dictadas)';
      simBadge.textContent = 'Concluido · ≥ 90 %';
      simBadge.className = 'badge badge-success';
    } else if (declared) {
      simStatus.textContent = 'Concluido por declaración autorizada de Coordinación (se conservan las horas reales)';
      simBadge.textContent = 'Concluido · Coordinación';
      simBadge.className = 'badge badge-success';
    } else {
      const missing = 216 - mins;
      simStatus.textContent = `En curso · faltan ${missing} min para el cierre automático del 90 %`;
      simBadge.textContent = 'En curso';
      simBadge.className = 'badge badge-brand';
    }

    if (simCourseOut) {
      // Suppose the course has 2 topics of 4h each; topic 1 already done in 5° B
      const coursePct = concluded ? 100 : 50;
      simCourseOut.textContent = concluded
        ? `Avance ponderado del curso en 5.º B: ${coursePct} % (2 de 2 temas concluidos · se auditan los ${mins} min reales dictados).`
        : `Avance ponderado del curso en 5.º B: ${coursePct} % (1 de 2 temas concluidos · el tema actual no suma al % final hasta concluir).`;
    }
  }

  simRange?.addEventListener('input', updateSimulator);
  simDeclare?.addEventListener('change', updateSimulator);
  updateSimulator();

  /* 7. Tab Panels (Section 03 Operational Areas & Section 04 Crisis Simulator) */
  function bindTabGroup(groupSelector) {
    document.querySelectorAll(groupSelector).forEach((group) => {
      const tabs = [...group.querySelectorAll(':scope > [role="tablist"] [role="tab"], :scope > .showcase-bar > [role="tablist"] [role="tab"]')];
      const panels = [...group.querySelectorAll(':scope > [role="tabpanel"]')];

      function selectTab(tab) {
        const targetId = tab.getAttribute('aria-controls');
        for (const t of tabs) {
          const active = t === tab;
          t.setAttribute('aria-selected', String(active));
          t.tabIndex = active ? 0 : -1;
        }
        for (const p of panels) {
          p.hidden = p.id !== targetId;
        }
      }

      tabs.forEach((tab, i) => {
        tab.addEventListener('click', () => selectTab(tab));
        tab.addEventListener('keydown', (e) => {
          if (e.key === 'ArrowRight') {
            e.preventDefault();
            const next = tabs[(i + 1) % tabs.length];
            selectTab(next);
            next.focus();
          } else if (e.key === 'ArrowLeft') {
            e.preventDefault();
            const prev = tabs[(i - 1 + tabs.length) % tabs.length];
            selectTab(prev);
            prev.focus();
          }
        });
      });
    });
  }

  bindTabGroup('[data-tab-group]');

  /* 8. Section 06 Commit Explorer */
  const filterForm = document.getElementById('commit-filters');
  const rangeSelect = document.getElementById('commit-range');
  const moduleSelect = document.getElementById('commit-module');
  const kindSelect = document.getElementById('commit-kind');
  const searchInput = document.getElementById('commit-search');
  const resultCount = document.getElementById('result-count');
  const emptyResults = document.getElementById('empty-results');
  const loadMoreBtn = document.getElementById('load-more-commits');
  const showAllBtn = document.getElementById('show-all-commits');

  function normalize(str) {
    return (str || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  }

  const commitRows = [...document.querySelectorAll('#commit-list > li')].map((el) => ({
    el,
    scope: (el.dataset.scope || '').split(' '),
    mod: el.dataset.module || '',
    kind: el.dataset.kind || '',
    text: normalize(`${el.textContent} ${el.dataset.sha || ''} ${el.dataset.search || ''}`),
  }));

  let pageLimit = 25;

  function renderCommits() {
    if (!commitRows.length || !rangeSelect) return;
    const words = normalize(searchInput?.value || '').split(/\s+/).filter(Boolean);
    const matching = [];

    for (const row of commitRows) {
      const okRange = rangeSelect.value === 'main' || row.scope.includes(rangeSelect.value);
      const okMod = !moduleSelect || moduleSelect.value === 'todo' || row.mod === moduleSelect.value;
      const okKind = !kindSelect || kindSelect.value === 'todo' || row.kind === kindSelect.value;
      const okSearch = words.every((w) => row.text.includes(w));
      if (okRange && okMod && okKind && okSearch) {
        matching.push(row);
      } else {
        row.el.hidden = true;
      }
    }

    matching.forEach((row, idx) => {
      row.el.hidden = idx >= pageLimit;
    });

    const shown = Math.min(matching.length, pageLimit);
    if (resultCount) {
      resultCount.textContent = matching.length === 0
        ? '0 commits encontrados'
        : `Mostrando ${countFmt.format(shown)} de ${countFmt.format(matching.length)} commits`;
    }
    if (emptyResults) emptyResults.hidden = matching.length !== 0;
    const hasMore = matching.length > shown;
    if (loadMoreBtn) loadMoreBtn.hidden = !hasMore;
    if (showAllBtn) showAllBtn.hidden = !hasMore;
  }

  if (filterForm) {
    filterForm.addEventListener('submit', (e) => e.preventDefault());
    filterForm.addEventListener('input', () => {
      pageLimit = 25;
      renderCommits();
    });
    filterForm.addEventListener('change', () => {
      pageLimit = 25;
      renderCommits();
    });
  }

  loadMoreBtn?.addEventListener('click', () => {
    pageLimit += 35;
    renderCommits();
  });

  showAllBtn?.addEventListener('click', () => {
    pageLimit = commitRows.length;
    renderCommits();
  });

  renderCommits();

  /* 9. Active Navigation Scrollspy */
  const railLinks = [...document.querySelectorAll('.rail-list a[href^="#"]')];
  const sections = railLinks
    .map((a) => document.getElementById(a.getAttribute('href').slice(1)))
    .filter(Boolean);

  function setCurrentNav(id) {
    for (const link of railLinks) {
      if (link.getAttribute('href') === `#${id}`) {
        link.setAttribute('aria-current', 'location');
      } else {
        link.removeAttribute('aria-current');
      }
    }
  }

  if ('IntersectionObserver' in window && sections.length) {
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((en) => en.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible.length) {
          setCurrentNav(visible[0].target.id);
        }
      },
      { rootMargin: '-18% 0px -65% 0px', threshold: 0 },
    );
    sections.forEach((sec) => observer.observe(sec));
  }

  window.addEventListener('hashchange', () => {
    const id = (window.location.hash || '#resumen').slice(1);
    if (id) setCurrentNav(id);
  });
  setCurrentNav((window.location.hash || '#resumen').slice(1));
})();
