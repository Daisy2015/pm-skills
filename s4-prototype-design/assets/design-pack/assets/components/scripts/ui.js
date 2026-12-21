/* ============================================================================
   UI 交互层（U1–U8 的运行时）
   ---------------------------------------------------------------
   提供：toast / menu / popover / picker / confirm / drawer / copy / 图层栈
   原则：
     · 所有浮层进同一个图层栈，Esc 只关最上层
     · 浮层关闭后焦点回到触发元素（对齐 WAI-ARIA APG）
     · 焦点环交给 :focus-visible，不用脚本改样式
   ========================================================================== */
(function () {
  'use strict';

  var WS = (window.WS = window.WS || {});

  /* ------------------------------------------------------------ 图层栈 */
  var stack = [];
  function push(layer) { stack.push(layer); }
  function remove(layer) {
    var i = stack.indexOf(layer);
    if (i >= 0) stack.splice(i, 1);
  }
  function top() { return stack[stack.length - 1]; }

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && stack.length) {
      var l = top();
      l.close(true);
      e.stopImmediatePropagation();
      e.preventDefault();
      return;
    }
    if (e.key !== 'Tab') return;
    var l = top();
    if (!l || !l.focusables) return;
    var list = l.focusables();
    if (!list.length) return;
    var first = list[0], last = list[list.length - 1];
    if (!list.includes(document.activeElement)) { e.preventDefault(); (e.shiftKey ? last : first).focus(); return; }
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }, true);

  /* --------------------------------------------------------------- toast */
  function toast(msg, type, action) {
    var wrap = document.getElementById('toast');
    if (!wrap) return;
    var el = document.createElement('div');
    el.className = 'jura-toast jura-toast--' + (type === 'warn' ? 'warning' : (type || 'neutral'));
    el.setAttribute('role', 'status');
    var icon = document.createElement('span');
    icon.className = 'jura-toast__icon';
    var ico = document.createElement('span');
    ico.className = 'jura-ico jura-ico--mask jura-ico--status-' + (type === 'warn' ? 'warning' : (type || 'neutral'));
    ico.setAttribute('aria-hidden', 'true');
    icon.appendChild(ico);
    el.appendChild(icon);
    el.appendChild(document.createTextNode(msg));
    if (action && action.label) {
      var btn = document.createElement('button');
      btn.className = 'jura-toast__action';
      btn.type = 'button';
      btn.textContent = action.label;
      btn.addEventListener('click', function () {
        action.onSelect && action.onSelect();
        dismiss();
      });
      el.appendChild(btn);
    }
    wrap.appendChild(el);
    var timer = setTimeout(dismiss, action ? 5000 : 2200);
    function dismiss() {
      clearTimeout(timer);
      el.style.opacity = '0';
      setTimeout(function () { el.remove(); }, 120);
    }
    return dismiss;
  }

  /* -------------------------------------------------------------- 定位 */
  function place(el, anchor, opts) {
    var r = anchor.getBoundingClientRect();
    var w = el.offsetWidth, h = el.offsetHeight;
    var gap = (opts && opts.gap) || 6;
    var align = (opts && opts.align) || 'left';
    var x = align === 'right' ? r.right - w : r.left;
    var y = r.bottom + gap;
    if (y + h > window.innerHeight - 8) y = r.top - h - gap;
    if (x + w > window.innerWidth - 8) x = window.innerWidth - w - 8;
    if (x < 8) x = 8;
    if (y < 8) y = 8;
    el.style.left = Math.round(x) + 'px';
    el.style.top = Math.round(y) + 'px';
  }

  /* --------------------------------------------------------------- menu */
  var openMenus = [];   // 同一时刻只允许一个菜单（再点触发器则收起）

  function closeAllMenus(except) {
    openMenus.slice().forEach(function (l) { if (l !== except) l.close(false); });
  }

  function menu(anchor, items, opts) {
    opts = opts || {};
    // 同一个触发器再次点击 = 收起
    for (var i = 0; i < openMenus.length; i++) {
      if (openMenus[i].anchor === anchor) { openMenus[i].close(false); return null; }
    }
    closeAllMenus(null);
    var el = document.createElement('div');
    el.className = 'ws-popover' + (opts.width ? '' : '')
      + (anchor.closest('[role="dialog"]') ? ' ws-popover--in-dialog' : '');
    el.setAttribute('role', 'menu');
    if (opts.width) el.style.width = opts.width + 'px';

    var buttons = [];
    items.forEach(function (it) {
      if (it === '-' || it.sep) {
        var sep = document.createElement('div');
        sep.className = 'ws-popover__sep';
        el.appendChild(sep);
        return;
      }
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'ws-popover__item'
        + (it.danger ? ' ws-popover__item--danger' : '')
        + (it.warn ? ' ws-popover__item--warn' : '')
        + (it.checked ? ' ws-popover__item--checked' : '');
      b.setAttribute('role', it.checked === undefined ? 'menuitem' : 'menuitemradio');
      if (it.checked !== undefined) b.setAttribute('aria-checked', it.checked ? 'true' : 'false');
      if (it.disabled) { b.disabled = true; b.setAttribute('aria-disabled', 'true'); }
      if (it.iconClass) {
        var ic = document.createElement('span');
        ic.className = 'ws-popover__ico jura-ico jura-ico--mask ' + it.iconClass;
        ic.setAttribute('aria-hidden', 'true');
        b.appendChild(ic);
      }
      b.appendChild(document.createTextNode(it.label));
      if (it.checked) {
        var ck = document.createElement('span');
        ck.className = 'ws-popover__check jura-ico jura-ico--mask jura-ico--check';
        ck.setAttribute('aria-hidden', 'true');
        b.appendChild(ck);
      }
      if (it.kbd) {
        var k = document.createElement('span');
        k.className = 'ws-popover__kbd';
        k.textContent = it.kbd;
        b.appendChild(k);
      }
      b.addEventListener('click', function () {
        if (it.disabled) return;
        layer.close(true);
        it.onSelect && it.onSelect();
      });
      el.appendChild(b);
      buttons.push(b);
    });

    document.body.appendChild(el);
    place(el, anchor, opts);
    anchor.setAttribute('aria-expanded', 'true');

    var layer = {
      el: el,
      anchor: anchor,
      focusables: function () { return buttons.filter(function (b) { return b.getAttribute('aria-disabled') !== 'true'; }); },
      close: function (restore) {
        var k0 = openMenus.indexOf(layer);
        if (k0 >= 0) openMenus.splice(k0, 1);
        if (!el.isConnected) { remove(layer); anchor.setAttribute('aria-expanded', 'false'); return; }
        el.remove();
        anchor.setAttribute('aria-expanded', 'false');
        document.removeEventListener('mousedown', onDown, true);
        remove(layer);
        var k = openMenus.indexOf(layer);
        if (k >= 0) openMenus.splice(k, 1);
        if (restore !== false && anchor.isConnected) anchor.focus();
      }
    };
    openMenus.push(layer);
    function onDown(e) {
      if (el.contains(e.target) || anchor.contains(e.target)) return;
      layer.close(false);
    }
    document.addEventListener('mousedown', onDown, true);
    push(layer);

    // ↑↓ 在菜单内移动
    el.addEventListener('keydown', function (e) {
      var list = layer.focusables();
      if (!list.length) return;
      var i = list.indexOf(document.activeElement);
      if (e.key === 'ArrowDown') { e.preventDefault(); list[(i + 1) % list.length].focus(); }
      if (e.key === 'ArrowUp') { e.preventDefault(); list[(i - 1 + list.length) % list.length].focus(); }
      if (e.key === 'Home') { e.preventDefault(); list[0].focus(); }
      if (e.key === 'End') { e.preventDefault(); list[list.length - 1].focus(); }
    });

    el.tabIndex = -1;
    (layer.focusables()[0] || el).focus();
    return layer;
  }

  /* ------------------------------------------------------------- picker */
  function picker(anchor, cfg) {
    var existing = openMenus.find(function (layer) { return layer.anchor === anchor; });
    closeAllMenus(null);
    if (existing) return null;
    var el = document.createElement('div');
    el.className = 'ws-popover ws-picker';
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-label', cfg.title || '选择');

    var search = document.createElement('input');
    search.className = 'ws-picker__search';
    search.type = 'search';
    search.setAttribute('aria-label', cfg.placeholder || '搜索选项');
    search.placeholder = cfg.placeholder || '搜索';
    el.appendChild(search);

    var list = document.createElement('div');
    list.className = 'ws-picker__list';
    list.setAttribute('role', 'listbox');
    el.appendChild(list);

    var items = (cfg.items || []).slice();
    var buttons = [];

    function render(kw) {
      list.innerHTML = '';
      buttons = [];
      var shown = items.filter(function (t) {
        return !kw || String(t).toLowerCase().indexOf(kw.toLowerCase()) >= 0;
      });
      if (!shown.length) {
        var em = document.createElement('div');
        em.className = 'ws-picker__empty';
        em.textContent = cfg.emptyText || '没有匹配项';
        list.appendChild(em);
        return;
      }
      shown.forEach(function (t, i) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'ws-picker__item';
        b.setAttribute('role', 'option');
        b.setAttribute('aria-selected', String(t === cfg.value));
        b.textContent = t;
        b.addEventListener('click', function () {
          layer.close(true);
          cfg.onSelect && cfg.onSelect(t);
        });
        list.appendChild(b);
        buttons.push(b);
      });
    }
    render('');

    document.body.appendChild(el);
    place(el, anchor, { gap: 8, width: 264 });
    anchor.setAttribute('aria-expanded', 'true');

    var layer = {
      el: el, anchor: anchor,
      focusables: function () { return [search].concat(buttons); },
      close: function (restore) {
        el.remove();
        var index = openMenus.indexOf(layer);
        if (index >= 0) openMenus.splice(index, 1);
        anchor.setAttribute('aria-expanded', 'false');
        document.removeEventListener('mousedown', onDown, true);
        remove(layer);
        if (restore !== false) anchor.focus();
      }
    };
    function onDown(e) {
      if (el.contains(e.target) || anchor.contains(e.target)) return;
      layer.close(false);
    }
    document.addEventListener('mousedown', onDown, true);
    push(layer);
    openMenus.push(layer);

    search.addEventListener('input', function () { render(search.value.trim()); });
    el.addEventListener('keydown', function (e) {
      var i = buttons.indexOf(document.activeElement);
      if (e.key === 'ArrowDown') { e.preventDefault(); (buttons[Math.min(i + 1, buttons.length - 1)] || search).focus(); }
      if (e.key === 'ArrowUp') { e.preventDefault(); (buttons[Math.max(i - 1, 0)] || search).focus(); }
    });
    search.focus();
    return layer;
  }

  /* ------------------------------------------------------------ confirm */
  function confirm(cfg) {
    return new Promise(function (resolve) {
      var mask = document.createElement('div');
      mask.className = 'ws-mask';
      mask.setAttribute('role', 'dialog');
      mask.setAttribute('aria-modal', 'true');
      mask.setAttribute('aria-label', cfg.title || '确认');

      var dlg = document.createElement('div');
      dlg.className = 'ws-dialog';

      var h = document.createElement('h3');
      h.className = 'ws-dialog__title';
      h.textContent = cfg.title || '确认';
      dlg.appendChild(h);

      if (cfg.body) {
        var p = document.createElement('p');
        p.className = 'ws-dialog__body';
        p.textContent = cfg.body;
        dlg.appendChild(p);
      }

      var foot = document.createElement('div');
      foot.className = 'ws-dialog__foot';
      var cancel = document.createElement('button');
      cancel.type = 'button';
      cancel.className = 'jura-btn jura-btn--secondary';
      cancel.textContent = cfg.cancelText || '取消';
      var ok = document.createElement('button');
      ok.type = 'button';
      ok.className = 'jura-btn ' + (cfg.danger ? 'jura-btn--danger' : 'jura-btn--primary');
      ok.textContent = cfg.okText || '确定';
      foot.appendChild(cancel);
      foot.appendChild(ok);
      dlg.appendChild(foot);
      mask.appendChild(dlg);
      document.body.appendChild(mask);

      var prev = document.activeElement;
      var layer = {
        el: dlg,
        focusables: function () { return [cancel, ok]; },
        close: function (restore, result) {
          mask.remove();
          remove(layer);
          if (restore !== false && prev && prev.focus) prev.focus();
          resolve(!!result);
        }
      };
      push(layer);

      ok.addEventListener('click', function () { layer.close(true, true); });
      cancel.addEventListener('click', function () { layer.close(true, false); });
      mask.addEventListener('mousedown', function (e) { if (e.target === mask) layer.close(true, false); });
      (cfg.danger ? cancel : ok).focus();
    });
  }

  /* ------------------------------------------------------------- drawer */
  function drawer(cfg) {
    var mask = document.createElement('div');
    mask.className = 'ws-drawer-mask';
    var el = document.createElement('aside');
    el.className = 'ws-drawer';
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-modal', 'true');
    el.setAttribute('aria-label', cfg.title || '详情');

    var head = document.createElement('div');
    head.className = 'ws-drawer__head';
    var t = document.createElement('h3');
    t.className = 'ws-drawer__title';
    t.textContent = cfg.title || '详情';
    var closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'jura-ico-btn';
    closeBtn.setAttribute('aria-label', '关闭');
    closeBtn.appendChild(iconClose());
    head.appendChild(t);
    head.appendChild(closeBtn);

    var body = document.createElement('div');
    body.className = 'ws-drawer__body';
    if (typeof cfg.content === 'function') body.appendChild(cfg.content());
    else if (cfg.content) body.appendChild(cfg.content);

    el.appendChild(head);
    el.appendChild(body);
    document.body.appendChild(mask);
    document.body.appendChild(el);

    var prev = document.activeElement;
    var layer = {
      el: el,
      focusables: function () { return dialogFocusables(el); },
      close: function (restore) {
        el.remove(); mask.remove(); remove(layer);
        if (restore !== false && prev && prev.focus) prev.focus();
      }
    };
    push(layer);
    closeBtn.addEventListener('click', function () { layer.close(true); });
    mask.addEventListener('mousedown', function () { layer.close(true); });
    closeBtn.focus();
    return layer;
  }

  function iconClose() {
    var s = document.createElement('span');
    s.className = 'jura-ico jura-ico--mask jura-ico--close';
    s.setAttribute('aria-hidden', 'true');
    return s;
  }

  /* --------------------------------------------------------------- copy */
  function copy(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return fallback(text); });
    }
    return Promise.resolve(fallback(text));
  }
  function fallback(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    ta.remove();
    return ok;
  }


  /* ---------------------------------------------------- AI 助手悬浮球拖拽
     规则（2026-11-27）：默认位置全站一致 = 右下角（right 24 / bottom 52，
     与智能报告页一致）；用户可以拖到任意位置，位置记到 localStorage，
     换页面也保持同一位置；拖到视口外自动夹回。 */
  var FAB_KEY = 'jw.aiFab.pos';

  /* 所有页面各有一个 .ai-fab，拖动后要同步到全部元素，
     否则 hash 路由切页时另一页的悬浮球还停在默认位置 */
  function placeAllFabs(left, top) {
    Array.prototype.forEach.call(document.querySelectorAll('.ai-fab'), function (el) {
      placeFab(el, left, top);
    });
  }

  function clampFab(fab, left, top) {
    var w = fab.offsetWidth || 48, h = fab.offsetHeight || 48, pad = 8;
    return {
      left: Math.min(Math.max(pad, left), (window.innerWidth || 0) - w - pad),
      top: Math.min(Math.max(pad, top), (window.innerHeight || 0) - h - pad)
    };
  }

  function placeFab(fab, left, top) {
    var p = clampFab(fab, left, top);
    fab.style.left = p.left + 'px';
    fab.style.top = p.top + 'px';
    fab.style.right = 'auto';
    fab.style.bottom = 'auto';
    return p;
  }

  function initAiFabOne(fab) {
    if (!fab || fab.dataset.fabReady) return;
    fab.dataset.fabReady = '1';

    var saved = null;
    try { saved = JSON.parse(window.localStorage.getItem(FAB_KEY) || 'null'); } catch (e) { saved = null; }
    if (saved && typeof saved.left === 'number' && typeof saved.top === 'number') {
      placeAllFabs(saved.left, saved.top);
    }

    window.addEventListener('resize', function () {
      if (!fab.style.left) return;
      placeFab(fab, parseFloat(fab.style.left), parseFloat(fab.style.top));
    });

    var drag = null;
    fab.addEventListener('pointerdown', function (e) {
      if (e.button !== 0) return;
      var r = fab.getBoundingClientRect();
      drag = { x: e.clientX, y: e.clientY, left: r.left, top: r.top, moved: false };
      try { fab.setPointerCapture(e.pointerId); } catch (err) { /* noop */ }
      fab.classList.add('is-dragging');
    });

    fab.addEventListener('pointermove', function (e) {
      if (!drag) return;
      var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (!drag.moved && Math.abs(dx) + Math.abs(dy) < 4) return;
      drag.moved = true;
      placeFab(fab, drag.left + dx, drag.top + dy);
    });

    function endDrag(e) {
      if (!drag) return;
      var moved = drag.moved;
      drag = null;
      fab.classList.remove('is-dragging');
      if (!moved) return;
      fab.dataset.justDragged = '1';
      window.setTimeout(function () { fab.dataset.justDragged = ''; }, 0);
      var pt = { left: parseFloat(fab.style.left), top: parseFloat(fab.style.top) };
      placeAllFabs(pt.left, pt.top);
      try {
        window.localStorage.setItem(FAB_KEY, JSON.stringify(pt));
      } catch (err) { /* 隐私模式下不落盘，本次会话内仍然生效 */ }
      if (e) e.preventDefault();
    }
    fab.addEventListener('pointerup', endDrag);
    fab.addEventListener('pointercancel', endDrag);

    /* 拖完松手会跟一次 click，别让它触发「打开助手」 */
    fab.addEventListener('click', function (e) {
      if (fab.dataset.justDragged) { e.preventDefault(); e.stopPropagation(); }
    }, true);
  }

  /* 每个页面各有一个 .ai-fab（页面是 <section hidden> 切换），要逐个挂，
     不能只挂 document.querySelector 拿到的第一个（那可能是隐藏页的） */
  function initAiFab() {
    Array.prototype.forEach.call(document.querySelectorAll('.ai-fab'), initAiFabOne);
  }

  /* ---------------------------------------------------- 智能助手面板（WS-39）
     MG「AI Assistant」179:23327 六个变体 → 六个场景（[data-scene]）：
       welcome 欢迎 / context 报告上下文 / qa 文档问答（收起）/ qaopen 文档问答（展开）
       chat 多轮对话 / search 智能搜索
     面板全局一份；点 .ai-fab 打开（默认欢迎态）；问一句后切到 qa 场景。 */
  var aiPanel = null, aiBody = null, aiInput = null, aiLastFocus = null, aiScene = 'welcome';

  function aiSceneOf(route) {
    var map = { '/report': 'context' };
    return map[route] || 'welcome';
  }

  function aiSetScene(name) {
    if (!aiPanel) return;
    aiScene = name;
    Array.prototype.forEach.call(aiPanel.querySelectorAll('.jura-ai__scene'), function (s) {
      s.hidden = s.getAttribute('data-scene') !== name;
    });
    if (aiBody) aiBody.scrollTop = 0;
  }

  /* 面板高度跟随「内容区域」：取 .ws-main 的上下边界（各页顶部工具条高度不同） */
  function aiMeasure() {
    /* 优先取「内容区域」：三栏页里 [data-zone] 的父级（.rp-body / .dg-body），即顶部工具条之下、底部状态条之上的那一段；
       没有分区的页面（首页 / 我的工作 / 对话）退回到 #view。 */
    var host = null;
    var skip = ['rail', 'head', 'evi'];   /* 这三个不算内容区的主体分区 */
    var zones = Array.prototype.filter.call(document.querySelectorAll('[data-zone]'), function (z) {
      return z.getBoundingClientRect().width > 0 && skip.indexOf(z.getAttribute('data-zone')) < 0;
    });
    if (zones.length && zones[0].parentElement) host = zones[0].parentElement;
    if (!host) host = document.getElementById('view');
    if (!host) return;
    var r = host.getBoundingClientRect();
    var root = document.documentElement;
    root.style.setProperty('--jura-ai-top', Math.max(0, Math.round(r.top)) + 'px');
    root.style.setProperty('--jura-ai-bottom', Math.max(0, Math.round(window.innerHeight - r.bottom)) + 'px');
  }

  /* 三态：收起（只剩悬浮球）/ 一列 390（挤压内容区，不遮罩）/ 全屏（铺满内容区，遮罩） */
  function aiSetFull(full) {
    var root = document.documentElement;
    aiPanel.classList.toggle('is-full', !!full);
    aiPanel.classList.remove('is-narrow');
    root.classList.toggle('jura-ai-full', !!full);
    var lyr = document.getElementById('jura-ai-layer');
    if (lyr) {
      if (full) {
        lyr.hidden = false;
        requestAnimationFrame(function () { lyr.classList.add('is-on'); });
      } else {
        lyr.classList.remove('is-on');
        setTimeout(function () { if (!lyr.classList.contains('is-on')) lyr.hidden = true; }, 200);
      }
    }
    var btn = aiPanel.querySelector('[data-ai="expand"]');
    if (btn) {
      btn.setAttribute('aria-pressed', full ? 'true' : 'false');
      btn.setAttribute('data-tip', full ? '退出全屏' : '全屏');
      btn.setAttribute('aria-label', full ? '退出全屏' : '全屏');
    }
  }

  function aiOpen(open) {
    if (!aiPanel) return;
    var root = document.documentElement;
    if (open) {
      aiLastFocus = document.activeElement;
      aiSetScene(aiSceneOf((location.hash || '#/home').split('?')[0]));
      aiPanel.hidden = false;
      aiMeasure();
      /* 初始 = 一列 390：挤压内容区，不遮罩 */
      aiSetFull(false);
      root.classList.add('jura-ai-open');
      requestAnimationFrame(function () { aiPanel.classList.add('is-open'); });
      if (aiInput) setTimeout(function () { aiInput.focus({ preventScroll: true }); }, 240);
    } else {
      aiPanel.classList.remove('is-open');
      root.classList.remove('jura-ai-open', 'jura-ai-full');
      var layer = document.getElementById('jura-ai-layer');
      if (layer) { layer.classList.remove('is-on'); setTimeout(function () { layer.hidden = true; }, 200); }
      setTimeout(function () {
        if (!aiPanel.classList.contains('is-open')) { aiPanel.hidden = true; }
      }, 220);
      if (aiLastFocus && aiLastFocus.focus) aiLastFocus.focus({ preventScroll: true });
    }
  }

  function aiAsk(text) {
    /* 把提问写进当前场景的用户气泡；没有气泡的场景（欢迎态）先切到文档问答态 */
    if (aiScene === 'welcome' || aiScene === 'context') {
      aiSetScene('qa');
      var q = aiPanel.querySelector('[data-scene="qa"] .jura-ai__q p');
      var t = aiPanel.querySelector('[data-scene="qa"] .jura-ai__q time');
      if (q) q.textContent = text;
      if (t) t.textContent = '刚刚';
      return;
    }
    var q2 = aiPanel.querySelector('.jura-ai__scene:not([hidden]) .jura-ai__q p');
    if (q2) q2.textContent = text;
  }

  function initAiPanel() {
    aiPanel = document.getElementById('jura-ai');
    if (!aiPanel) return;
    aiBody = document.getElementById('jura-ai-body');
    aiInput = document.getElementById('jura-ai-input');

    /* 预演用：?ai=welcome|context|qa|qaopen|chat|search 直接打开指定场景 */
    try {
      var want = new URLSearchParams(location.search).get('ai');
      var scenes = ['welcome', 'context', 'qa', 'qaopen', 'chat', 'search'];
      if (want && want !== '1' && want !== '0') {
        aiOpen(true);
        aiSetScene(scenes.indexOf(want) >= 0 ? want : aiSceneOf(location.hash || '#/home'));
      }
    } catch (e) {}

    document.addEventListener('click', function (e) {
      var fab = e.target.closest && e.target.closest('.ai-fab');
      if (fab && !fab.dataset.justDragged) { e.preventDefault(); aiOpen(true); }
    });

    aiPanel.addEventListener('click', function (e) {
      var btn = e.target.closest && e.target.closest('[data-ai]');
      if (!btn) return;
      var act = btn.getAttribute('data-ai');
      if (act === 'close') aiOpen(false);
      if (act === 'new') { aiSetScene('welcome'); if (aiInput) aiInput.value = ''; }
      if (act === 'refresh') {
        Array.prototype.slice.call(aiPanel.querySelectorAll('.jura-ai__ask')).forEach(function (b) {
          b.style.opacity = '0.45';
        });
        setTimeout(function () {
          Array.prototype.slice.call(aiPanel.querySelectorAll('.jura-ai__ask')).forEach(function (b) { b.style.opacity = ''; });
        }, 320);
      }
      if (act === 'expand') {
        aiSetFull(!aiPanel.classList.contains('is-full'));
      }
      if (act === 'scene') aiSetScene(btn.getAttribute('data-scene'));
      if (act === 'ask') {
        var txt = (btn.textContent || '').replace(/›\s*$/, '').trim();
        aiAsk(txt);
      }
    });

    /* 引用来源切换 */
    Array.prototype.forEach.call(aiPanel.querySelectorAll('.jura-ai__src-tab'), function (tab) {
      tab.addEventListener('click', function () {
        Array.prototype.forEach.call(aiPanel.querySelectorAll('.jura-ai__src-tab'), function (t) { t.classList.remove('is-active'); });
        tab.classList.add('is-active');
      });
    });

    window.addEventListener('resize', function () {
      if (aiPanel && !aiPanel.hidden) aiMeasure();
    });
    window.addEventListener('hashchange', function () {
      if (aiPanel && !aiPanel.hidden) setTimeout(aiMeasure, 60);
    });

    var form = document.getElementById('jura-ai-compose');
    if (form) {
      form.addEventListener('submit', function (e) {
        e.preventDefault();
        var v = (aiInput.value || '').trim();
        if (!v) return;
        aiAsk(v);
        aiInput.value = '';
        aiInput.style.height = 'auto';
      });
    }
    if (aiInput) {
      aiInput.addEventListener('input', function () {
        aiInput.style.height = 'auto';
        aiInput.style.height = Math.min(120, aiInput.scrollHeight) + 'px';
      });
      aiInput.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          if (form) form.dispatchEvent(new Event('submit', { cancelable: true }));
        }
      });
    }

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && aiPanel.classList.contains('is-open')) aiOpen(false);
    });
  }


  /* ------------------------------------------------------- 侧栏账号菜单 (JURA-31) */
  function initUserMenu() {
    var btn = document.querySelector('.jura-side__userbtn');
    if (!btn) return;
    var menu = document.getElementById(btn.getAttribute('aria-controls'));
    if (!menu) return;

    function open(on) {
      menu.hidden = !on;
      btn.setAttribute('aria-expanded', on ? 'true' : 'false');
      if (on) {
        var first = menu.querySelector('[role="menuitem"]');
        if (first) first.focus({ preventScroll: true });
      }
    }

    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      open(menu.hidden);
    });

    menu.addEventListener('click', function (e) {
      var item = e.target.closest('[data-user-act]');
      if (!item) return;
      open(false);
      btn.focus({ preventScroll: true });
      toast(item.textContent.trim() + '：原型演示，未接后端');
    });

    document.addEventListener('click', function (e) {
      if (menu.hidden) return;
      if (menu.contains(e.target) || btn.contains(e.target)) return;
      open(false);
    });

    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape' || menu.hidden) return;
      open(false);
      btn.focus({ preventScroll: true });
    });

    menu.addEventListener('keydown', function (e) {
      if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
      var items = [].slice.call(menu.querySelectorAll('[role="menuitem"]'));
      var i = items.indexOf(document.activeElement);
      if (i < 0) return;
      e.preventDefault();
      var next = e.key === 'ArrowDown' ? (i + 1) % items.length : (i - 1 + items.length) % items.length;
      items[next].focus();
    });
  }

  window.JURA_DIALOG = { open: openDialog, close: closeDialog };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { initAiFab(); initAiPanel(); initUserMenu(); initDialogs(); });
  } else {
    initAiFab();
    initAiPanel();
    initUserMenu();
    initDialogs();
  }



  /* ------------------------------------------------------------ Dialog */
  var declaredDialogs = new WeakMap();
  var FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
  function dialogFocusables(box) {
    return Array.from(box.querySelectorAll(FOCUSABLE)).filter(function (el) {
      return !el.closest('[hidden],[inert],[aria-disabled="true"]') && el.getClientRects().length;
    });
  }
  function openDialog(id, trigger) {
    var dlg = document.getElementById(id);
    if (!dlg || declaredDialogs.has(dlg)) return;
    var before = trigger || document.activeElement;
    var box = dlg.querySelector('.jura-modal__box') || dlg;
    var layer = {
      el: box,
      focusables: function () { return dialogFocusables(box); },
      close: function (restore) {
        remove(layer);
        declaredDialogs.delete(dlg);
        dlg.hidden = true;
        dlg.classList.remove('is-open');
        dlg.setAttribute('aria-hidden', 'true');
        if (!document.querySelector('.jura-modal.is-open')) document.documentElement.classList.remove('jura-dialog-open');
        if (restore !== false && before && before.isConnected) before.focus();
      }
    };
    declaredDialogs.set(dlg, layer); push(layer);
    dlg.hidden = false;
    dlg.setAttribute('aria-hidden', 'false');
    document.documentElement.classList.add('jura-dialog-open');
    dlg.classList.add('is-open'); box.focus();
  }
  function closeDialog(dlg) {
    var layer = declaredDialogs.get(dlg);
    if (layer) layer.close(true);
  }

  function initDialogs() {
    var dialogs = [].slice.call(document.querySelectorAll('.jura-modal'));
    if (!dialogs.length) return;

    document.addEventListener('click', function (e) {
      var opener = e.target.closest('[data-dialog-open]');
      if (opener) {
        e.preventDefault();
        openDialog(opener.getAttribute('data-dialog-open'), opener);
        return;
      }
      var closer = e.target.closest('[data-dialog-close]');
      if (closer) {
        e.preventDefault();
        closeDialog(closer.closest('.jura-modal'));
      }
    });


  }

  /* ------------------------------------------------------------ Tooltip */
  var TIP_ID = 'jura-tip';
  var tipEl = null, tipAnchor = null, tipTimer = 0, TIP_DELAY = 320;

  function ensureTip() {
    if (tipEl && document.documentElement.contains(tipEl)) return tipEl;
    tipEl = document.createElement('div');
    tipEl.id = TIP_ID;
    tipEl.className = 'jura-tip';
    tipEl.setAttribute('role', 'tooltip');
    tipEl.hidden = true;
    document.body.appendChild(tipEl);
    return tipEl;
  }

  function placeTip(anchor) {
    var el = ensureTip();
    var r = anchor.getBoundingClientRect();
    el.hidden = false;
    el.style.left = '0px';
    el.style.top = '0px';
    var t = el.getBoundingClientRect();
    var gap = 8;
    /* 收起态侧栏：提示放图标右侧并垂直居中，避免压住页面标题 */
    if (anchor.closest('.jura-side[data-collapsed="true"], .jura-side.is-collapsed')) {
      var right = r.right + gap;
      var leftSide = r.left - t.width - gap;
      var rLeft = right + t.width > window.innerWidth - 8 ? leftSide : right;
      var rTop = r.top + r.height / 2 - t.height / 2;
      el.style.left = Math.max(8, rLeft) + 'px';
      el.style.top = Math.max(8, Math.min(rTop, window.innerHeight - t.height - 8)) + 'px';
      el.setAttribute('data-placement', 'right');
      return el;
    }
    var top = r.top - t.height - gap;
    var place = 'top';
    if (top < 8) { top = r.bottom + gap; place = 'bottom'; }
    var left = r.left + r.width / 2 - t.width / 2;
    left = Math.max(8, Math.min(left, window.innerWidth - t.width - 8));
    el.style.left = left + 'px';
    el.style.top = top + 'px';
    el.setAttribute('data-placement', place);
    return el;
  }

  function showTip(anchor) {
    var text = anchor.getAttribute('data-tip');
    if (!text) return;
    /* 元素自身已有可见文字时不弹提示（避免与可见标签重复）；侧栏收起后 innerText 为空，仍会弹 */
    if ((anchor.innerText || '').trim() && !anchor.hasAttribute('data-tip-force')) return;
    if (tipAnchor && tipAnchor !== anchor) hideTip();
    tipAnchor = anchor;
    anchor.setAttribute('aria-describedby', Array.from(new Set(((anchor.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean)).concat(TIP_ID))).join(' '));
    var el = ensureTip();
    el.textContent = text;
    placeTip(anchor);
    el.hidden = false;
  }

  function hideTip() {
    clearTimeout(tipTimer);
    if (tipAnchor) {
      var ids = (tipAnchor.getAttribute('aria-describedby') || '').split(/\s+/).filter(function (id) { return id && id !== TIP_ID; });
      if (ids.length) tipAnchor.setAttribute('aria-describedby', ids.join(' '));
      else tipAnchor.removeAttribute('aria-describedby');
    }
    tipAnchor = null;
    if (tipEl) { tipEl.hidden = true; tipEl.textContent = ''; }
  }

  function tipTarget(node) {
    var a = node && node.closest ? node.closest('[data-tip]') : null;
    // data-tip-when="collapsed"：只有侧栏收起时才提示（展开态本身有文字标签）
    var when = a && a.getAttribute('data-tip-when');
    var inCollapsed = a && a.closest('.jura-side[data-collapsed="true"], .jura-side.is-collapsed');
    if (when === 'collapsed' && !inCollapsed) return null;
    if (when === 'expanded' && inCollapsed) return null;
    return a;
  }

  document.addEventListener('mouseover', function (e) {
    var a = tipTarget(e.target);
    if (!a || a === tipAnchor) return;
    clearTimeout(tipTimer);
    tipTimer = setTimeout(function () { showTip(a); }, TIP_DELAY);
  });
  document.addEventListener('mouseout', function (e) {
    var a = tipTarget(e.target);
    if (!a) return;
    if (e.relatedTarget && a.contains(e.relatedTarget)) return;
    clearTimeout(tipTimer);
    hideTip();
  });
  document.addEventListener('focusin', function (e) {
    var a = tipTarget(e.target);
    if (!a || a.getAttribute('data-tip-focus') === 'off') return;
    clearTimeout(tipTimer);
    showTip(a);
  });
  document.addEventListener('focusout', function (e) {
    if (tipTarget(e.target)) hideTip();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') hideTip();
  });
  window.addEventListener('scroll', hideTip, true);
  window.addEventListener('resize', hideTip);

  WS.ui = {
    toast: toast,
    menu: menu,
    picker: picker,
    confirm: confirm,
    drawer: drawer,
    copy: copy,
    tooltip: { show: showTip, hide: hideTip },
    layers: stack,
    registerOverlay: push,
    releaseOverlay: remove,
    focusables: dialogFocusables,
    placeAiFab: placeFab
  };
})();

/* ===== 声明式抽屉 JURA-35（片段版，和 WS.ui.drawer() 的动态版并存） ===== */
(function () {
  var drawers = new WeakMap();
  function closeDrawer(el) {
    var layer = drawers.get(el);
    if (layer) layer.close(true);
  }
  function openDrawer(el) {
    if (!el || drawers.has(el)) return;
    var prev = document.activeElement;
    var mask = el.previousElementSibling;
    if (!mask || !mask.classList.contains('jura-drawer-mask')) mask = null;
    var api = window.WS.ui;
    var layer = { el: el, focusables: function () { return api.focusables(el); },
      close: function (restore) {
        el.hidden = true;
        if (mask) mask.hidden = true;
        drawers.delete(el); api.releaseOverlay(layer);
        if (!document.querySelector('.jura-drawer:not([hidden])')) document.documentElement.classList.remove('jura-drawer-open');
        if (restore !== false && prev && prev.isConnected) prev.focus();
      }
    };
    drawers.set(el, layer); api.registerOverlay(layer);
    if (mask) mask.hidden = false;
    el.hidden = false;
    document.documentElement.classList.add('jura-drawer-open');
    el.tabIndex = -1; (api.focusables(el)[0] || el).focus();
  }

  document.addEventListener('click', function (e) {
    var opener = e.target.closest('[data-drawer-open]');
    if (opener) {
      openDrawer(document.getElementById(opener.getAttribute('data-drawer-open')));
      return;
    }
    var closer = e.target.closest('[data-drawer-close]');
    if (closer) {
      var d = closer.closest('.jura-drawer');
      if (d) { closeDrawer(d); return; }
    }
    if (e.target.classList && e.target.classList.contains('jura-drawer-mask')) {
      var open = e.target.nextElementSibling;
      if (open) closeDrawer(open);
    }
  });


})();

/* ===== 曲线道读数 JURA-34：鼠标在道内移动，更新 [data-log-readout] ===== */
(function () {
  function bind(log) {
    var readout = log.querySelector('[data-log-readout]');
    var tracks = log.querySelectorAll('.jura-track');
    if (!readout || !tracks.length) return;
    var idle = readout.textContent;
    tracks.forEach(function (tr) {
      var body = tr.querySelector('.jura-track__body');
      if (!body) return;
      body.addEventListener('mousemove', function (e) {
        var rect = body.getBoundingClientRect();
        if (!rect.height) return;
        var ratio = (e.clientY - rect.top) / rect.height;
        ratio = Math.min(1, Math.max(0, ratio));
        var depthBody = log.querySelector('[data-log-depth]');
        var top = depthBody ? parseFloat((depthBody.querySelector('.jura-log__tick') || {}).textContent) : 0;
        var ticks = depthBody ? depthBody.querySelectorAll('.jura-log__tick') : [];
        var bottom = ticks.length ? parseFloat(ticks[ticks.length - 1].textContent) : 0;
        var depth = Math.round(top + (bottom - top) * ratio);
        var name = tr.getAttribute('data-track-name') || (tr.querySelector('.jura-track__name') || {}).textContent || '';
        var unit = tr.getAttribute('data-track-unit') || (tr.querySelector('.jura-track__unit') || {}).textContent || '';
        var min = parseFloat(tr.getAttribute('data-min') || '0');
        var max = parseFloat(tr.getAttribute('data-max') || '100');
        var val = (max - (max - min) * ratio).toFixed(1);
        readout.textContent = '深度 ' + depth + ' m · ' + name + ' ' + val + ' ' + unit;
      });
      body.addEventListener('mouseleave', function () { readout.textContent = idle; });
    });
  }
  function boot() { document.querySelectorAll('[data-log]').forEach(bind); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();

/* ---------------------------------------------------------------
   识别结论复核（P-02）
   规则（FR-012）：未钻穿时「确认识别」不可用，只能保存草稿；
   提交后原地更新状态并追加留痕，不整页刷新。
   ------------------------------------------------------------- */
(function () {
  function pad(n) { return n < 10 ? '0' + n : '' + n; }
  function now() {
    var d = new Date();
    return pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
  }

  function initReview() {
    var save = document.querySelector('[data-review-save]');
    if (!save) return;
    var note = document.querySelector('[data-review-note]');
    var state = document.querySelector('[data-review-state]');
    var timeline = document.querySelector('[data-review-timeline]');

    document.querySelectorAll('[data-review-outcome]').forEach(function (label) {
      label.addEventListener('click', function () {
        document.querySelectorAll('[data-review-outcome]').forEach(function (l) {
          l.classList.toggle('is-on', l === label);
          var dot = l.querySelector('.jura-radio-dot');
          if (dot) dot.classList.toggle('di-radio__dot--off', l !== label);
        });
      });
    });

    save.addEventListener('click', function () {
      var picked = document.querySelector('[data-review-outcome].is-on');
      var adjust = picked && picked.getAttribute('data-review-outcome') === 'adjust';
      if (adjust && note && !note.value.trim()) {
        note.focus();
        note.classList.add('is-invalid');
        if (window.WS && WS.ui) WS.ui.toast('选「需调整」必须填写说明', 'error');
        return;
      }
      note && note.classList.remove('is-invalid');

      if (state) state.textContent = '1 段已存草稿';
      if (timeline) {
        var row = document.createElement('li');
        row.className = 'jura-timeline__item';
        row.innerHTML = '<span class="jura-timeline__dot jura-timeline__dot--muted"></span>' +
          '<div class="jura-timeline__row"><span class="jura-timeline__time">' + now() + '</span>' +
          '<span class="jura-timeline__actor">刘工</span>' +
          '<span class="jura-timeline__action">保存 A2 复核草稿</span></div>' +
          '<p class="jura-timeline__note">' + (adjust ? '需调整 · ' + note.value.trim() : '草稿 · 待钻穿后确认') + '</p>';
        timeline.appendChild(row);
      }
      if (window.WS && WS.ui) WS.ui.toast('已保存草稿，钻穿后可确认识别');
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initReview);
  else initReview();
})();

/* ---------------------------------------------------------------
   预警流转（P-03 · FR-015）
   单向流转：未确认 → 已确认 → 处理中 → 已关闭；每次必须填写记录（≥5 字）；
   关闭时必选结果类型；提交后原地更新状态并追加处置记录，不整页刷新。
   ------------------------------------------------------------- */
(function () {
  var FLOW = { '未确认': '已确认', '已确认': '处理中', '处理中': '已关闭', '已关闭': null };
  var NEXT_LABEL = { '未确认': '确认预警', '已确认': '开始处置', '处理中': '关闭预警' };
  var TAG = { '未确认': 'pending', '已确认': 'success', '处理中': 'run', '已关闭': 'hint' };

  function pad(n) { return n < 10 ? '0' + n : '' + n; }
  function now() { var d = new Date(); return pad(d.getMonth() + 1) + '-' + pad(d.getDate()) + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes()); }

  function init() {
    var flowState = document.querySelector('[data-alert-flow-state]');
    var drawerState = document.querySelector('[data-alert-drawer-state]');
    var nextBtn = document.querySelector('[data-alert-next]');
    var note = document.querySelector('[data-alert-note]');
    var err = document.querySelector('[data-alert-err]');
    var resultField = document.querySelector('[data-alert-result]');
    var timeline = document.querySelector('[data-alert-timeline]');
    if (!flowState || !nextBtn) return;

    function render() {
      var st = flowState.textContent.trim();
      var next = FLOW[st];
      nextBtn.querySelector('.jura-btn__label').textContent = NEXT_LABEL[st] || '已闭环';
      nextBtn.disabled = !next;
      nextBtn.setAttribute('aria-disabled', String(!next));
      if (resultField) resultField.hidden = st !== '处理中';
    }

    nextBtn.addEventListener('click', function () {
      var st = flowState.textContent.trim();
      var next = FLOW[st];
      if (!next) return;
      var text = note && note.value.trim();
      if (!text || text.length < 5) {
        if (err) err.hidden = false;
        if (note) { note.focus(); note.classList.add('is-invalid'); }
        return;
      }
      if (err) err.hidden = true;
      if (note) note.classList.remove('is-invalid');

      var result = '';
      if (next === '已关闭') {
        var picked = document.querySelector('[data-alert-result] input:checked');
        result = picked ? picked.value : 'done';
      }

      flowState.textContent = next;
      flowState.className = 'jura-tag jura-tag--' + TAG[next];
      if (drawerState) {
        drawerState.textContent = next;
        drawerState.className = 'jura-tag jura-tag--' + TAG[next];
      }
      var row = document.querySelector('[data-alert-state="a1"]');
      if (row) { row.textContent = next; row.className = 'jura-tag jura-tag--' + TAG[next]; }

      if (timeline) {
        var li = document.createElement('li');
        li.className = 'jura-timeline__item';
        li.innerHTML = '<span class="jura-timeline__dot"></span>' +
          '<div class="jura-timeline__row"><span class="jura-timeline__time">' + now() + '</span>' +
          '<span class="jura-timeline__actor">刘工</span>' +
          '<span class="jura-timeline__action">' + st + ' → ' + next + '</span></div>' +
          '<p class="jura-timeline__note">' + text + (result ? ' · 结果：' + ({ done: '处置完成', false: '误报', manual: '转人工' })[result] : '') + '</p>';
        timeline.appendChild(li);
      }
      if (note) note.value = '';
      render();
      if (window.WS && WS.ui) WS.ui.toast('已流转为「' + next + '」');
    });

    render();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
