/* Dashboard charts: risk doughnut + live sensor trends */
(function () {
  // ---- risk doughnut ----
  const riskEl = document.getElementById('riskChart');
  if (riskEl && window.Chart) {
    new Chart(riskEl, {
      type: 'doughnut',
      data: {
        labels: ['Normal', 'Warning', 'High risk', 'No data yet'],
        datasets: [{
          data: [RISK['Normal'] || 0, RISK['Warning'] || 0,
                 RISK['High risk'] || 0, RISK['Unknown'] || 0],
          backgroundColor: ['#2dd4a7', '#ffb020', '#ff5c5c', '#64748b'],
          borderColor: '#121c30', borderWidth: 3,
        }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { position: 'bottom', labels: { color: '#e6edf7', boxWidth: 12 } } },
      },
    });
  }

  // ---- live trends from simulation snapshot ----
  const machines = (SIM && SIM.machines) || [];
  const select = document.getElementById('trendMachine');
  const note = document.getElementById('trendNote');

  function drawTrends() {
    if (!select) return;
    let m = machines.find(x => x.equipment_id === select.value) || machines[0];
    // auto-follow a machine that actually has streamed history
    if (m && (!m.history || !m.history.length)) {
      const withData = machines.find(x => x.history && x.history.length);
      if (withData) {
        m = withData;
        select.value = m.equipment_id;
      }
    }
    if (!m) return;
    const hist = m.history || [];
    if (!hist.length) {
      if (note) note.textContent = 'no history yet — start the simulation to stream data';
      window.chartLine('trendChart', [], []);
      return;
    }
    const labels = hist.map(h => (h.ts || '').slice(11, 19));
    window.chartLine('trendChart', labels, [
      { label: 'Temperature °C', data: hist.map(h => h.temperature), borderColor: '#ff5c5c', backgroundColor: 'rgba(255,92,92,.15)', fill: true },
      { label: 'Vibration mm/s', data: hist.map(h => h.vibration), borderColor: '#ffb020', backgroundColor: 'transparent' },
      { label: 'Current A', data: hist.map(h => h.current), borderColor: '#35b7a0', backgroundColor: 'transparent' },
    ]);
    if (note) note.textContent = `${hist.length} points · ${m.status} · ${m.scenario_name}`;
  }

  if (select) {
    select.addEventListener('change', drawTrends);
    drawTrends();

    // live refresh every 4 s while the simulator is streaming
    setInterval(async () => {
      const r = await window.api('/api/simulation/status?points=60');
      if (!r.ok) return;
      const machinesNew = r.data.machines || [];
      machines.length = 0;
      machinesNew.forEach(m => machines.push(m));
      drawTrends();
    }, 4000);
  }
})();
