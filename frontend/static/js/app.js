/* Shared UI behaviour: sidebar, flash messages, API helper, status pill. */
(function () {
  const ham = document.getElementById('hamburger');
  const sidebar = document.getElementById('sidebar');
  if (ham && sidebar) {
    ham.addEventListener('click', () => sidebar.classList.toggle('open'));
    document.addEventListener('click', (e) => {
      if (window.innerWidth <= 900 && sidebar.classList.contains('open') &&
          !sidebar.contains(e.target) && e.target !== ham) {
        sidebar.classList.remove('open');
      }
    });
  }

  // auto-hide flash messages
  const flashes = document.getElementById('flashes');
  if (flashes) {
    setTimeout(() => {
      flashes.querySelectorAll('.flash').forEach(f => {
        f.style.transition = 'opacity .4s';
        f.style.opacity = '0';
        setTimeout(() => f.remove(), 450);
      });
    }, 6000);
  }

  // global helpers
  window.api = async function (url, opts = {}) {
    const res = await fetch(url, {
      headers: { 'Content-Type': 'application/json' },
      ...opts,
    });
    let data = null;
    try { data = await res.json(); } catch (e) { data = { status: 'error', error: 'bad response' }; }
    return { ok: res.ok, status: res.status, data };
  };

  // simulation status pill (all pages)
  const pill = document.getElementById('sim-state');
  if (pill) {
    const refresh = async () => {
      try {
        const r = await window.api('/api/simulation/status?points=1');
        if (r.ok) {
          pill.textContent = r.data.status;
          const running = r.data.machines.filter(m => m.status === 'running').length;
          const badge = document.getElementById('sim-pill');
          if (badge) badge.className = 'badge ' + (running ? 'running pulse' : 'neutral');
        }
      } catch (e) { /* server briefly unavailable - keep last state */ }
    };
    refresh();
    setInterval(refresh, 5000);
  }

  // Chart.js global theme
  if (window.Chart) {
    Chart.defaults.color = '#93a4bd';
    Chart.defaults.borderColor = 'rgba(148,163,184,.12)';
    Chart.defaults.font.family = "-apple-system, 'Segoe UI', Roboto, sans-serif";
    Chart.defaults.animation.duration = 350;
  }

  window.chartLine = function (canvasId, labels, datasets, opts = {}) {
    const el = document.getElementById(canvasId);
    if (!el || !window.Chart) return null;
    if (el._chart) { el._chart.destroy(); }
    el._chart = new Chart(el, {
      type: 'line',
      data: { labels, datasets },
      options: {
        responsive: true, maintainAspectRatio: false, animation: false,
        interaction: { mode: 'index', intersect: false },
        plugins: { legend: { labels: { boxWidth: 12, color: '#c9d7ec' } } },
        scales: {
          x: { ticks: { color: '#64748b', maxTicksLimit: 8 },
               grid: { color: 'rgba(148,163,184,.08)' } },
          y: { ticks: { color: '#64748b' },
               grid: { color: 'rgba(148,163,184,.08)' }, beginAtZero: opts.beginAtZero !== false },
        },
        elements: { point: { radius: 0, hitRadius: 6 }, line: { borderWidth: 2, tension: 0.25 } },
      },
    });
    return el._chart;
  };
})();
