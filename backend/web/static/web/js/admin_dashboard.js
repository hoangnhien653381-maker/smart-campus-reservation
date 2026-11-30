const reportForm = document.getElementById('reportFilter');
const adminAlert = document.getElementById('adminAlert');
const occupancyRows = document.getElementById('occupancyRows');
const violationRows = document.getElementById('violationRows');

if (localStorage.getItem('is_staff') !== 'true') window.location.href = '/rooms/';

function campusToday() {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
}

async function loadReport(event) {
  if (event) event.preventDefault();
  hideAlert(adminAlert);
  try {
    const query = new URLSearchParams({ from: document.getElementById('fromDate').value, to: document.getElementById('toDate').value });
    const report = await apiFetch(`/admin/reports?${query}`);
    occupancyRows.innerHTML = report.room_occupancy.length ? report.room_occupancy.map((room) => `<tr><td class="fw-semibold">${room.room_name}</td><td>${room.reserved_hours}</td><td>${room.available_hours}</td><td><div class="d-flex align-items-center gap-2"><div class="progress flex-grow-1" role="progressbar" aria-valuenow="${room.occupancy_rate}" aria-valuemin="0" aria-valuemax="100"><div class="progress-bar" style="width:${room.occupancy_rate}%"></div></div><span>${room.occupancy_rate}%</span></div></td></tr>`).join('') : '<tr><td colspan="4" class="text-center text-secondary py-4">Không có dữ liệu.</td></tr>';
    violationRows.innerHTML = report.violations.length ? report.violations.map((student) => `<tr><td>${student.username}</td><td><span class="badge text-bg-danger">${student.violation_count}</span></td></tr>`).join('') : '<tr><td colspan="2" class="text-center text-secondary py-4">Không có vi phạm trong khoảng ngày này.</td></tr>';
  } catch (error) { showAlert(adminAlert, error.message); }
}

document.getElementById('fromDate').value = campusToday();
document.getElementById('toDate').value = campusToday();
reportForm.addEventListener('submit', loadReport);
loadReport();
