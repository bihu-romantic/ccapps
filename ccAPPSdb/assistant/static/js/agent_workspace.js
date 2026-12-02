(() => {
  'use strict';
  const cfg = window.agentWorkspaceConfig;
  const agents = JSON.parse(document.getElementById('agent-definitions').textContent);
  const pages = JSON.parse(document.getElementById('page-definitions').textContent);
  const $ = id => document.getElementById(id);
  const frame = $('business-page');
  const layout = $('layout');
  const preview = $('preview');
  const storageKey = `ccapps-agent-workspace:${cfg.scenario}`;
  const preferredPage = Object.fromEntries(Object.entries(agents).map(([key, value]) => [key, value.default_page]));
  const promptBank = {
    forecast: [
      ['分析当前预测', '请分析当前页面的预测结果，指出误差、缺口或未覆盖需求，并说明数据依据。'],
      ['预测与订单', '请区分预测与确定订单，检查净预测是否合理，并指出需要进一步核对的地方。'],
    ],
    inventory: [
      ['分析库存风险', '请分析当前页面的库存状态，指出缺货、过剩或补货边界问题，并说明数据依据。'],
      ['检查上下游衔接', '请从库存职责出发，检查当前页面与预测、采购、调拨的衔接，区分已有证据和待核查数据。'],
    ],
    supply: [
      ['分析供应缺口', '请分析当前页面的供应建议，指出缺口、过量或状态异常，并说明数据依据。'],
      ['检查计划衔接', '请检查采购、调拨、生产之间的衔接，明确哪些是已有证据，哪些还需要进一步核查。'],
    ],
    schedule: [
      ['分析排产约束', '请分析当前页面的排产与资源情况；若没有生产任务，请明确说明，不要臆造负荷。'],
      ['交期与瓶颈', '请从排产职责出发，检查交期风险和资源瓶颈，区分已排任务与尚未形成生产任务的需求。'],
    ],
    quote: [
      ['分析报价依据', '请分析当前页面的订单/询价，指出成本、交期或数据缺失；没有费率时明确说明，不推测金额。'],
      ['交期可行性', '请从报价职责出发，结合供应与排产可见信息，评估交期可行性，并标明证据边界。'],
    ],
  };
  let agent = 'inventory', page = pages.inventory ? 'inventory' : Object.keys(pages)[0];
  let controller = null, busy = false, previewOpen = false, pageLoaded = false, navHidden = false;
  let configurationOpen = false;
  let taskLimit = 5;
  const histories = new Map();
  const key = () => `${cfg.scenario}:${agent}:${page}`;

  const shellEl = document.querySelector('.shell');
  const composerEl = $('composer');
  function layoutVars() {
    return {
      sidebarWidth: document.documentElement.style.getPropertyValue('--sidebar-width').trim(),
      previewWidth: document.documentElement.style.getPropertyValue('--preview-width').trim(),
      composerHeight: document.documentElement.style.getPropertyValue('--composer-height').trim(),
    };
  }
  function setSidebarWidth(px) {
    document.documentElement.style.setProperty('--sidebar-width', `${Math.round(px)}px`);
  }
  function setPreviewWidth(px) {
    document.documentElement.style.setProperty('--preview-width', `${Math.round(px)}px`);
  }
  function setComposerHeight(px) {
    const height = `${Math.round(px)}px`;
    document.documentElement.style.setProperty('--composer-height', height);
    if (!composerEl) return;
    composerEl.style.setProperty('height', height, 'important');
    composerEl.style.setProperty('flex-basis', height, 'important');
    composerEl.style.setProperty('min-height', height, 'important');
    composerEl.style.setProperty('max-height', 'none', 'important');
  }
  function applyLayout(data) {
    if (data.sidebarWidth) setSidebarWidth(parseFloat(data.sidebarWidth));
    if (data.previewWidth) setPreviewWidth(Math.max(parseFloat(data.previewWidth), layout.getBoundingClientRect().width * 0.6));
    if (data.composerHeight) setComposerHeight(parseFloat(data.composerHeight));
  }
  function loadPersisted() {
    try {
      const raw = sessionStorage.getItem(storageKey);
      if (!raw) return;
      const data = JSON.parse(raw);
      if (data.agent && agents[data.agent]) agent = data.agent;
      if (data.page && pages[data.page]) page = data.page;
      previewOpen = !!data.previewOpen;
      navHidden = !!data.navHidden;
      applyLayout(data);
      Object.entries(data.histories || {}).forEach(([k, rows]) => {
        if (Array.isArray(rows)) histories.set(k, rows.slice(-20));
      });
    } catch (_) { /* ignore */ }
  }
  function persist() {
    const payload = {agent, page, previewOpen, navHidden, histories: {}, ...layoutVars()};
    histories.forEach((rows, k) => { payload.histories[k] = rows.slice(-20); });
    try { sessionStorage.setItem(storageKey, JSON.stringify(payload)); } catch (_) { /* quota */ }
    paintTasks();
  }
  function history() { if (!histories.has(key())) histories.set(key(), []); return histories.get(key()); }
  function titleOf(rows, agentKey, pageKey) {
    const firstUser = (rows || []).find(row => row.role === 'user');
    if (firstUser && firstUser.content) return String(firstUser.content).replace(/\s+/g, ' ').slice(0, 28);
    return `${agents[agentKey]?.name || agentKey} · ${pages[pageKey]?.name || pageKey}`;
  }
  function timeLabel(ts) {
    if (!ts) return '';
    const diff = Date.now() - ts;
    if (diff < 3600000) return '刚刚';
    if (diff < 86400000) return `${Math.max(1, Math.floor(diff / 3600000))}小时前`;
    if (diff < 86400000 * 7) return `${Math.floor(diff / 86400000)}天前`;
    const d = new Date(ts);
    return `${d.getMonth() + 1}月${d.getDate()}日`;
  }
  function taskEntries() {
    const items = [];
    histories.forEach((rows, id) => {
      if (!rows.length) return;
      const [, agentKey, pageKey] = id.split(':');
      const updatedAt = rows[rows.length - 1]?.at || Date.now();
      items.push({id, agentKey, pageKey, rows, title: titleOf(rows, agentKey, pageKey), updatedAt});
    });
    return items.sort((a, b) => b.updatedAt - a.updatedAt);
  }
  function paintTasks() {
    const list = $('task-list');
    const items = taskEntries();
    $('task-count').textContent = String(items.length);
    if (!items.length) {
      list.innerHTML = '<div class="task-empty">还没有任务，发送第一条问题开始。</div>';
      $('view-more-tasks').hidden = true;
      return;
    }
    const shown = items.slice(0, taskLimit);
    list.replaceChildren();
    shown.forEach(item => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'task-item' + (item.id === key() ? ' active' : '');
      button.innerHTML = `<strong title="${esc(item.title)}">${esc(item.title)}</strong><small>${esc(timeLabel(item.updatedAt))}</small>`;
      button.addEventListener('click', () => openTask(item));
      list.appendChild(button);
    });
    $('view-more-tasks').hidden = items.length <= taskLimit;
    $('view-more-tasks').textContent = `查看更多 (${items.length - taskLimit})`;
  }
  function esc(value) {
    return String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  }
  function openTask(item) {
    if (!agents[item.agentKey] || !pages[item.pageKey]) return;
    agent = item.agentKey;
    page = item.pageKey;
    $('agent-choice').value = agent;
    selectPage(page);
    paintExperts();
  }
  function bubble(role, content, error = false) {
    const node = document.createElement('div');
    node.className = `message ${role}${error ? ' error' : ''}`;
    node.textContent = content;
    $('messages').appendChild(node);
    $('messages').scrollTop = $('messages').scrollHeight;
    return node;
  }
  function paintHistory() {
    $('messages').replaceChildren();
    if (history().length) history().forEach(row => bubble(row.role, row.content));
    else {
      const welcome = document.createElement('div'); welcome.className = 'welcome';
      const icon = document.createElement('div'); icon.className = 'welcome-icon'; icon.textContent = '✧';
      const title = document.createElement('h3'); title.textContent = '开始分析';
      const text = document.createElement('p');
      text.textContent = `当前是${agents[agent].name}，结合「${pages[page]?.name || '业务页面'}」。左侧可切换专家、查看任务；右侧可展开业务页。`;
      welcome.append(icon, title, text);
      $('messages').appendChild(welcome);
    }
    paintTasks();
    paintExperts();
  }
  function paintExperts() {
    document.querySelectorAll('[data-agent]').forEach(node => {
      node.classList.toggle('active', node.dataset.agent === agent);
    });
  }
  function paintPrompts() {
    const box = $('suggestions');
    box.replaceChildren();
    (promptBank[agent] || promptBank.inventory).forEach(([label, prompt]) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = label;
      button.disabled = busy;
      button.addEventListener('click', () => sendQuestion(prompt));
      box.appendChild(button);
    });
    const preferred = preferredPage[agent];
    if (preferred && pages[preferred] && preferred !== page) {
      const jump = document.createElement('button');
      jump.type = 'button';
      jump.className = 'suggest-jump';
      jump.textContent = `切换到${pages[preferred].name}`;
      jump.disabled = busy;
      jump.addEventListener('click', () => selectPage(preferred));
      box.appendChild(jump);
    }
  }
  function setPreview(open) {
    previewOpen = open;
    preview.hidden = !open;
    const split = $('split-preview');
    if (split) {
      split.hidden = !open;
      split.style.display = open ? 'block' : 'none';
    }
    layout.classList.toggle('preview-open', open);
    $('toggle-page').textContent = open ? '收起业务页' : '展开业务页';
    if (open && pages[page] && !pageLoaded) {
      frame.src = cfg.prefix + pages[page].path;
      pageLoaded = true;
      $('page-status').textContent = '正在加载页面…';
    }
    persist();
  }
  function bindDrag(handle, onMove, axis) {
    if (!handle) return;
    let active = false;
    const point = ev => {
      if (ev.touches && ev.touches[0]) return ev.touches[0];
      if (ev.changedTouches && ev.changedTouches[0]) return ev.changedTouches[0];
      return ev;
    };
    const move = ev => {
      if (!active) return;
      if (ev.cancelable) ev.preventDefault();
      onMove(point(ev));
    };
    const stop = () => {
      if (!active) return;
      active = false;
      handle.classList.remove('dragging');
      document.body.classList.remove('resizing-col', 'resizing-row');
      document.removeEventListener('mousemove', move, true);
      document.removeEventListener('mouseup', stop, true);
      document.removeEventListener('touchmove', move, true);
      document.removeEventListener('touchend', stop, true);
      document.removeEventListener('touchcancel', stop, true);
      persist();
    };
    const start = event => {
      if (event.type === 'mousedown' && event.button !== 0) return;
      if (event.type === 'touchstart' && event.touches.length !== 1) return;
      event.preventDefault();
      event.stopPropagation();
      active = true;
      handle.classList.add('dragging');
      document.body.classList.add(axis === 'x' ? 'resizing-col' : 'resizing-row');
      document.addEventListener('mousemove', move, true);
      document.addEventListener('mouseup', stop, true);
      document.addEventListener('touchmove', move, {capture: true, passive: false});
      document.addEventListener('touchend', stop, true);
      document.addEventListener('touchcancel', stop, true);
      onMove(point(event));
    };
    handle.addEventListener('mousedown', start);
    handle.addEventListener('touchstart', start, {passive: false});
  }
  function setBusy(value) {
    busy = value;
    $('send').disabled = value;
    $('stop').hidden = !value;
    $('agent-choice').disabled = value;
    $('page-choice').disabled = value;
    $('toggle-page').disabled = value;
    $('nav-new-task').disabled = value;
    if ($('refresh-page')) $('refresh-page').disabled = value;
    paintPrompts();
  }
  function selectPage(value) {
    configurationOpen = false;
    if (!pages[value]) return;
    page = value;
    $('page-choice').value = value;
    const url = cfg.prefix + pages[value].path;
    $('open-page').href = url;
    $('analysis-page').textContent = pages[value].name;
    if (previewOpen) {
      frame.src = url;
      pageLoaded = true;
      $('page-status').textContent = '正在加载页面…';
    } else pageLoaded = false;
    paintHistory(); paintPrompts(); persist();
  }
  function selectAgent(value, initial = false) {
    if (!agents[value]) return;
    agent = value;
    $('agent-choice').value = value;
    paintExperts();
    const related = (agents[value].related_pages || []).filter(key => pages[key]);
    const choice = $('page-choice');
    choice.replaceChildren();
    const addGroup = (title, keys) => {
      if (!keys.length) return;
      const group = document.createElement('optgroup'); group.label = title;
      keys.forEach(key => { const option = document.createElement('option'); option.value = key; option.textContent = pages[key].name; group.appendChild(option); });
      choice.appendChild(group);
    };
    addGroup('主看板', related);
    addGroup('其他看板 · 交叉分析', Object.keys(pages).filter(key => !related.includes(key)));
    if (!initial && related.length) {
      selectPage(related[0]);
      setPreview(true);
      return;
    }
    if (initial) {
      selectPage(page);
      setPreview(previewOpen);
    } else {
      paintHistory(); paintPrompts(); persist();
    }
  }
  function newTask() {
    histories.delete(key());
    persist();
    paintHistory();
    $('question').focus();
  }
  frame.addEventListener('load', () => {
    if (!previewOpen) return;
    try {
      const doc = frame.contentDocument;
      const style = doc.createElement('style');
      style.id = 'ws-embedded-style';
      $('toggle-data').textContent = '显示数据管理';
      style.textContent = '#assistant-panel,#assistant-toggle,#assistant-resize-handle,#assistant-splitter,#assistant-reopen,#activity-bar,#sidebar-panel,#sidebar-overlay{display:none!important}:root{--activity-bar-width:0px!important;--sidebar-open:0px!important}body{padding-left:0!important;padding-right:0!important}#assistant-main-wrapper{min-width:0!important;width:100%!important}';
      doc.head.appendChild(style);
      applyNavState();
      $('page-status').textContent = doc.title.includes('登录') || doc.querySelector('input[name="password"]') ? '请先登录当前场景' : '页面已加载';
    } catch (_) {
      $('page-status').textContent = '无法读取页面内容';
    }
  });
  function applyNavState() {
    try {
      const doc = frame.contentDocument;
      let style = doc.getElementById('ws-hide-nav');
      if (navHidden) {
        if (!style) {
          style = doc.createElement('style');
          style.id = 'ws-hide-nav';
          doc.head.appendChild(style);
        }
        style.textContent = '#top-bar,#breadcrumbs-container{display:none!important}';
      } else if (style) {
        style.remove();
      }
    } catch (_) { /* iframe 尚未就绪 */ }
  }
  function visibleContext() {
    if (configurationOpen) return '当前展示模型配置，配置内容不作为业务分析数据。';
    if (!previewOpen || !pageLoaded) return '业务页未展开，仅使用服务器场景数据库快照。';
    try {
      const doc = frame.contentDocument;
      const selection = doc.getSelection()?.toString() || '';
      const rows = Array.from(doc.querySelectorAll('[aria-selected="true"],tr.ui-state-highlight,.selected')).map(row => row.innerText).join('\n');
      const root = doc.querySelector('#content-main') || doc.querySelector('#content') || doc.body;
      return `实际页面地址：${frame.contentWindow.location.pathname}\n页面标题：${doc.title}\n选中文本：${selection}\n选中记录：${rows}\n页面可见内容：\n${root.innerText}`.slice(0, 12000);
    } catch (_) {
      return '无法获取页面可见内容，使用服务器场景数据库快照。';
    }
  }
  function parseSseData(raw) {
    try { return JSON.parse(raw); }
    catch (_) { return raw; }
  }
  async function sendQuestion(question) {
    if (busy || !page || !question.trim()) return;
    if (!history().length) $('messages').replaceChildren();
    const previous = history().slice(-8), currentHistory = history();
    const now = Date.now();
    bubble('user', question);
    currentHistory.push({role: 'user', content: question, at: now});
    $('question').value = '';
    persist();
    const answer = bubble('assistant', '正在分析…');
    let result = '', failed = false;
    controller = new AbortController();
    setBusy(true);
    try {
      const res = await fetch(`${cfg.prefix}/assistant/workspace/analyze/`, {
        method: 'POST', signal: controller.signal,
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]').value},
        body: JSON.stringify({agent, page, message: question, history: previous, visible_context: visibleContext()})
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.error || `请求失败（${res.status}）`);
      }
      const reader = res.body.getReader(), decoder = new TextDecoder();
      let pending = '';
      const consume = block => {
        const lines = block.split('\n');
        const event = lines.find(line => line.startsWith('event:'))?.slice(6).trim();
        const raw = lines.filter(line => line.startsWith('data:')).map(line => line.slice(5).trimStart()).join('\n');
        if (!raw) return;
        const value = parseSseData(raw);
        if (event === 'text') { result += typeof value === 'string' ? value : String(value ?? ''); answer.textContent = result; }
        if (event === 'error') {
          failed = true;
          answer.textContent = (value && value.error) || String(value);
          answer.classList.add('error');
        }
        if (event === 'mcp_tool') $('model-state').textContent = `● 调用 ${value.service} / ${value.tool}`;
        if (event === 'mcp_confirm') {
          const approved = window.confirm(`远程工具调用需要确认\n服务：${value.service}\n工具：${value.tool}\n参数：${JSON.stringify(value.arguments)}\n是否执行？`);
          fetch(`${cfg.prefix}/assistant/connectors/confirm/`, {
            method:'POST', headers:{'Content-Type':'application/json','X-CSRFToken':document.querySelector('[name=csrfmiddlewaretoken]').value},
            body:JSON.stringify({id:value.id,approved})
          }).catch(() => { $('model-state').textContent = '确认发送失败，本次调用将超时取消'; });
        }
        if (event === 'context' && value && typeof value === 'object') {
          $('model-state').textContent = `● ${value.agent}分析中 · ${Math.min(value.sample_limit, value.total_records)}/${value.total_records}`;
        }
        $('messages').scrollTop = $('messages').scrollHeight;
      };
      while (true) {
        const {value, done} = await reader.read();
        pending += decoder.decode(value || new Uint8Array(), {stream: !done}).replace(/\r\n/g, '\n');
        let split;
        while ((split = pending.indexOf('\n\n')) >= 0) {
          consume(pending.slice(0, split));
          pending = pending.slice(split + 2);
        }
        if (done) { if (pending.trim()) consume(pending); break; }
      }
      if (!result && !failed) throw new Error('模型未返回分析内容');
    } catch (error) {
      failed = true;
      answer.textContent = error.name === 'AbortError' ? (result || '已停止分析') : error.message;
      if (error.name !== 'AbortError') answer.classList.add('error');
    } finally {
      if (result && !failed) currentHistory.push({role: 'assistant', content: result, at: Date.now()});
      else currentHistory.pop();
      persist();
      setBusy(false);
      controller = null;
      $('model-state').textContent = failed ? '○ 分析未完成，可重试' : '● 分析完成';
    }
  }

  $('agent-choice').addEventListener('change', event => selectAgent(event.target.value));
  $('page-choice').addEventListener('change', event => selectPage(event.target.value));
  const scenarioChoice = $('scenario-choice');
  if (scenarioChoice) {
    scenarioChoice.addEventListener('change', () => {
      if (scenarioChoice.value) window.location.assign(scenarioChoice.value);
    });
  }
  $('open-mcp-config').addEventListener('click', () => {
    configurationOpen = true; pageLoaded = true; setPreview(true);
    const url = cfg.prefix + '/assistant/connectors/';
    frame.src = url; $('analysis-page').textContent = 'MCP 连接器';
    $('open-page').href = url; $('page-status').textContent = '正在加载配置…';
  });
  $('open-model-config').addEventListener('click', () => {
    configurationOpen = true;
    pageLoaded = true;
    setPreview(true);
    const url = cfg.prefix + '/assistant/configuration/';
    frame.src = url;
    $('analysis-page').textContent = '模型配置';
    $('open-page').href = url;
    $('page-status').textContent = '正在加载配置…';
  });
  $('toggle-page').addEventListener('click', () => setPreview(!previewOpen));
  $('close-page').addEventListener('click', () => setPreview(false));
  $('refresh-page').addEventListener('click', () => {
    if (!previewOpen) setPreview(true);
    else if (frame.contentWindow) frame.contentWindow.location.reload();
  });
  $('toggle-data').addEventListener('click', () => {
    const doc = frame.contentDocument;
    if (!doc) return;
    const style = doc.getElementById('ws-embedded-style');
    if (!style) return;
    const show = $('toggle-data').textContent === '显示数据管理';
    doc.documentElement.classList.toggle('ws-show-data', show);
    let override = doc.getElementById('ws-data-override');
    if (show) {
      if (!override) { override = doc.createElement('style'); override.id = 'ws-data-override'; doc.head.appendChild(override); }
      override.textContent = 'html.ws-show-data #activity-bar{display:flex!important}html.ws-show-data #sidebar-panel{display:flex!important}html.ws-show-data{--activity-bar-width:48px!important;--sidebar-open:260px!important}html.ws-show-data body{padding-left:308px!important}';
      const icon = doc.querySelector('#activity-bar .activity-icon.has-panel');
      if (icon && !icon.classList.contains('active')) icon.click();
    } else if (override) override.remove();
    $('toggle-data').textContent = show ? '隐藏数据管理' : '显示数据管理';
  });
  const toggleNav = $('toggle-nav');
  if (toggleNav) {
    toggleNav.addEventListener('click', () => {
      navHidden = !navHidden;
      toggleNav.textContent = navHidden ? '显示导航' : '隐藏导航';
      applyNavState();
      persist();
    });
  }
  document.querySelectorAll('[data-capability]').forEach(button => button.addEventListener('click', () => {
    const selected = button.dataset.capability;
    $('capability-panel').hidden = false;
    document.querySelectorAll('[data-capability-content]').forEach(panel => panel.hidden = panel.dataset.capabilityContent !== selected);
    document.querySelectorAll('[data-capability]').forEach(item => item.querySelector('span').textContent = item === button ? '✓' : '');
    button.closest('details').open = false;
  }));
  document.querySelectorAll('#capability-panel [data-agent]').forEach(button => button.addEventListener('click', () => { if (!busy) selectAgent(button.dataset.agent); }));
  $('connector-model').addEventListener('click', () => $('open-model-config').click());
  document.querySelectorAll('[data-capability-action]').forEach(button => button.addEventListener('click', () => {
    $('question').value = button.dataset.capabilityAction === 'links' ? '请检查当前看板与上下游业务的衔接，并说明数据依据。' : '请分析当前看板，指出关键问题并说明数据依据。';
    $('question').focus();
  }));
  $('nav-new-task').addEventListener('click', newTask);
  $('nav-library').addEventListener('click', () => {
    sendQuestion('请根据当前智能体职责，说明分析时可用的数据来源、样本限制，以及还缺少哪些资料。');
  });
  $('nav-more').addEventListener('click', () => {
    window.open(`${cfg.prefix}/assistant/configuration/`, '_blank');
  });
  $('view-more-tasks').addEventListener('click', () => {
    taskLimit += 7;
    paintTasks();
  });
  $('chat-form').addEventListener('submit', event => { event.preventDefault(); sendQuestion($('question').value); });
  $('question').addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      sendQuestion(event.target.value);
    }
  });
  $('stop').addEventListener('click', () => controller?.abort());

  bindDrag($('split-sidebar'), ev => {
    setSidebarWidth(Math.min(420, Math.max(180, ev.clientX)));
  }, 'x');
  bindDrag($('split-preview'), ev => {
    const box = shellEl.getBoundingClientRect();
    setPreviewWidth(Math.min(box.width * 0.72, Math.max(280, box.right - ev.clientX)));
  }, 'x');
  bindDrag($('split-composer'), ev => {
    const chat = document.querySelector('.chat').getBoundingClientRect();
    const maxH = Math.min(Math.floor(window.innerHeight * 0.55), Math.floor(chat.height * 0.7));
    setComposerHeight(Math.min(maxH, Math.max(140, chat.bottom - ev.clientY)));
  }, 'y');

  loadPersisted();
  if (toggleNav) toggleNav.textContent = navHidden ? '显示导航' : '隐藏导航';
  if (!document.documentElement.style.getPropertyValue('--composer-height')) {
    setComposerHeight(168);
  }
  selectAgent(agent, true);
})();
