/*
 * app.js - site logic: light and dark themes, book chapters, layout, deep links.
 * No dependencies.
 */
(function () {
  'use strict';

  var root = document.documentElement;
  var ui = window.SITE_UI || {};
  var lang = ui.lang || (root.getAttribute('lang') || 'en').toLowerCase().split('-')[0];

  var UI = {
    ru: {
      loadError: 'Не удалось загрузить текст книги: проверьте файл данных.',
      themeToDark: 'Включить тёмную тему',
      themeToLight: 'Включить светлую тему'
    },
    en: {
      loadError: 'The book text could not be loaded. Check the data file.',
      themeToDark: 'Switch to dark theme',
      themeToLight: 'Switch to light theme'
    }
  };
  var fallback = UI[lang] || UI.en;
  var strings = {
    loadError: ui.loadError || fallback.loadError,
    themeToDark: ui.themeToDark || fallback.themeToDark,
    themeToLight: ui.themeToLight || fallback.themeToLight
  };

  /* ---------------- Theme ---------------- */

  var THEME_KEY = 'theme';
  var themeButton = document.getElementById('theme-toggle');
  var themeMeta = document.querySelector('meta[name="theme-color"]');
  var darkMedia = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;

  function storedTheme() {
    try { return window.localStorage.getItem(THEME_KEY); } catch (error) { return null; }
  }

  function saveTheme(value) {
    try { window.localStorage.setItem(THEME_KEY, value); } catch (error) { /* storage unavailable */ }
  }

  function applyTheme(theme) {
    root.setAttribute('data-theme', theme);
    if (themeMeta) themeMeta.setAttribute('content', theme === 'dark' ? '#0d0d0d' : '#ffffff');
    if (themeButton) {
      var label = theme === 'dark' ? strings.themeToLight : strings.themeToDark;
      themeButton.setAttribute('aria-pressed', theme === 'dark' ? 'true' : 'false');
      themeButton.setAttribute('aria-label', label);
      themeButton.setAttribute('title', label);
    }
  }

  applyTheme(root.getAttribute('data-theme') === 'dark' ? 'dark' : 'light');

  if (themeButton) {
    themeButton.addEventListener('click', function () {
      var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      applyTheme(next);
      saveTheme(next);
    });
  }

  if (darkMedia && darkMedia.addEventListener) {
    darkMedia.addEventListener('change', function (event) {
      if (!storedTheme()) applyTheme(event.matches ? 'dark' : 'light');
    });
  }

  /* ---------------- Header offset for anchors ---------------- */

  var header = document.querySelector('.site-header');

  function updateHeaderOffset() {
    var height = header ? header.getBoundingClientRect().height : 0;
    root.style.setProperty('--header-offset', Math.round(height) + 'px');
  }

  updateHeaderOffset();
  if (header) {
    if (window.ResizeObserver) {
      new window.ResizeObserver(updateHeaderOffset).observe(header);
    } else {
      window.addEventListener('resize', updateHeaderOffset);
    }
  }

  /* ---------------- Book chapters ---------------- */

  var grid = document.getElementById('chapters');

  function setChapterOpen(article, toggle, body, open) {
    article.classList.toggle('is-open', open);
    toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    if ('inert' in body) {
      body.inert = !open;
      body.removeAttribute('aria-hidden');
    } else if (open) {
      body.removeAttribute('aria-hidden');
    } else {
      body.setAttribute('aria-hidden', 'true');
    }
  }

  /* ---------------- Dense tile layout ---------------- */

  var LAYOUT_GAP = 16; /* vertical gap between tiles, px */
  var LAYOUT_ROW = 2;  /* grid row step, px (must match CSS) */
  var tiles = [];
  var columns = 1;
  var layoutFrame = 0;
  var layoutReuse = true;

  function measureColumns() {
    if (!grid) return 1;
    var template = window.getComputedStyle(grid).gridTemplateColumns;
    if (!template || template === 'none') return 1;
    return template.trim().split(/\s+/).length || 1;
  }

  function layoutTiles(reuse) {
    if (!grid || !tiles.length) return;

    var heights = [];
    var sizes = [];
    var i;
    for (i = 0; i < columns; i++) heights.push(0);
    for (i = 0; i < tiles.length; i++) sizes.push(tiles[i].getBoundingClientRect().height);

    for (i = 0; i < tiles.length; i++) {
      var span = Math.max(1, Math.ceil((sizes[i] + LAYOUT_GAP) / LAYOUT_ROW));
      var column = 0;
      if (reuse && tiles[i].dataset.col) {
        column = Math.min(columns - 1, Number(tiles[i].dataset.col) || 0);
      } else {
        for (var c = 1; c < columns; c++) {
          if (heights[c] < heights[column]) column = c;
        }
        tiles[i].dataset.col = String(column);
      }
      var rowStart = Math.round(heights[column] / LAYOUT_ROW) + 1;
      tiles[i].style.gridColumn = String(column + 1);
      tiles[i].style.gridRow = rowStart + ' / span ' + span;
      heights[column] = (rowStart - 1 + span) * LAYOUT_ROW;
    }
  }

  function scheduleLayout(reuse) {
    layoutReuse = reuse;
    if (layoutFrame) return;
    layoutFrame = window.requestAnimationFrame(function () {
      layoutFrame = 0;
      layoutTiles(layoutReuse);
    });
  }

  /* ---------------- Deep links ---------------- */

  function findTile(id) {
    if (!id || !grid) return null;
    /* The former chapter 14 is now part of chapter 13 in the revised book. */
    if (id === 'chapter-14') id = 'chapter-13';
    var tile = document.getElementById(id);
    return tile && tile.classList.contains('tile') ? tile : null;
  }

  function setHash(id) {
    try {
      if (id) window.history.replaceState(null, '', '#' + id);
      else window.history.replaceState(null, '', window.location.pathname + window.location.search);
    } catch (error) { /* history unavailable */ }
  }

  function openAnchor(id, smooth) {
    var target = document.getElementById(id);
    if (!target) return false;
    var details = target.tagName.toLowerCase() === 'details'
      ? target
      : target.querySelector('details');
    if (details && !details.open) details.open = true;
    scheduleLayout(true);
    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () {
        target.scrollIntoView({ block: 'start', behavior: smooth ? 'smooth' : 'auto' });
      });
    });
    return true;
  }

  function openFromHash(smooth) {
    var id = window.location.hash.replace(/^#/, '');
    var tile = findTile(id);
    if (!tile) return openAnchor(id, smooth);
    var toggle = tile.querySelector('.tile-toggle');
    var body = tile.querySelector('.tile-body');
    if (toggle && body && !tile.classList.contains('is-open')) {
      setChapterOpen(tile, toggle, body, true);
    }
    scheduleLayout(true);
    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () {
        tile.scrollIntoView({ block: 'start', behavior: smooth ? 'smooth' : 'auto' });
      });
    });
    return true;
  }

  if (grid && grid.querySelector('.tile')) {
    tiles = Array.prototype.slice.call(grid.querySelectorAll('.tile'));

    tiles.forEach(function (tile) {
      var toggle = tile.querySelector('.tile-toggle');
      var body = tile.querySelector('.tile-body');
      var title = toggle && toggle.querySelector('.tile-title');
      if (!toggle || !body) return;
      if (title) {
        title.id = tile.id + '-title';
        toggle.setAttribute('aria-labelledby', title.id);
      }
      setChapterOpen(tile, toggle, body, false);

      var openNow = function (open) {
        setChapterOpen(tile, toggle, body, open);
        scheduleLayout(true);
        /* When transitions are disabled, transitionend never fires, so remeasure once the frame settles. */
        window.requestAnimationFrame(function () {
          window.requestAnimationFrame(function () { scheduleLayout(true); });
        });
      };

      toggle.addEventListener('click', function () {
        var open = !tile.classList.contains('is-open');
        openNow(open);
        if (open) setHash(tile.id);
        else if (window.location.hash === '#' + tile.id) setHash('');
      });

      body.addEventListener('transitionend', function (event) {
        if (event.propertyName === 'grid-template-rows') scheduleLayout(true);
      });
    });

    columns = measureColumns();
    layoutTiles(false);

    if (window.ResizeObserver) {
      var tileObserver = new window.ResizeObserver(function () { scheduleLayout(true); });
      tiles.forEach(function (tile) { tileObserver.observe(tile); });

      var gridObserver = new window.ResizeObserver(function () {
        var next = measureColumns();
        if (next !== columns) {
          columns = next;
          layoutTiles(false);
        }
      });
      gridObserver.observe(grid);
    } else {
      window.addEventListener('resize', function () {
        columns = measureColumns();
        layoutTiles(false);
      });
    }

    window.addEventListener('hashchange', function () { openFromHash(true); });
    window.addEventListener('load', function () { scheduleLayout(false); });
    if (document.fonts && document.fonts.ready && document.fonts.ready.then) {
      document.fonts.ready.then(function () { scheduleLayout(false); });
    }

    openFromHash(false);
  } else if (grid) {
    var message = document.createElement('p');
    message.className = 'note';
    message.textContent = strings.loadError;
    grid.appendChild(message);
  }

  /* ---------------- Footer year ---------------- */

  var year = document.getElementById('year');
  if (year) year.textContent = String(new Date().getFullYear());
})();
