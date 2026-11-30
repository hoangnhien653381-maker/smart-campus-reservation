const resourceForm = document.getElementById('resourceForm');
const resourceRows = document.getElementById('resourceRows');
const resourceAdminAlert = document.getElementById('resourceAdminAlert');
const resourceRoom = document.getElementById('resourceRoom');
let resources = [];

if (localStorage.getItem('is_staff') !== 'true') window.location.href = '/rooms/';

function resetResourceForm() {
  resourceForm.reset();
  document.getElementById('resourceId').value = '';
  document.getElementById('resourceFormTitle').textContent = 'Thêm thiết bị';
  document.getElementById('saveResource').textContent = 'Lưu thiết bị';
  document.getElementById('cancelResourceEdit').hidden = true;
}

function renderResources() {
  resourceRows.innerHTML = resources.length ? resources.map((resource) => `<tr>
    <td>${escapeHtml(resource.room_name)}</td>
    <td class="fw-semibold">${escapeHtml(resource.name)}<div class="small text-secondary">${escapeHtml(resource.category)}${resource.notes ? ` · ${escapeHtml(resource.notes)}` : ''}</div></td>
    <td>${resource.operational_quantity} / ${resource.total_quantity}</td>
    <td>${resource.status === 'MAINTENANCE' ? 'Bảo trì' : 'Sẵn sàng'}</td>
    <td class="text-end"><button class="btn btn-sm btn-outline-primary" type="button" data-edit-resource="${resource.id}">Sửa</button></td>
  </tr>`).join('') : '<tr><td colspan="5" class="text-center text-secondary py-4">Chưa có thiết bị.</td></tr>';
  resourceRows.querySelectorAll('[data-edit-resource]').forEach((button) => button.addEventListener('click', () => {
    const resource = resources.find((item) => item.id === Number(button.dataset.editResource));
    document.getElementById('resourceId').value = String(resource.id);
    resourceRoom.value = String(resource.room_id);
    document.getElementById('resourceName').value = resource.name;
    document.getElementById('resourceCategory').value = resource.category;
    document.getElementById('resourceTotal').value = String(resource.total_quantity);
    document.getElementById('resourceOperational').value = String(resource.operational_quantity);
    document.getElementById('resourceStatus').value = resource.status;
    document.getElementById('resourceNotes').value = resource.notes;
    document.getElementById('resourceFormTitle').textContent = `Sửa ${resource.name}`;
    document.getElementById('saveResource').textContent = 'Cập nhật thiết bị';
    document.getElementById('cancelResourceEdit').hidden = false;
    resourceForm.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }));
}

async function loadResources() {
  try {
    const [roomData, resourceData] = await Promise.all([
      apiFetch(`/rooms/available?date=${encodeURIComponent(new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date()))}`),
      apiFetch('/rooms/resources'),
    ]);
    resourceRoom.innerHTML = roomData.rooms.map((room) => `<option value="${room.id}">${escapeHtml(room.name)}</option>`).join('');
    resources = resourceData;
    renderResources();
  } catch (error) {
    showAlert(resourceAdminAlert, error.message);
  }
}

resourceForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  hideAlert(resourceAdminAlert);
  const id = document.getElementById('resourceId').value;
  const payload = {
    room_id: Number(resourceRoom.value),
    name: document.getElementById('resourceName').value.trim(),
    category: document.getElementById('resourceCategory').value.trim(),
    total_quantity: Number(document.getElementById('resourceTotal').value),
    operational_quantity: Number(document.getElementById('resourceOperational').value),
    status: document.getElementById('resourceStatus').value,
    notes: document.getElementById('resourceNotes').value.trim(),
  };
  const saveButton = document.getElementById('saveResource');
  saveButton.disabled = true;
  try {
    await apiFetch(id ? `/rooms/resources/${id}` : '/rooms/resources', {
      method: id ? 'PATCH' : 'POST', body: JSON.stringify(payload),
    });
    resetResourceForm();
    showAlert(resourceAdminAlert, id ? 'Đã cập nhật thiết bị.' : 'Đã thêm thiết bị.', 'success');
    await loadResources();
  } catch (error) {
    showAlert(resourceAdminAlert, error.message);
  } finally {
    saveButton.disabled = false;
  }
});

document.getElementById('cancelResourceEdit').addEventListener('click', resetResourceForm);
loadResources();
