/* Failure prediction page: submit form, load samples, render result. */
(function () {
  const form = document.getElementById('predictForm');
  if (!form) return;

  const fill = (data) => {
    const map = {
      temperature: 'f_temp', process_temperature: 'f_proc',
      rotational_speed: 'f_rpm', torque: 'f_torque', tool_wear: 'f_wear',
      vibration: 'f_vib', current: 'f_cur', humidity: 'f_hum',
    };
    Object.entries(map).forEach(([k, id]) => {
      const el = document.getElementById(id);
      if (el) el.value = (data[k] !== undefined && data[k] !== null) ? data[k] : '';
    });
    if (data.type) document.getElementById('f_type').value = data.type;
  };

  const s = window.SAMPLES || {};
  const btnNormal = document.getElementById('sampleNormal');
  const btnFailure = document.getElementById('sampleFailure');
  const btnBrief = document.getElementById('sampleBrief');
  const btnEquip = document.getElementById('sampleEquip');
  if (btnNormal && s.dataset_normal) btnNormal.addEventListener('click', () => fill(s.dataset_normal));
  if (btnFailure && s.dataset_failure) btnFailure.addEventListener('click', () => fill(s.dataset_failure));
  if (btnBrief && s.brief_example) btnBrief.addEventListener('click', () => fill(s.brief_example));
  if (btnEquip) btnEquip.addEventListener('click', async () => {
    const r = await window.api('/api/equipment');
    if (!r.ok) return;
    const e = r.data.equipment.find(x => x.id === btnEquip.dataset.equip);
    const rd = e && e.latest_reading;
    if (!rd) { alert('No readings recorded for this unit yet — start the simulation first.'); return; }
    fill({
      temperature: rd.temperature_c, process_temperature: rd.process_temperature_c,
      rotational_speed: rd.rotational_speed_rpm, torque: rd.torque_nm,
      tool_wear: rd.tool_wear_min, vibration: rd.vibration_mm_s,
      current: rd.current_a, humidity: rd.humidity_pct,
    });
    document.getElementById('f_equip').value = e.id;
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('predictBtn');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Scoring with the model…';

    const payload = {};
    new FormData(form).forEach((v, k) => {
      if (k === 'csrf_token') return;
      if (v === '') return;
      payload[k] = ['temperature', 'process_temperature', 'rotational_speed',
        'torque', 'tool_wear', 'vibration', 'current', 'humidity'].includes(k)
        ? parseFloat(v) : v;
    });

    let r;
    try {
      r = await window.api('/api/predict', { method: 'POST', body: JSON.stringify(payload) });
    } catch (err) {
      r = { ok: false, data: { error: 'Network error: ' + err } };
    }
    btn.disabled = false;
    btn.innerHTML = '▶ Run Prediction';

    const empty = document.getElementById('resultEmpty');
    const body = document.getElementById('resultBody');
    if (!r.ok) {
      empty.style.display = '';
      empty.innerHTML = `<div class="big">⚠️</div><strong>Input error:</strong> ${r.data.error || 'prediction failed'}`;
      body.style.display = 'none';
      return;
    }
    const d = r.data;
    empty.style.display = 'none';
    body.style.display = '';

    document.getElementById('rPrediction').textContent = d.prediction;
    document.getElementById('rPrediction').style.color = d.failure ? '#ff9494' : '#6ee7c5';
    document.getElementById('rMeta').textContent =
      `${d.model.algorithm} · decision threshold ${d.model.threshold}`;
    document.getElementById('rScore').textContent = d.score.toFixed(4);
    document.getElementById('rRisk').innerHTML =
      `<span class="badge ${d.risk_key === 'high' ? 'high' : (d.risk_key === 'warning' ? 'warning' : 'normal')}">${d.risk_level}</span>`;
    document.getElementById('rEquip').textContent = d.equipment_id;
    document.getElementById('rModel').textContent = `${d.model.name} v${d.model.version} (${d.model.algorithm})`;
    document.getElementById('rTime').textContent = d.timestamp.slice(0, 19).replace('T', ' ') + ' UTC';
    document.getElementById('rSource').textContent = d.source +
      (d.simulated_input ? ' (simulated/manual input)' : '');

    const warn = document.getElementById('rWarnings');
    warn.innerHTML = (d.warnings && d.warnings.length)
      ? d.warnings.map(w => `<li>${w}</li>`).join('')
      : '<li class="muted">none — all model fields supplied</li>';
    document.getElementById('rDisclaimer').textContent = d.disclaimer;

    const stat = document.getElementById('resultStat');
    stat.className = 'stat ' + (d.failure ? 'bad' : (d.risk_key === 'warning' ? 'warn' : 'ok'));
  });
})();
