/* 压裂参数优选 · 页面公共脚本（状态存储、轻提示、CSV 导出、导航） */
(function (global) {
  'use strict';

  var STATE_KEY = 'pf_pressure_state_v1';
  var PLANS_KEY = 'pf_pressure_plans_v1';

  function defaultState() {
    return {
      filter: PF.clone(PF.DEFAULT_FILTER),
      selection: null,
      weights: PF.clone(PF.DEFAULT_WEIGHTS),
      topN: PF.DEFAULT_TOP_N,
      result: null,
      recValid: false,
      currentPlan: null
    };
  }

  function loadState() {
    var base = defaultState();
    try {
      var raw = global.localStorage.getItem(STATE_KEY);
      if (!raw) return base;
      var parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== 'object') return base;
      return Object.assign(base, parsed);
    } catch (e) {
      return base;
    }
  }

  function saveState(state) {
    try {
      global.localStorage.setItem(STATE_KEY, JSON.stringify(state));
      return true;
    } catch (e) {
      return false;
    }
  }

  function loadPlans() {
    try {
      var raw = global.localStorage.getItem(PLANS_KEY);
      if (!raw) return [];
      var parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch (e) {
      return [];
    }
  }

  function savePlans(plans) {
    try {
      global.localStorage.setItem(PLANS_KEY, JSON.stringify(plans));
      return true;
    } catch (e) {
      return false;
    }
  }

  function genPlanId(plans) {
    var d = new Date();
    function p(x) { return String(x).padStart(2, '0'); }
    var prefix = 'PL-' + d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + '-';
    var used = {};
    (plans || []).forEach(function (pl) { if (pl && pl.planId) used[pl.planId] = true; });
    var seq = (plans || []).filter(function (pl) { return pl && String(pl.planId || '').indexOf(prefix) === 0; }).length + 1;
    var id = prefix + String(seq).padStart(3, '0');
    while (used[id]) {
      seq += 1;
      id = prefix + String(seq).padStart(3, '0');
    }
    return id;
  }

  function toast(message, type) {
    var host = document.querySelector('.toast-host');
    if (!host) {
      host = document.createElement('div');
      host.className = 'toast-host';
      host.setAttribute('aria-live', 'polite');
      document.body.appendChild(host);
    }
    var el = document.createElement('div');
    el.className = 'toast' + (type ? ' ' + type : '');
    el.setAttribute('role', type === 'error' ? 'alert' : 'status');
    el.textContent = message;
    host.appendChild(el);
    global.setTimeout(function () {
      if (el.parentNode) el.parentNode.removeChild(el);
    }, 2600);
  }

  function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function csvCell(value) {
    var s = value === null || value === undefined ? '' : String(value);
    if (/[",\r\n]/.test(s)) return '"' + s.replace(/"/g, '""') + '"';
    return s;
  }

  function download(filename, text) {
    var blob = new Blob([text], { type: 'text/csv;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    global.setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
  }

  var PAGE_NAMES = {
    'P-01-home.html': 'P-01-home.html',
    'P-02-neighbor-compare.html': 'P-02-neighbor-compare.html',
    'P-03-recommendation.html': 'P-03-recommendation.html',
    'P-04-plan.html': 'P-04-plan.html'
  };

  function initNav() {
    var path = global.location.pathname.split('/').pop();
    var links = document.querySelectorAll('.top-nav a');
    for (var i = 0; i < links.length; i++) {
      var href = links[i].getAttribute('href');
      var file = href ? href.split('/').pop() : '';
      if (PAGE_NAMES[path] && file === path) links[i].classList.add('active');
      else if (file !== path) links[i].classList.remove('active');
    }
  }

  function renderStepper(current) {
    var steps = document.querySelectorAll('.stepper .step');
    for (var i = 0; i < steps.length; i++) {
      var n = i + 1;
      steps[i].classList.toggle('active', n === current);
      steps[i].classList.toggle('done', n < current);
    }
  }

  var PFStore = {
    STATE_KEY: STATE_KEY, PLANS_KEY: PLANS_KEY,
    defaultState: defaultState, loadState: loadState, saveState: saveState,
    loadPlans: loadPlans, savePlans: savePlans, genPlanId: genPlanId
  };
  var PFUI = {
    toast: toast, escapeHtml: escapeHtml, csvCell: csvCell, download: download,
    initNav: initNav, renderStepper: renderStepper
  };

  global.PFStore = PFStore;
  global.PFUI = PFUI;

  document.addEventListener('DOMContentLoaded', function () {
    try { initNav(); } catch (e) { /* 导航高亮失败不影响功能 */ }
  });
})(window);
