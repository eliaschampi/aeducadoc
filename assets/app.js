(() => {
  'use strict';

  const root = document.documentElement;
  const formatCount = new Intl.NumberFormat('es-PE');

  function initHeader() {
    const themeButton = document.getElementById('theme-toggle');
    const printButton = document.getElementById('print-report');
    const themeKey = 'aeducadoc-theme';

    function applyTheme(dark) {
      if (dark) root.dataset.theme = 'dark';
      else delete root.dataset.theme;
      themeButton.setAttribute('aria-pressed', String(dark));
    }

    try {
      applyTheme(localStorage.getItem(themeKey) === 'dark');
    } catch {
      applyTheme(false);
    }

    themeButton.addEventListener('click', () => {
      const dark = root.dataset.theme !== 'dark';
      applyTheme(dark);
      try {
        localStorage.setItem(themeKey, dark ? 'dark' : 'light');
      } catch {
        // The toggle still works when storage is unavailable.
      }
    });

    printButton.addEventListener('click', () => window.print());
    themeButton.hidden = false;
    printButton.hidden = false;
  }

  function initContents() {
    const rail = document.querySelector('.rail');
    const toggle = document.getElementById('indice-toggle');
    const currentLabel = rail.querySelector('.rail-current');
    const entries = [...rail.querySelectorAll('.rail-list a')].map((link) => ({
      link,
      label: link.lastElementChild.textContent,
      target: document.getElementById(link.hash.slice(1)),
    }));
    let activeLink = rail.querySelector('[aria-current]');
    let frame = 0;

    function updateCurrent() {
      frame = 0;
      const readingEdge = parseFloat(getComputedStyle(root).scrollPaddingTop) + 2;
      const entry = entries.findLast(({ target }) => target.getBoundingClientRect().top <= readingEdge) || entries[0];
      if (entry.link !== activeLink) {
        activeLink?.removeAttribute('aria-current');
        entry.link.setAttribute('aria-current', 'location');
        activeLink = entry.link;
      }
      if (currentLabel.textContent !== entry.label) currentLabel.textContent = entry.label;
    }

    function scheduleUpdate() {
      if (!frame) frame = requestAnimationFrame(updateCurrent);
    }

    function setOpen(open) {
      toggle.setAttribute('aria-expanded', String(open));
    }

    toggle.addEventListener('click', () => setOpen(toggle.getAttribute('aria-expanded') === 'false'));
    rail.addEventListener('click', (event) => {
      if (event.target.closest('a')) setOpen(false);
    });
    rail.addEventListener('keydown', (event) => {
      if (event.key !== 'Escape' || toggle.getAttribute('aria-expanded') === 'false') return;
      setOpen(false);
      toggle.focus();
    });
    rail.addEventListener('focusout', (event) => {
      if (event.relatedTarget && !rail.contains(event.relatedTarget)) setOpen(false);
    });
    document.addEventListener('click', (event) => {
      if (!rail.contains(event.target)) setOpen(false);
    });

    window.addEventListener('scroll', scheduleUpdate, { passive: true });
    window.addEventListener('hashchange', scheduleUpdate);
    window.addEventListener('resize', () => {
      if (!toggle.getClientRects().length) setOpen(false);
      scheduleUpdate();
    });
    if ('ResizeObserver' in window) {
      new ResizeObserver(scheduleUpdate).observe(document.getElementById('contenido'));
    }

    toggle.hidden = false;
    rail.classList.add('is-enhanced');
    updateCurrent();
  }

  function initFragmentLinks() {
    function openLinkedDetails(hash) {
      const target = document.getElementById(hash.slice(1));
      const details = target?.closest('details:not([open])');
      if (!details) return;
      details.open = true;
      return target;
    }

    function revealFragment() {
      openLinkedDetails(window.location.hash)?.scrollIntoView({ block: 'start' });
    }

    document.addEventListener('click', (event) => {
      if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const link = event.target.closest('a[href^="#"]');
      if (link) openLinkedDetails(link.hash);
    });
    window.addEventListener('hashchange', revealFragment);
    revealFragment();
  }

  function initTabs(group) {
    const tabList = group.querySelector('[role="tablist"]');
    const tabs = [...tabList.querySelectorAll('[role="tab"]')];
    const panels = tabs.map((tab) => document.getElementById(tab.getAttribute('aria-controls')));

    function selectTab(selectedIndex) {
      tabs.forEach((tab, index) => {
        const selected = index === selectedIndex;
        tab.setAttribute('aria-selected', String(selected));
        tab.tabIndex = selected ? 0 : -1;
        panels[index].hidden = !selected;
        panels[index].tabIndex = 0;
      });
    }

    tabs.forEach((tab, index) => {
      tab.addEventListener('click', () => selectTab(index));
      tab.addEventListener('keydown', (event) => {
        if (event.altKey || event.ctrlKey || event.metaKey) return;
        let nextIndex;
        switch (event.key) {
          case 'ArrowLeft': nextIndex = (index - 1 + tabs.length) % tabs.length; break;
          case 'ArrowRight': nextIndex = (index + 1) % tabs.length; break;
          case 'Home': nextIndex = 0; break;
          case 'End': nextIndex = tabs.length - 1; break;
          default: return;
        }
        event.preventDefault();
        selectTab(nextIndex);
        tabs[nextIndex].focus();
      });
    });

    selectTab(tabs.findIndex((tab) => tab.getAttribute('aria-selected') === 'true'));
    tabList.hidden = false;
  }

  function readCapture(trigger) {
    if (trigger.dataset.src) {
      const { src, title, caption, url } = trigger.dataset;
      return { src, title, caption, url };
    }
    const figure = trigger.closest('figure');
    const caption = figure.querySelector('figcaption');
    return {
      src: trigger.querySelector('img').getAttribute('src'),
      title: caption.querySelector('strong').textContent,
      caption: caption.querySelector('p').textContent,
      url: figure.querySelector('a').href,
    };
  }

  function initLightbox() {
    const dialog = document.getElementById('lightbox');
    if (typeof dialog.showModal !== 'function') return;

    const image = document.getElementById('lb-img');
    const title = document.getElementById('lb-title');
    const caption = document.getElementById('lb-caption');
    const link = document.getElementById('lb-link');
    const counter = document.getElementById('lb-counter');
    const view = document.getElementById('lb-view');
    const zoom = document.getElementById('lb-zoom');
    const zoomHelp = document.getElementById('lb-zoom-help');
    const triggers = document.querySelectorAll('[data-open-lightbox]');
    const captures = new Map();

    // Prefer gallery captions for shared screenshots, while keeping milestone-only images reachable.
    const sources = [
      ...document.querySelectorAll('[data-gallery-item]'),
      ...document.querySelectorAll('[data-open-lightbox]:not([data-gallery-item])'),
    ];
    for (const trigger of sources) {
      const item = readCapture(trigger);
      if (!captures.has(item.src)) captures.set(item.src, item);
    }

    const gallery = [...captures.values()];
    let index = 0;
    let opener;
    let openedCapture;

    function setZoom(enabled) {
      zoom.setAttribute('aria-pressed', String(enabled));
      view.classList.toggle('is-zoomed', enabled);
      view.tabIndex = enabled ? 0 : -1;
      zoomHelp.hidden = !enabled;
      view.scrollTo({ top: 0, left: 0 });
    }

    function showCapture(nextIndex) {
      index = (nextIndex + gallery.length) % gallery.length;
      const item = gallery[index].src === openedCapture.src ? openedCapture : gallery[index];
      const url = new URL(item.url);
      setZoom(false);
      image.src = item.src;
      image.alt = item.title;
      title.textContent = item.title;
      caption.textContent = item.caption;
      link.href = url.href;
      link.querySelector('span').textContent = `${url.host}${url.pathname}`;
      counter.textContent = `${index + 1} / ${gallery.length}`;
    }

    for (const trigger of triggers) {
      trigger.disabled = false;
      trigger.hidden = false;
      trigger.addEventListener('click', () => {
        opener = trigger;
        openedCapture = readCapture(trigger);
        showCapture(gallery.findIndex((item) => item.src === openedCapture.src));
        dialog.showModal();
      });
    }

    document.getElementById('lb-close').addEventListener('click', () => dialog.close());
    document.getElementById('lb-prev').addEventListener('click', () => showCapture(index - 1));
    document.getElementById('lb-next').addEventListener('click', () => showCapture(index + 1));
    zoom.addEventListener('click', () => setZoom(zoom.getAttribute('aria-pressed') === 'false'));

    dialog.addEventListener('click', (event) => {
      if (event.target === dialog) dialog.close();
    });
    dialog.addEventListener('keydown', (event) => {
      if (event.target === view && view.classList.contains('is-zoomed')) return;
      if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
      event.preventDefault();
      showCapture(index + (event.key === 'ArrowLeft' ? -1 : 1));
    });
    dialog.addEventListener('close', () => opener.focus({ preventScroll: true }));
  }

  function initSimulator() {
    const range = document.getElementById('sim-minutes');
    const declare = document.getElementById('sim-declare');
    const minutesOut = document.getElementById('sim-minutes-out');
    const fill = document.getElementById('sim-fill-b');
    const status = document.getElementById('sim-status-b');
    const badge = document.getElementById('sim-badge-b');
    const course = document.getElementById('sim-course-out');
    const planned = Number(range.max);
    const threshold = Math.ceil(planned * 0.9);

    function render() {
      const minutes = Number(range.value);
      const percent = Math.round(minutes / planned * 100);
      const automatic = minutes >= threshold;
      const concluded = automatic || declare.checked;
      const difference = minutes - planned;

      fill.style.width = `${percent}%`;
      fill.classList.toggle('is-done', concluded);
      minutesOut.textContent = `${minutes} de ${planned} min (${percent} % · diferencia ${difference} min)`;
      badge.classList.toggle('badge-success', concluded);
      badge.classList.toggle('badge-brand', !concluded);

      if (automatic) {
        status.textContent = 'Concluido automáticamente (≥ 90 % de horas dictadas)';
        badge.textContent = 'Concluido · ≥ 90 %';
      } else if (declare.checked) {
        status.textContent = 'Concluido por declaración autorizada de Coordinación (se conservan las horas reales)';
        badge.textContent = 'Concluido · Coordinación';
      } else {
        status.textContent = `En curso · faltan ${threshold - minutes} min para el cierre automático del 90 %`;
        badge.textContent = 'En curso';
      }

      // The example course has two equally weighted topics, one already concluded.
      course.textContent = concluded
        ? `Avance ponderado del curso en 5.º B: 100 % (2 de 2 temas concluidos · se auditan los ${minutes} min reales dictados).`
        : 'Avance ponderado del curso en 5.º B: 50 % (1 de 2 temas concluidos · el tema actual no suma al % final hasta concluir).';
    }

    range.addEventListener('input', render);
    declare.addEventListener('change', render);
    for (const button of document.querySelectorAll('[data-sim-preset]')) {
      button.addEventListener('click', () => {
        const preset = button.dataset.simPreset;
        range.value = preset === 'umbral' ? threshold : range.defaultValue;
        declare.checked = preset === 'coordinacion';
        render();
      });
    }

    render();
    range.closest('.sim-controls').hidden = false;
  }

  function normalizeSearch(text) {
    return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  }

  function updateOptionCounts(select, rows, field) {
    const counts = new Map();
    for (const row of rows) {
      const value = row[field];
      counts.set(value, (counts.get(value) || 0) + 1);
    }
    for (const option of select.querySelectorAll('[data-label]')) {
      option.textContent = `${option.dataset.label} · ${formatCount.format(counts.get(option.value) || 0)}`;
    }
  }

  function initCommitExplorer() {
    const form = document.getElementById('commit-filters');
    const details = form.closest('details');
    const range = document.getElementById('commit-range');
    const module = document.getElementById('commit-module');
    const kind = document.getElementById('commit-kind');
    const search = document.getElementById('commit-search');
    const count = document.getElementById('result-count');
    const empty = document.getElementById('empty-results');
    const more = document.getElementById('load-more-commits');
    const all = document.getElementById('show-all-commits');
    const monthButtons = [...document.querySelectorAll('[data-commit-month]')];
    const rows = [...document.querySelectorAll('#commit-list > li')].map((element) => ({
      element,
      audited: element.dataset.scope.includes('periodo'),
      month: element.querySelector('time').dateTime.slice(0, 7),
      module: element.dataset.module,
      kind: element.dataset.kind,
      text: normalizeSearch(`${element.textContent} ${element.dataset.sha} ${element.dataset.search}`),
    }));
    const pageSize = 25;
    let limit = pageSize;
    let previousRange;

    function render() {
      const selectedRange = range.value;
      const words = normalizeSearch(search.value).split(/\s+/).filter(Boolean);
      const scoped = rows.filter((row) =>
        selectedRange === 'main' || selectedRange === row.month || (selectedRange === 'periodo' && row.audited),
      );
      if (selectedRange !== previousRange) {
        updateOptionCounts(module, scoped, 'module');
        updateOptionCounts(kind, scoped, 'kind');
        for (const button of monthButtons) {
          button.setAttribute('aria-pressed', String(button.dataset.commitMonth === selectedRange));
        }
        previousRange = selectedRange;
      }

      const matching = scoped.filter((row) =>
        (module.value === 'todo' || row.module === module.value) &&
        (kind.value === 'todo' || row.kind === kind.value) &&
        words.every((word) => row.text.includes(word)),
      );

      const visible = new Set(matching.slice(0, limit));
      for (const row of rows) row.element.hidden = !visible.has(row);

      const total = matching.length;
      count.textContent = total
        ? `Mostrando ${formatCount.format(visible.size)} de ${formatCount.format(total)} ${total === 1 ? 'entrega' : 'entregas'}`
        : '0 entregas encontradas';
      empty.hidden = total !== 0;
      const hasMore = total > visible.size;
      more.hidden = !hasMore;
      all.hidden = !hasMore;
      return matching;
    }

    function resetPage() {
      limit = pageSize;
      render();
    }

    function extendPage(nextLimit) {
      const previousLimit = limit;
      limit = nextLimit;
      render()[previousLimit]?.element.focus();
    }

    form.addEventListener('submit', (event) => event.preventDefault());
    form.addEventListener('input', resetPage);
    form.addEventListener('reset', () => requestAnimationFrame(resetPage));
    more.addEventListener('click', () => extendPage(limit + 35));
    all.addEventListener('click', () => extendPage(rows.length));

    for (const button of monthButtons) {
      button.disabled = false;
      button.addEventListener('click', () => {
        range.value = button.dataset.commitMonth;
        details.open = true;
        resetPage();
        count.focus({ preventScroll: true });
        count.scrollIntoView({ block: 'start' });
      });
    }

    document.getElementById('cadence-help').hidden = false;
    form.hidden = false;
    render();
  }

  initHeader();
  document.querySelectorAll('[data-tab-group]').forEach(initTabs);
  initLightbox();
  initSimulator();
  initCommitExplorer();
  initFragmentLinks();
  initContents();
})();
