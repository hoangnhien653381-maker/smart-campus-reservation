const dateInput = document.getElementById('bookingDate');
const grid = document.getElementById('roomGrid');
const roomAlert = document.getElementById('roomAlert');
const bookingAlert = document.getElementById('bookingAlert');
const durationInput = document.getElementById('bookingDuration');
const resourceOptions = document.getElementById('bookingResourceOptions');
const freshness = document.getElementById('scheduleFreshness');
const bookingModalElement = document.getElementById('bookingModal');
const bookingModal = new bootstrap.Modal(bookingModalElement);
let scheduleTimer = null;
let requestInFlight = false;
let refreshPending = false;
let modalOpen = false;
let currentRoom = null;
let currentSlotIndex = 0;
let selectedEquipment = {};

function localDateInputValue(date) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}

function renderRooms(payload) {
  const hours = payload.rooms[0]?.slots.map((slot) => new Date(slot.start_time)) || [];
  grid.querySelector('thead').innerHTML = `<tr><th class="ps-3">Phòng / Sức chứa</th>${hours.map((hour) => `<th>${new Intl.DateTimeFormat('vi-VN', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Ho_Chi_Minh' }).format(hour)}</th>`).join('')}</tr>`;
  grid.querySelector('tbody').innerHTML = payload.rooms.map((room) => `<tr>
    <td class="room-name">${escapeHtml(room.name)}<div class="small text-secondary">${room.capacity} chỗ</div>
      <div class="room-resources" aria-label="Thiết bị trong phòng">${(room.resources || []).map((resource) => {
        const available = resource.status === 'AVAILABLE' && resource.operational_quantity > 0;
        const label = `${resource.name}: ${resource.operational_quantity}/${resource.total_quantity}`;
        const condition = resource.status === 'MAINTENANCE' ? 'Bảo trì' : available ? 'Đang sử dụng được' : 'Không còn thiết bị hoạt động';
        return `<span class="badge rounded-pill ${available ? 'text-bg-light' : 'text-bg-warning'}" title="${escapeHtml(resource.category)} · ${condition}">${escapeHtml(label)}</span>`;
      }).join('') || '<span class="small text-secondary">Chưa có dữ liệu thiết bị</span>'}</div>
    </td>
    ${room.slots.map((slot, index) => {
      const className = slot.status === 'AVAILABLE' ? 'bg-success' : slot.status === 'BOOKED' ? 'bg-danger' : slot.status === 'PAST' ? 'bg-secondary' : 'bg-warning text-dark';
      const label = slot.status === 'AVAILABLE' ? 'Trống' : slot.status === 'BOOKED' ? 'Đã đặt' : slot.status === 'PAST' ? 'Đã qua' : 'Bảo trì';
      return `<td><button class="slot-button ${className}" type="button" data-room-id="${room.id}" data-slot-index="${index}" ${slot.status !== 'AVAILABLE' ? 'disabled' : ''}>${label}</button></td>`;
    }).join('')}
  </tr>`).join('');
  grid.querySelectorAll('.slot-button:not(:disabled)').forEach((button) => button.addEventListener('click', () => {
    currentRoom = payload.rooms.find((room) => room.id === Number(button.dataset.roomId));
    currentSlotIndex = Number(button.dataset.slotIndex);
    selectedEquipment = {};
    document.getElementById('bookingRoomId').value = currentRoom.id;
    document.getElementById('bookingStart').value = currentRoom.slots[currentSlotIndex].start_time;
    document.getElementById('bookingTitle').textContent = `Đặt ${currentRoom.name}`;
    durationInput.replaceChildren();
    for (let duration = 1; duration <= currentRoom.slots.length - currentSlotIndex; duration += 1) {
      if (currentRoom.slots[currentSlotIndex + duration - 1].status !== 'AVAILABLE') break;
      const option = document.createElement('option');
      option.value = String(duration);
      option.textContent = `${duration} ${duration === 1 ? 'giờ' : 'giờ liên tục'}`;
      durationInput.append(option);
    }
    renderResourceOptions();
    updateBookingSummary();
    hideAlert(bookingAlert);
    bookingModal.show();
  }));
}

function selectedDuration() {
  return Number(durationInput.value || 1);
}

function availableResourceQuantity(resource) {
  const end = currentSlotIndex + selectedDuration();
  const availability = Array.isArray(resource.available_by_slot)
    ? resource.available_by_slot
    : Array(14).fill(resource.operational_quantity);
  const values = availability.slice(currentSlotIndex, end);
  return values.length ? Math.min(...values) : 0;
}

function renderResourceOptions() {
  if (!currentRoom) return;
  if (!currentRoom.resources.length) {
    resourceOptions.innerHTML = '<p class="small text-secondary mb-0">Phòng chưa có thiết bị để đặt kèm.</p>';
    return;
  }
  resourceOptions.innerHTML = currentRoom.resources.map((resource) => {
    const max = availableResourceQuantity(resource);
    const value = Math.min(Number(selectedEquipment[resource.id] || 0), max);
    selectedEquipment[resource.id] = value;
    return `<div class="row align-items-center g-2 mb-2">
      <label class="col form-label mb-0" for="resource-${resource.id}">${escapeHtml(resource.name)} <span class="small text-secondary">(còn ${max})</span></label>
      <div class="col-auto"><input class="form-control form-control-sm resource-quantity" id="resource-${resource.id}" type="number" min="0" max="${max}" value="${value}" data-resource-id="${resource.id}" aria-label="Số lượng ${escapeHtml(resource.name)}" ${max === 0 ? 'disabled' : ''}></div>
    </div>`;
  }).join('');
  resourceOptions.querySelectorAll('.resource-quantity').forEach((input) => input.addEventListener('input', () => {
    selectedEquipment[input.dataset.resourceId] = Math.max(0, Math.min(Number(input.value || 0), Number(input.max)));
    input.value = String(selectedEquipment[input.dataset.resourceId]);
  }));
}

function updateBookingSummary() {
  if (!currentRoom) return;
  const duration = selectedDuration();
  const start = currentRoom.slots[currentSlotIndex].start_time;
  const end = currentRoom.slots[currentSlotIndex + duration - 1].end_time;
  document.getElementById('bookingStart').value = start;
  document.getElementById('bookingEnd').value = end;
  document.getElementById('bookingSummary').textContent = `${formatCampusDateTime(start)} – ${formatCampusDateTime(end)} (${duration} giờ)`;
}

async function loadRooms() {
  if (requestInFlight) {
    refreshPending = true;
    return;
  }
  requestInFlight = true;
  window.clearTimeout(scheduleTimer);
  hideAlert(roomAlert);
  try {
    const payload = await apiFetch(`/rooms/available?date=${encodeURIComponent(dateInput.value)}`);
    renderRooms(payload);
    freshness.textContent = `Đã cập nhật lúc ${new Intl.DateTimeFormat('vi-VN', { hour: '2-digit', minute: '2-digit', second: '2-digit', timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date())}. Lịch tự làm mới mỗi 12 giây.`;
  } catch (error) {
    showAlert(roomAlert, error.message);
  } finally {
    requestInFlight = false;
    if (refreshPending) {
      refreshPending = false;
      loadRooms();
    } else if (document.visibilityState === 'visible' && !modalOpen) {
      scheduleTimer = window.setTimeout(loadRooms, 12000);
    }
  }
}

dateInput.value = localDateInputValue(new Date());
dateInput.addEventListener('change', loadRooms);
durationInput.addEventListener('change', () => {
  renderResourceOptions();
  updateBookingSummary();
});
bookingModalElement.addEventListener('show.bs.modal', () => {
  modalOpen = true;
  window.clearTimeout(scheduleTimer);
});
bookingModalElement.addEventListener('hidden.bs.modal', () => {
  modalOpen = false;
  loadRooms();
});
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && !modalOpen) loadRooms();
  else window.clearTimeout(scheduleTimer);
});
loadRooms();

document.getElementById('bookingForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  hideAlert(bookingAlert);
  const button = document.getElementById('confirmBooking');
  button.disabled = true;
  const resources = Object.entries(selectedEquipment)
    .filter(([, quantity]) => quantity > 0)
    .map(([resourceId, quantity]) => ({ resource_id: Number(resourceId), quantity }));
  try {
    await apiFetch('/reservations', { method: 'POST', body: JSON.stringify({
      room_id: Number(document.getElementById('bookingRoomId').value),
      start_time: document.getElementById('bookingStart').value,
      end_time: document.getElementById('bookingEnd').value,
      resources,
    }) });
    bookingModal.hide();
    window.dispatchEvent(new Event('campus:notification-updated'));
    showAlert(roomAlert, 'Đặt phòng thành công. Bạn có thể xem vé trong mục Lượt đặt của tôi.', 'success');
    await loadRooms();
  } catch (error) {
    showAlert(bookingAlert, error.status === 409 ? 'Phòng hoặc thiết bị vừa được người khác đặt. Thông tin bạn chọn vẫn được giữ lại; hãy chọn khung giờ khác.' : error.message);
    if (error.status === 409) await loadRooms();
  } finally {
    button.disabled = false;
  }
});
