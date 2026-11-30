const rows = document.getElementById('reservationRows');
const alertBox = document.getElementById('reservationAlert');
const statusLabels = { CONFIRMED: 'Đã xác nhận', CHECKED_IN: 'Đã check-in', CANCELLED_EXPIRED: 'Hủy do quá hạn', COMPLETED: 'Hoàn thành', CANCELLED: 'Đã hủy' };
const badgeClasses = { CONFIRMED: 'text-bg-primary', CHECKED_IN: 'text-bg-success', CANCELLED_EXPIRED: 'text-bg-danger', COMPLETED: 'text-bg-secondary', CANCELLED: 'text-bg-light' };

async function loadReservations() {
  hideAlert(alertBox);
  try {
    const items = await apiFetch('/reservations/me');
    if (!items.length) { rows.innerHTML = '<tr><td class="text-center text-secondary py-5" colspan="4">Bạn chưa có lượt đặt nào.</td></tr>'; return; }
    rows.innerHTML = items.map((item) => `<tr>
      <td class="fw-semibold">${escapeHtml(item.room_name)}<div class="small text-secondary">#${item.id}</div>${item.resources?.length ? `<div class="small text-secondary">Thiết bị: ${item.resources.map((resource) => `${escapeHtml(resource.name)} × ${resource.quantity}`).join(', ')}</div>` : ''}</td>
      <td>${formatCampusDateTime(item.start_time)}<div class="small text-secondary">đến ${formatCampusDateTime(item.end_time)}</div></td>
      <td><span class="badge ${badgeClasses[item.status] || 'text-bg-secondary'}">${statusLabels[item.status] || item.status}</span></td>
      <td class="text-end text-nowrap">${item.status === 'CONFIRMED' ? `<a class="btn btn-sm btn-outline-primary me-1" href="/qr/${item.id}/">Xem vé QR</a><button class="btn btn-sm btn-outline-danger" data-cancel="${item.id}">Hủy</button>` : '—'}</td>
    </tr>`).join('');
    rows.querySelectorAll('[data-cancel]').forEach((button) => button.addEventListener('click', async () => {
      if (!window.confirm('Bạn chắc chắn muốn hủy lượt đặt này?')) return;
      button.disabled = true;
      try { await apiFetch(`/reservations/${button.dataset.cancel}/cancel`, { method: 'POST', body: '{}' }); window.dispatchEvent(new Event('campus:notification-updated')); await loadReservations(); }
      catch (error) { showAlert(alertBox, error.message); button.disabled = false; }
    }));
  } catch (error) { showAlert(alertBox, error.message); }
}

loadReservations();
