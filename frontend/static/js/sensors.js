/* Sensor monitoring page: live value cards + trend chart (2 s polling). */
(function () {
  const select = document.getElementById('sensorSelect');
  if (!select) return;

  const ids = ['vTemp', 'vProc', 'vVib', 'vCur', 'vHum', 'vRpm', 'vTq', 'vWear'];
  const fmt = (v, d = 1) => (v === null || v === undefined) ? '—' : Number(v).toFixed(d);

  let chart = null;

  async function refresh() {
    const r = await window.api('/api/simulation/status?points=80');
    if (!r.ok) return;
    const data = r.data;
    const m = (data.machines || []).find(x => x.equipment_id === select.value);
    const stateEl = document.getElementById('sensorState');
    if (!m) return;

    if (stateEl) {
      stateEl.textContent = `${m.status} · ${m.scenario_name}`;
      stateEl.className = 'badge ' + (m.status === 'running' ? 'running' : 'neutral');
    }
    const rd = m.last_reading;
    const set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
    if (rd) {
      set('vTemp', fmt(rd.temperature, 1));
      set('vProc', fmt(rd.process_temperature, 1));
      set('vVib', fmt(rd.vibration, 2));
      set('vCur', fmt(rd.current, 1));
      set('vHum', fmt(rd.humidity, 0));
      set('vRpm', fmt(rd.rotational_speed, 0));
      set('vTq', fmt(rd.torque, 1));
      set('vWear', fmt(rd.tool_wear, 0));
    }

    // latest model verdict
    const ph = m.prediction_history || [];
    const last = ph[ph.length - 1];
    const predEl = document.getElementById('vPred');
    const scoreEl = document.getElementById('vScore');
    const card = document.getElementById('verdictCard');
    if (last && predEl) {
      predEl.textContent = last.prediction || '—';
      scoreEl.textContent = `score ${last.score != null ? Number(last.score).toFixed(3) : '—'} · risk ${last.risk || '—'} · ${last.ts ? last.ts.slice(11, 19) : ''}`;
      if (card) {
        card.className = 'stat ' + (last.prediction && last.prediction.startsWith('Failure') ? 'bad'
          : (last.risk === 'Warning' ? 'warn' : 'ok'));
      }
    }

    // trend chart
    const hist = m.history || [];
    const labels = hist.map(h => (h.ts || '').slice(11, 19));
    chart = window.chartLine('sensorChart', labels, [
      { label: 'Temperature °C', data: hist.map(h => h.temperature), borderColor: '#ff5c5c', backgroundColor: 'rgba(255,92,92,.12)', fill: true },
      { label: 'Vibration mm/s', data: hist.map(h => h.vibration), borderColor: '#ffb020' },
      { label: 'Current A', data: hist.map(h => h.current), borderColor: '#4da3ff' },
    ], { beginAtZero: false }) || chart;
  }

  select.addEventListener('change', refresh);
  refresh();
  setInterval(refresh, 2000);
})();
