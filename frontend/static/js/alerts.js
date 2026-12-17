/* Alert management: acknowledge / resolve actions + severity filter. */
(function () {
  const sev = document.getElementById('severityFilter');
  if (sev) {
    sev.addEventListener('change', () => {
      const params = new URLSearchParams(location.search);
      if (sev.value === 'all') params.delete('severity'); else params.set('severity', sev.value);
      location.search = params.toString();
    });
  }

  async function act(id, path, rowId) {
    const r = await window.api(`/api/alerts/${id}/${path}`, { method: 'POST', body: '{}' });
    if (!r.ok) { alert(r.data.error || 'Action failed'); return; }
    const badge = document.getElementById(`alert-status-${rowId}`);
    if (badge) {
      badge.textContent = r.data.alert.status;
      badge.className = 'badge ' + (r.data.alert.status === 'new' ? 'warning'
        : (r.data.alert.status === 'acknowledged' ? 'info' : 'normal'));
    }
    // update action buttons
    document.querySelectorAll(`[data-ack="${rowId}"]`).forEach(b => b.disabled = r.data.alert.status !== 'new');
    document.querySelectorAll(`[data-resolve="${rowId}"]`).forEach(b => b.disabled = r.data.alert.status === 'resolved');
  }

  document.querySelectorAll('[data-ack]').forEach(btn =>
    btn.addEventListener('click', () => act(btn.dataset.ack, 'ack', btn.dataset.ack)));
  document.querySelectorAll('[data-resolve]').forEach(btn =>
    btn.addEventListener('click', () => act(btn.dataset.resolve, 'resolve', btn.dataset.resolve)));
})();
