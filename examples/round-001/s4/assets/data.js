/* 压裂参数优选 · 模拟数据与计算口径（页面共享）
 * 数据均为模拟数据，平台待接入；口径对齐 S2 数据规格 / S3 PRD。
 */
(function (global) {
  'use strict';

  var BASE_DATE = '2026-12-16';

  var NEW_WELL = {
    wellId: '永页1-12HF',
    block: '永宁区块',
    formation: '长7',
    wellType: '水平井',
    completionDate: '2026-11-20',
    totalDepth: 3850,
    lateralLength: 1800,
    status: '待压裂设计'
  };

  var WINDOW_OPTIONS = [
    { years: 1, label: '近 1 年', start: '2025-12-16' },
    { years: 2, label: '近 2 年', start: '2024-12-16' },
    { years: 3, label: '近 3 年', start: '2023-12-16' },
    { years: 5, label: '近 5 年', start: '2021-12-16' }
  ];

  var PARAM_META = [
    { key: 'stageCount', name: '段数', unit: '段', digits: 0, df: 'DF-013' },
    { key: 'clusterCount', name: '簇数', unit: '簇', digits: 0, df: 'DF-014' },
    { key: 'clusterSpacing', name: '簇间距', unit: 'm', digits: 1, df: 'DF-015' },
    { key: 'pumpRate', name: '施工排量', unit: 'm³/min', digits: 1, df: 'DF-016' },
    { key: 'totalFluid', name: '总液量', unit: 'm³', digits: 0, df: 'DF-017' },
    { key: 'totalSand', name: '总砂量', unit: 't', digits: 0, df: 'DF-018' },
    { key: 'avgSandRatio', name: '平均砂比', unit: '%', digits: 1, df: 'DF-019' },
    { key: 'padFluidRatio', name: '前置液比例', unit: '%', digits: 1, df: 'DF-020' }
  ];

  var EFFECT_META = [
    { key: 'initialOil30d', name: '初期日产油', unit: 't/d', digits: 1 },
    { key: 'cumOil90d', name: '90天累计产油', unit: 't', digits: 0 },
    { key: 'stableOil', name: '稳产期日产油', unit: 't/d', digits: 1 }
  ];

  function makeWell(id, block, formation, wellType, completionDate, distanceKm, lateralLength, frac, effect) {
    return {
      wellId: id, block: block, formation: formation, wellType: wellType,
      completionDate: completionDate, distanceKm: distanceKm, lateralLength: lateralLength,
      frac: frac, effect: effect
    };
  }
  function f(stageCount, clusterCount, clusterSpacing, pumpRate, totalFluid, totalSand, avgSandRatio, padFluidRatio) {
    return { stageCount: stageCount, clusterCount: clusterCount, clusterSpacing: clusterSpacing, pumpRate: pumpRate,
      totalFluid: totalFluid, totalSand: totalSand, avgSandRatio: avgSandRatio, padFluidRatio: padFluidRatio };
  }
  function e(initialOil30d, cumOil90d, stableOil, flowbackRate) {
    return { initialOil30d: initialOil30d, cumOil90d: cumOil90d, stableOil: stableOil, flowbackRate: flowbackRate };
  }

  var NEIGHBORS = [
    makeWell('永页2-08HF', '永宁区块', '长7', '水平井', '2025-03-15', 1.9, 1800, f(26, 80, 22.5, 14.8, 27500, 2400, 9.0, 18.5), e(18.5, 1850, 9.6, 32.5)),
    makeWell('永页3-09HF', '永宁区块', '长7', '水平井', '2024-11-10', 2.4, 1800, f(25, 78, 22.0, 14.5, 27000, 2350, 8.8, 18.0), e(15.9, 1570, 8.4, 30.2)),
    makeWell('永页2-11HF', '永宁区块', '长7', '水平井', '2024-08-22', 2.6, 1750, f(24, 74, 22.8, 14.2, 25800, 2250, 8.6, 17.8), e(13.2, 1310, 7.0, 28.4)),
    makeWell('永页2-05HF', '永宁区块', '长7', '水平井', '2024-02-18', 3.0, 1700, f(24, 72, 22.1, 13.9, 25200, 2200, 8.5, 17.5), e(12.3, 1230, 6.5, 27.9)),
    makeWell('永页3-07HF', '永宁区块', '长7', '水平井', '2025-06-01', 1.6, 1820, f(25, 75, 22.6, 14.1, 26000, 2280, 8.7, 18.1), e(11.5, 1130, 6.0, 26.8)),
    makeWell('永页2-12HF', '永宁区块', '长7', '水平井', '2025-09-12', 2.1, 1760, f(23, 70, 23.0, 13.6, 24500, 2100, 8.4, 17.2), e(10.2, 1010, 5.4, 25.6)),
    makeWell('永页1-08HF', '永宁区块', '长7', '水平井', '2024-01-05', 2.9, 1680, f(22, 68, 23.2, 13.2, 23800, 2050, 8.2, 16.8), e(8.8, 880, 4.7, 24.9)),
    makeWell('永页1-03HF', '永宁区块', '长7', '水平井', '2023-05-20', 2.7, 1720, f(23, 70, 22.7, 13.8, 24600, 2150, 8.5, 17.4), e(10.8, 1080, 5.7, 26.1)),
    makeWell('永页2-04HF', '永宁区块', '长7', '水平井', '2022-05-10', 1.7, 1660, f(22, 66, 23.1, 13.4, 24000, 2080, 8.3, 17.0), e(9.3, 930, 5.0, 25.2)),
    makeWell('永页3-04HF', '永宁区块', '长7', '水平井', '2021-12-16', 2.2, 1640, f(21, 64, 23.4, 13.0, 23200, 2000, 8.1, 16.5), e(8.1, 820, 4.5, 24.0)),
    makeWell('永页4-01HF', '永宁区块', '长7', '水平井', '2022-09-10', 2.8, 1710, f(23, 71, 22.5, 13.7, 24400, 2120, 8.4, 17.3), e(null, null, null, 24.5)),
    makeWell('永页2-02HF', '永宁区块', '长7', '直井', '2024-01-10', 2.5, 1200, f(18, 52, 23.0, 12.5, 18000, 1500, 8.0, 16.0), e(7.5, 700, 4.0, 22.0)),
    makeWell('永页5-01HF', '永宁区块', '长8', '水平井', '2024-03-01', 2.0, 1780, f(24, 74, 22.6, 14.0, 25500, 2200, 8.5, 17.5), e(12.0, 1200, 6.2, 27.0)),
    makeWell('永页1-15HF', '永宁区块', '长7', '水平井', '2024-06-01', 4.2, 1900, f(27, 82, 23.2, 15.0, 28500, 2500, 9.1, 18.6), e(16.0, 1600, 8.2, 30.0)),
    makeWell('永页6-02HF', '永东区块', '长7', '水平井', '2024-07-01', 1.8, 1800, f(25, 76, 22.7, 14.3, 26400, 2300, 8.7, 17.9), e(13.5, 1350, 7.2, 28.6)),
    makeWell('永页3-11HF', '永宁区块', '长7', '直井', '2022-03-01', 2.3, 1300, f(19, 55, 23.6, 12.8, 19500, 1650, 8.2, 16.3), e(8.3, 800, 4.4, 23.5))
  ];

  var DEFAULT_FILTER = { maxDistanceKm: 3.0, windowYears: 3, wellType: '水平井' };
  var DEFAULT_WEIGHTS = { initialOil: 40, cumOil: 35, stableOil: 25 };
  var DEFAULT_TOP_N = 3;

  function clone(obj) { return JSON.parse(JSON.stringify(obj)); }

  function round(value, digits) {
    var p = Math.pow(10, digits || 0);
    return Math.round((value + (value >= 0 ? Number.EPSILON : -Number.EPSILON)) * p) / p;
  }

  function fmt(value, digits) {
    if (value === null || value === undefined || isNaN(value)) return '—';
    return round(value, digits).toFixed(digits || 0);
  }

  function fmtMetric(value, digits) {
    return value === null || value === undefined ? '—' : fmt(value, digits);
  }

  function windowStart(years) {
    var o = WINDOW_OPTIONS.filter(function (w) { return w.years === Number(years); })[0];
    return o ? o.start : WINDOW_OPTIONS[2].start;
  }

  function isScorable(n) {
    return !!(n.effect && n.effect.initialOil30d !== null && n.effect.initialOil30d !== undefined &&
      n.effect.cumOil90d !== null && n.effect.cumOil90d !== undefined &&
      n.effect.stableOil !== null && n.effect.stableOil !== undefined);
  }

  /* 仅做区间与硬条件过滤（区块/层位对当前新井固定） */
  function filterNeighbors(cond) {
    var start = windowStart(cond.windowYears);
    var rows = NEIGHBORS.filter(function (n) {
      if (n.block !== NEW_WELL.block || n.formation !== NEW_WELL.formation) return false;
      if (n.distanceKm === null || n.completionDate === null || !n.wellType) return false;
      if (n.distanceKm > Number(cond.maxDistanceKm)) return false;
      if (n.completionDate < start) return false;
      if (cond.wellType !== '全部' && n.wellType !== cond.wellType) return false;
      return true;
    });
    rows.sort(function (a, b) {
      return a.distanceKm - b.distanceKm || (a.wellId < b.wellId ? -1 : a.wellId > b.wellId ? 1 : 0);
    });
    return rows;
  }

  function nowText() {
    var d = new Date();
    function p(x) { return String(x).padStart(2, '0'); }
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
  }

  function validateWeights(weights) {
    var keys = ['initialOil', 'cumOil', 'stableOil'];
    var vals = [];
    for (var i = 0; i < keys.length; i++) {
      var raw = weights[keys[i]];
      if (raw === '' || raw === null || raw === undefined || isNaN(Number(raw))) return { ok: false, message: '权重需为 0–100 的数值' };
      var v = Number(raw);
      if (v < 0 || v > 100) return { ok: false, message: '权重需为 0–100 的数值' };
      vals.push(v);
    }
    var sum = vals[0] + vals[1] + vals[2];
    if (sum <= 0) return { ok: false, message: '权重合计不能为 0' };
    return { ok: true, sum: sum, values: vals };
  }

  function getSelected(selection) {
    var map = {};
    (selection || []).forEach(function (id) { map[id] = true; });
    return NEIGHBORS.filter(function (n) { return map[n.wellId]; });
  }

  function compute(selection, weights, topN) {
    var selected = getSelected(selection).filter(isScorable);
    if (selected.length < 3) return { ok: false, message: '有效邻井不足 3 口，无法生成推荐' };
    var wv = validateWeights(weights);
    if (!wv.ok) return { ok: false, message: wv.message };
    var sumW = wv.sum;
    var wNorm = { initialOil30d: wv.values[0] / sumW, cumOil90d: wv.values[1] / sumW, stableOil: wv.values[2] / sumW };
    var mins = {}, maxs = {};
    EFFECT_META.forEach(function (m) {
      var vals = selected.map(function (n) { return n.effect[m.key]; });
      mins[m.key] = Math.min.apply(null, vals);
      maxs[m.key] = Math.max.apply(null, vals);
    });
    var ranked = selected.map(function (n) {
      var score = 0;
      EFFECT_META.forEach(function (m) {
        var v = n.effect[m.key];
        var norm = (maxs[m.key] === mins[m.key]) ? 1 : (v - mins[m.key]) / (maxs[m.key] - mins[m.key]);
        score += wNorm[m.key] * norm;
      });
      return { wellId: n.wellId, distanceKm: n.distanceKm, score: round(100 * score, 1), well: n };
    });
    ranked.sort(function (a, b) {
      return b.score - a.score || a.distanceKm - b.distanceKm || (a.wellId < b.wellId ? -1 : a.wellId > b.wellId ? 1 : 0);
    });
    ranked.forEach(function (r, i) { r.rank = i + 1; });
    var n = Math.min(Number(topN), ranked.length);
    var top = ranked.slice(0, n);
    var scoreSum = top.reduce(function (s, r) { return s + r.score; }, 0);
    var share = top.map(function (r) {
      return { wellId: r.wellId, share: scoreSum > 0 ? r.score / scoreSum : 1 / top.length };
    });
    var recommendations = {};
    var missingParams = [];
    PARAM_META.forEach(function (p) {
      var vals = top.map(function (r) { return r.well.frac[p.key]; });
      var hasMissing = vals.some(function (v) { return v === null || v === undefined || isNaN(v); });
      if (hasMissing) {
        recommendations[p.key] = { value: null, min: null, max: null, available: false };
        missingParams.push(p.name);
        return;
      }
      var weighted = 0;
      top.forEach(function (r, i) { weighted += share[i].share * r.well.frac[p.key]; });
      recommendations[p.key] = {
        value: round(weighted, p.digits),
        min: round(Math.min.apply(null, vals), p.digits),
        max: round(Math.max.apply(null, vals), p.digits),
        available: true
      };
    });
    var wText = wv.values.map(function (v) { return (v * 100 / sumW).toFixed(1) + '%'; });
    var ids = top.map(function (r) { return r.wellId; });
    var basis = '效果指标按 初期日产油/90天累计产油/稳产期日产油 权重 ' + wText.join('/') +
      ' 归一化后加权评分，取前 ' + n + ' 名邻井（' + ids.join('、') + '）按其得分权重加权得到推荐值；推荐区间为入选邻井对应参数的最小值至最大值。';
    var effCount = ranked.length;
    var suff = effCount < 3 ? '不足' : effCount <= 5 ? '一般' : '充分';
    return {
      ok: true,
      result: {
        resultId: 'R-' + Date.now() + '-' + Math.floor(Math.random() * 1000),
        generatedAt: nowText(),
        weights: { initialOil: wv.values[0], cumOil: wv.values[1], stableOil: wv.values[2] },
        normalizedWeights: wText,
        topN: n,
        effectiveSampleCount: effCount,
        sampleSufficiency: suff,
        selectedNeighbors: ids,
        weightShares: share,
        ranking: ranked.map(function (r) { return { wellId: r.wellId, rank: r.rank, score: r.score, distanceKm: r.distanceKm }; }),
        recommendations: recommendations,
        missingParams: missingParams,
        basis: basis
      }
    };
  }

  function defaultAdoptedValues(result) {
    var out = {};
    PARAM_META.forEach(function (p) {
      out[p.key] = result.recommendations[p.key] && result.recommendations[p.key].available ? result.recommendations[p.key].value : null;
    });
    return out;
  }

  global.PF = {
    BASE_DATE: BASE_DATE,
    NEW_WELL: clone(NEW_WELL),
    WINDOW_OPTIONS: clone(WINDOW_OPTIONS),
    PARAM_META: clone(PARAM_META),
    EFFECT_META: clone(EFFECT_META),
    NEIGHBORS: clone(NEIGHBORS),
    DEFAULT_FILTER: clone(DEFAULT_FILTER),
    DEFAULT_WEIGHTS: clone(DEFAULT_WEIGHTS),
    DEFAULT_TOP_N: DEFAULT_TOP_N,
    clone: clone,
    round: round,
    fmt: fmt,
    fmtMetric: fmtMetric,
    nowText: nowText,
    windowStart: windowStart,
    isScorable: isScorable,
    filterNeighbors: filterNeighbors,
    getSelected: getSelected,
    validateWeights: validateWeights,
    compute: compute,
    defaultAdoptedValues: defaultAdoptedValues
  };
})(typeof window !== 'undefined' ? window : globalThis);
