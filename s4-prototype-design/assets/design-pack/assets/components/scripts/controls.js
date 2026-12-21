/* Jura 公共表单与选择控件。页面监听 change / click 更新业务数据。 */
(function () {
  'use strict';
  function groupItems(item) {
    var group = item.closest('[role="tablist"], [role="radiogroup"]');
    if (!group) return [];
    return Array.from(group.querySelectorAll('[role="' + item.getAttribute('role') + '"]')).filter(function (el) {
      return !el.disabled && el.getAttribute('aria-disabled') !== 'true' && el.closest('[role="tablist"], [role="radiogroup"]') === group && !el.closest('[hidden]');
    });
  }
  function selectItem(item) {
    var tab = item.getAttribute('role') === 'tab';
    groupItems(item).forEach(function (el) {
      var on = el === item;
      el.setAttribute(tab ? 'aria-selected' : 'aria-checked', String(on));
      el.classList.toggle('is-active', on);
      el.tabIndex = on ? 0 : -1;
      var panel = tab && document.getElementById(el.getAttribute('aria-controls'));
      if (panel && panel.getAttribute('role') === 'tabpanel') panel.hidden = !on;
    });
  }
  function disabled(el) {
    return el && el.closest('button:disabled, [aria-disabled="true"], button[aria-busy="true"]');
  }
  document.addEventListener('click', function (e) {
    if (disabled(e.target)) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);
  document.addEventListener('click', function (e) {
    var el = e.target.closest('button, [role="switch"], [role="tab"], [role="radio"]');
    if (!el || e.defaultPrevented) return;
    if (el.matches('.jura-switch')) {
      var on = el.getAttribute('aria-checked') !== 'true';
      el.setAttribute('aria-checked', String(on));
      el.classList.toggle('jura-switch--off', !on);
      var label = el.querySelector('.jura-switch__text');
      if (label) label.textContent = on ? '开启' : '关闭';
      el.dispatchEvent(new Event('change', {bubbles:true}));
    } else if (el.matches('[role="tab"], [role="radio"]')) {
      selectItem(el);
    } else if (el.matches('[data-jura-collapse]')) {
      var box = el.closest('.jura-collapse');
      var open = box.classList.toggle('is-open');
      el.setAttribute('aria-expanded', String(open));
      box.querySelector('.jura-collapse__body').hidden = !open;
    } else if (el.matches('[data-jura-chip]')) {
      el.setAttribute('aria-pressed', String(el.getAttribute('aria-pressed') !== 'true'));
      el.dispatchEvent(new Event('change', {bubbles:true}));
    }
  });
  document.addEventListener('keydown', function (e) {
    var el = e.target;
    if (e.defaultPrevented || e.isComposing || disabled(el)) return;
    if (el.matches('[role="switch"]:not(button)') && ['Enter',' '].includes(e.key)) {
      e.preventDefault(); el.click(); return;
    }
    if (!el.matches('[role="tab"],[role="radio"]')) return;
    var items = groupItems(el);
    if (!items.length) return;
    var i = items.indexOf(el);
    var group = el.closest('[role="tablist"],[role="radiogroup"]');
    var vertical = group.getAttribute('aria-orientation') === 'vertical';
    var radio = el.getAttribute('role') === 'radio';
    if (e.key === 'Home') i = 0;
    else if (e.key === 'End') i = items.length - 1;
    else if ((!vertical && e.key === 'ArrowRight') || ((vertical || radio) && e.key === 'ArrowDown')) i++;
    else if ((!vertical && e.key === 'ArrowLeft') || ((vertical || radio) && e.key === 'ArrowUp')) i--;
    else return;
    e.preventDefault();
    var next = items[(i + items.length) % items.length];
    next.focus(); next.click();
  });
  document.addEventListener('input', function (e) {
    var el = e.target;
    if (!el.matches('[data-jura-count]')) return;
    var counter = el.closest('.jura-field').querySelector('.jura-counter');
    if (counter) counter.textContent = el.value.length + ' / ' + el.maxLength;
  });
})();

(function () {
  document.addEventListener('click', function (event) {
    var button = event.target.closest('[data-file-pick]');
    if (button && !button.disabled) button.nextElementSibling.click();
  });
  document.addEventListener('dragover', function (event) {
    if (event.target.closest('[data-file-pick]')) event.preventDefault();
  });
  document.addEventListener('drop', function (event) {
    var button = event.target.closest('[data-file-pick]');
    if (!button) return;
    event.preventDefault();
    if (!button.disabled) update(button, event.dataTransfer.files);
  });
  document.addEventListener('change', function (event) {
    if (event.target.matches('[data-picked-file]')) {
      if (event.target.files.length) update(event.target.previousElementSibling, event.target.files);
      event.target.value = '';
    }
  });
  function update(button, files) {
    var file = files[0];
    var valid = files.length === 1 && /\.docx?$/i.test(file.name);
    var label = button.querySelector('.jura-drop__text');
    label.textContent = valid ? file.name : '请选择一个 .doc 或 .docx 文件';
    button.classList.toggle('is-filled', valid);
    button.setAttribute('aria-invalid', String(!valid));
    button.dispatchEvent(new CustomEvent('jura-file-change', {bubbles:true, detail: valid ? file : null}));
  }
})();

(function () {
  function syncField(el) {
    el.dataset.empty = String(el.value === '');
  }
  function refresh(root) {
    root.querySelectorAll('.jura-select-field select').forEach(syncField);
    root.querySelectorAll('[data-jura-count]').forEach(function (el) {
      var counter = el.closest('.jura-field').querySelector('.jura-counter');
      if (counter) counter.textContent = el.value.length + ' / ' + el.maxLength;
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { refresh(document); });
  else refresh(document);
  document.addEventListener('change', function (e) {
    if (e.target.matches('.jura-select-field select')) syncField(e.target);
  });
  document.addEventListener('reset', function (e) { setTimeout(function () { refresh(e.target); }, 0); });
  document.addEventListener('click', function (e) {
    var reset = e.target.closest('[data-filter-reset]');
    if (!reset) return;
    var bar = reset.closest('.jura-filterbar');
    bar.querySelectorAll('input[type="search"]').forEach(function (el) { el.value = el.defaultValue; });
    bar.querySelectorAll('select').forEach(function (el) {
      var initial = Array.from(el.options).find(function (option) { return option.defaultSelected; });
      el.selectedIndex = initial ? initial.index : 0;
      syncField(el);
    });
    bar.querySelectorAll('[data-jura-chip]').forEach(function (el) { el.setAttribute('aria-pressed','false'); });
    bar.dispatchEvent(new Event('change', {bubbles:true}));
  });
})();

/* 装配在表单和列表中的通用行为，业务请求由调用方接入。 */
(function () {
  function renderGrid(grid, page) {
    var body = grid.querySelector('tbody');
    if (!body) return;
    var rows = Array.from(body.rows);
    var size = Math.max(1, parseInt(grid.dataset.size, 10) || 10);
    var total = Math.ceil(rows.length / size);
    page = Math.min(Math.max(1, page || 1), total || 1);
    grid.dataset.page = String(page);
    rows.forEach(function (row, i) { row.hidden = i < (page-1)*size || i >= page*size; });
    grid.querySelector('[data-prev]').disabled = page <= 1;
    grid.querySelector('[data-next]').disabled = page >= total;
    grid.querySelector('[data-grid-status]').textContent = total ? '第 '+page+' / '+total+' 页，共 '+rows.length+' 条' : '暂无数据';
  }
  function validateRange(root) {
    var inputs = root.querySelectorAll('input[type=date]');
    var invalid = inputs[0].value && inputs[1].value && inputs[0].value > inputs[1].value;
    var message = invalid ? '结束日期不能早于开始日期' : '';
    inputs[1].setCustomValidity(message);
    inputs[1].setAttribute('aria-invalid',String(!!invalid));
    root.querySelector('[role=status]').textContent = message;
  }
  function filterOptions(root) {
    var search = root.querySelector('input'), select = root.querySelector('select');
    var key = search.value.trim().toLowerCase(), matches = 0;
    Array.from(select.options).forEach(function (opt) {
      opt.hidden = !!key && !opt.text.toLowerCase().includes(key);
      if (!opt.hidden) matches++;
    });
    root.querySelector('[role=status]').textContent = matches ? matches+' 个匹配项' : '没有匹配项';
  }
  function updateField(event) {
    var el = event.target, range = el.closest('[data-date-range]'), search = el.closest('[data-search-select]');
    if (range) validateRange(range);
    if (search && el.matches('input')) filterOptions(search);
    if (el.matches('[data-slider]')) el.parentElement.querySelector('output').value = el.value;
  }
  document.addEventListener('input', updateField);
  document.addEventListener('change', updateField);
  document.addEventListener('click', function (event) {
    var btn = event.target.closest('button');
    if (!btn || btn.disabled || event.defaultPrevented) return;
    if (btn.matches('[data-show-secret]')) {
      var input = btn.parentElement.querySelector('input');
      var show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      btn.setAttribute('aria-pressed',String(show));btn.textContent = show ? '隐藏密码' : '显示密码';
    }
    if (btn.matches('[data-retry]')) btn.dispatchEvent(new Event('retry',{bubbles:true}));
    var grid = btn.closest('[data-data-grid]');
    if (!grid) return;
    if (btn.matches('[data-prev],[data-next]')) renderGrid(grid,Number(grid.dataset.page)+(btn.hasAttribute('data-next') ? 1 : -1));
    if (btn.matches('[data-sort]')) {
      var th=btn.closest('th'), body=grid.querySelector('tbody');
      var dir=th.getAttribute('aria-sort')==='ascending' ? -1 : 1;
      grid.querySelectorAll('th[aria-sort]').forEach(function(h){h.removeAttribute('aria-sort');});
      th.setAttribute('aria-sort',dir===1?'ascending':'descending');
      Array.from(body.rows).sort(function(a,b){
        var x=a.cells[th.cellIndex].textContent.trim(),y=b.cells[th.cellIndex].textContent.trim();
        return dir*(btn.dataset.sort==='number' && x && y && Number.isFinite(Number(x)) && Number.isFinite(Number(y)) ? Number(x)-Number(y) : x.localeCompare(y,'zh-CN',{numeric:true}));
      }).forEach(function(row){body.appendChild(row);});
      renderGrid(grid,1);
    }
  });
  function init(root) {
    root.querySelectorAll('[data-data-grid]').forEach(function(grid){renderGrid(grid,1);});
    root.querySelectorAll('[data-date-range]').forEach(validateRange);
    root.querySelectorAll('[data-search-select]').forEach(filterOptions);
    root.querySelectorAll('[data-slider]').forEach(function(el){el.parentElement.querySelector('output').value=el.value;});
  }
  window.JuraEnterprise = {refresh:init};
  document.addEventListener('reset',function(e){setTimeout(function(){init(e.target);},0);});
  if (document.readyState==='loading') document.addEventListener('DOMContentLoaded',function(){init(document);});else init(document);
})();

(function () {
  function populate(root,initial) {
    var selects=root.querySelectorAll('select'), first=selects[0], second=selects[1];
    if (!root._sourceGroups) root._sourceGroups=Array.from(second.querySelectorAll('optgroup')).map(function(g){return g.cloneNode(true);});
    if (initial) {
      first.textContent='';
      root._sourceGroups.forEach(function(g,i){first.add(new Option(g.label,String(i),false,false));});
    }
    second.textContent='';
    var group=root._sourceGroups[first.selectedIndex];
    if (group) Array.from(group.children).forEach(function(opt){second.add(opt.cloneNode(true));});
    second.disabled=!second.options.length;
  }
  function addTag(root) {
    var input=root.querySelector('[data-tag-name]'), value=input.value.trim();
    var status=root.querySelector('[role=status]');
    if (!value) { status.textContent='请先输入标签';return; }
    if (Array.from(root.querySelectorAll('input[type=hidden]')).some(function(i){return i.value===value;})) {status.textContent='该标签已存在';return;}
    var chip=document.createElement('span');chip.className='jura-tag';
    var field=document.createElement('input');field.type='hidden';field.name=input.dataset.tagName;field.value=value;
    var remove=document.createElement('button');remove.type='button';remove.className='jura-icon-btn';remove.textContent='×';remove.setAttribute('aria-label','移除 '+value);
    remove.onclick=function(){chip.remove();status.textContent='已移除 '+value;input.focus();root.dispatchEvent(new Event('change',{bubbles:true}));};
    chip.append(document.createTextNode(value),field,remove);root.querySelector('[data-tag-list]').appendChild(chip);
    input.value='';status.textContent='已添加 '+value;input.focus();root.dispatchEvent(new Event('change',{bubbles:true}));
  }
  document.addEventListener('click',function(e){if(e.target.closest('[data-tag-add]'))addTag(e.target.closest('[data-tags]'));});
  document.addEventListener('keydown',function(e){if(e.key==='Enter'&&!e.isComposing&&e.target.matches('[data-tag-name]')){e.preventDefault();addTag(e.target.closest('[data-tags]'));}});
  document.addEventListener('change',function(e){var root=e.target.closest('[data-cascade]');if(root&&e.target===root.querySelector('select'))populate(root,false);});
  function init(root){root.querySelectorAll('[data-cascade]').forEach(function(c){populate(c,true);});}
  document.addEventListener('reset',function(e){setTimeout(function(){init(e.target);e.target.querySelectorAll('[data-tags]').forEach(function(t){t.querySelector('[data-tag-list]').textContent='';t.querySelector('[role=status]').textContent='';});},0);});
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',function(){init(document);});else init(document);
  var previous=window.JuraEnterprise.refresh;
  window.JuraEnterprise.refresh=function(root){previous(root);root.querySelectorAll('[data-cascade]').forEach(function(c){if(!c._sourceGroups)populate(c,true);});};
})();
