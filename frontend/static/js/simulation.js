/* Live simulation page: controls + charts + verdict + alerts (1.5 s polling). */
(function () {
  const machineSel = document.getElementById('simMachine');
  const scenarioSel = document.getElementById('simScenario');
  if (!machineSel || !scenarioSel) return;

  const scenarioDesc = document.getElementById('scenarioDesc');
  let scenarios = [];

  // ------------------------------------------------------------- controls
  document.querySelectorAll('[data-action]').forEach(btn => {
    btn.addEventListener('click', async () => {
      const action = btn.dataset.action;
      const body = { equipment_id: machineSel.value };
      if (action === 'start' || action === 'scenario') body.scenario = scenarioSel.value;
      if (action !== 'speed' && action !== 'interval') {
        btn.disabled = true;
        const original = btn.innerHTML;
        btn.innerHTML = '<span class="spinner"></span>';
        const r = await window.api(`/api/simulation/${action}`, { method: 'POST', body: JSON.stringify(body) });
        btn.disabled = false;
        btn.innerHTML = original;
        if (!r.ok) alert(r.data.error || 'Action failed');
        await refresh();
      }
    });
  });

  document.querySelectorAll('#speedRow [data-speed]').forEach(btn => {
    btn.addEventListener('click', async () => {
      await window.api('/api/simulation/speed', {
        method: 'POST', body: JSON.stringify({ speed: parseFloat(btn.dataset.speed) }),
      });
      document.getElementById('simSpeed').textContent = btn.dataset.speed + '×';
      document.querySelectorAll('#speedRow [data-speed]').forEach(b =>
        b.classList.toggle('btn-primary', b === btn));
    });
  });

  scenarioSel.addEventListener('change', async () => {
    const sc = scenarios.find(s => s.key === scenarioSel.value);
    if (scenarioDesc && sc) scenarioDesc.textContent = sc.description;
    // apply scenario live if the machine is already running
    const st = await window.api('/api/simulation/status?points=1');
    if (st.ok) {
      const m = st.data.machines.find(x => x.equipment_id === machineSel.value);
      if (m && m.status === 'running') {
        await window.api('/api/simulation/scenario', {
          method: 'POST',
          body: JSON.stringify({ equipment_id: machineSel.value, scenario: scenarioSel.value }),
        });
      }
    }
  });
  machineSel.addEventListener('change', refresh);

  // --------------------------------------------------------------- render
  function drawChart(canvasId, hist, field, label, color, fill) {
    window.chartLine(canvasId, hist.map(h => (h.ts || '').slice(11, 19)), [{
      label, data: hist.map(h => h[field]), borderColor: color,
      backgroundColor: fill ? color.replace(')', ',.12)').replace('rgb', 'rgba') : 'transparent',
      fill: !!fill,
    }], { beginAtZero: field === 'vibration' });
  }

  async function refresh() {
    const r = await window.api('/api/simulation/status?points=120');
    if (!r.ok) return;
    const data = r.data;
    scenarios = data.scenarios || scenarios;

    const statusText = document.getElementById('simStatusText');
    const tickEl = document.getElementById('simTick');
    const intervalEl = document.getElementById('simInterval');
    const speedEl = document.getElementById('simSpeed');
    if (statusText) {
      statusText.textContent = data.status;
      const card = document.getElementById('simStatusCard');
      card.className = 'stat ' + (data.status === 'running' ? 'ok' : (data.status === 'paused' ? 'warn' : ''));
    }
    if (tickEl) tickEl.textContent = 'speed ' + data.speed + '×';
    if (intervalEl) intervalEl.textContent = Number(data.interval_s).toFixed(1);
    if (speedEl) speedEl.textContent = data.speed + '×';

    const m = (data.machines || []).find(x => x.equipment_id === machineSel.value);
    if (!m) return;

    // machine badges for all units
    const badges = document.getElementById('machineBadges');
    if (badges) {
      badges.innerHTML = data.machines.map(x =>
        `<span class="badge ${x.status === 'running' ? 'running' : 'neutral'}"
               title="${x.name}">${x.equipment_id} · ${x.status}</span>`).join(' ');
    }

    const hist = m.history || [];
    drawChart('chartTemp', hist, 'temperature', 'Temperature °C', '#ff5c5c', true);
    drawChart('chartVib', hist, 'vibration', 'Vibration mm/s', '#ffb020', false);
    drawChart('chartCur', hist, 'current', 'Current A', '#4da3ff', false);

    // score chart
    const ph = m.prediction_history || [];
    window.chartLine('chartScore', ph.map(p => (p.ts || '').slice(11, 19)), [{
      label: 'Model failure score', data: ph.map(p => p.score),
      borderColor: '#a78bfa', backgroundColor: 'rgba(167,139,250,.15)', fill: true,
    }], { beginAtZero: true });

    // verdict
    const last = ph[ph.length - 1];
    const predEl = document.getElementById('simPred');
    const metaEl = document.getElementById('simPredMeta');
    if (last && predEl) {
      predEl.textContent = last.prediction || '—';
      metaEl.textContent = `score ${last.score != null ? Number(last.score).toFixed(3) : '—'} · risk ${last.risk || '—'} · tick ${m.tick} · ${m.scenario_name}`;
      predEl.style.color = (last.prediction || '').startsWith('Failure') ? '#ff9494' : '#6ee7c5';
    }

    // alerts for this machine
    const ar = await window.api(`/api/alerts?limit=40`);
    const box = document.getElementById('simAlerts');
    if (ar.ok && box) {
      const mine = ar.data.alerts.filter(a => a.equipment_id === machineSel.value).slice(0, 5);
      box.innerHTML = mine.length
        ? mine.map(a => `<div style="border-left:3px solid ${a.severity === 'critical' ? '#ff5c5c' : '#ffb020'};
            padding:6px 10px; margin-bottom:6px; background:rgba(255,255,255,.03); border-radius:6px;">
            <span class="mono tiny muted">${a.alert_id}</span>
            <div class="tiny">${a.message}</div></div>`).join('')
        : '<span class="muted">No alerts yet for this machine.</span>';
    }
  }

  // init scenario description
  (async () => {
    const r = await window.api('/api/simulation/status?points=1');
    if (r.ok) {
      scenarios = r.data.scenarios || [];
      const sc = scenarios.find(s => s.key === scenarioSel.value);
      if (scenarioDesc && sc) scenarioDesc.textContent = sc.description;
    }
    refresh();
  })();
  setInterval(refresh, 1500);
})();
