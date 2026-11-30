const USE_MOCK = false;
const MOCK_QR_TTL_SECONDS = 30;
const MOCK_NOTIFICATIONS = [];

function addMockNotification(kind, title, message, reservationId = 0) {
  MOCK_NOTIFICATIONS.unshift({
    id: Date.now(), reservation_id: reservationId, kind, title, message,
    created_at: new Date().toISOString(), read_at: null,
  });
}

const MOCK_ROOMS = [
  { id: 1, name: 'Study Room A', capacity: 4, status: 'AVAILABLE', resources: [{ name: 'Máy chiếu', category: 'Trình chiếu', operational_quantity: 1, total_quantity: 1, status: 'AVAILABLE' }, { name: 'Bảng trắng', category: 'Học tập', operational_quantity: 1, total_quantity: 1, status: 'AVAILABLE' }], slots: [] },
  { id: 2, name: 'Study Room B', capacity: 4, status: 'AVAILABLE', resources: [{ name: 'Máy chiếu', category: 'Trình chiếu', operational_quantity: 1, total_quantity: 1, status: 'AVAILABLE' }, { name: 'Cáp HDMI', category: 'Kết nối', operational_quantity: 2, total_quantity: 2, status: 'AVAILABLE' }], slots: [] },
  { id: 3, name: 'Study Room C', capacity: 6, status: 'AVAILABLE', resources: [{ name: 'Ổ cắm điện', category: 'Điện', operational_quantity: 4, total_quantity: 4, status: 'AVAILABLE' }], slots: [] },
  { id: 4, name: 'Study Room D', capacity: 6, status: 'AVAILABLE', resources: [{ name: 'Bảng trắng', category: 'Học tập', operational_quantity: 1, total_quantity: 1, status: 'AVAILABLE' }], slots: [] },
  { id: 5, name: 'Lecture Hall G', capacity: 20, status: 'MAINTENANCE', resources: [{ name: 'Máy chiếu', category: 'Trình chiếu', operational_quantity: 0, total_quantity: 1, status: 'MAINTENANCE' }], slots: [] },
  { id: 6, name: 'Study Room F', capacity: 8, status: 'AVAILABLE', resources: [{ name: 'Ổ cắm điện', category: 'Điện', operational_quantity: 6, total_quantity: 6, status: 'AVAILABLE' }], slots: [] },
];

function mockResponse(path, options) {
  const method = (options.method || 'GET').toUpperCase();
  const day = new Date().toISOString().slice(0, 10);
  if (path.includes('/rooms/available')) {
    const rooms = MOCK_ROOMS.map((room) => ({ ...room, slots: Array.from({ length: 14 }, (_, index) => {
      const start = new Date(`${day}T${String(index + 7).padStart(2, '0')}:00:00`);
      const end = new Date(start.getTime() + 3600000);
      const status = room.status === 'MAINTENANCE' ? 'MAINTENANCE' : (room.id === 2 && index === 3 ? 'BOOKED' : 'AVAILABLE');
      return { start_time: start.toISOString(), end_time: end.toISOString(), status };
    }) }));
    return { date: day, rooms };
  }
  if (path.includes('/rooms/resources')) return MOCK_ROOMS.flatMap((room) => room.resources.map((resource, index) => ({ ...resource, id: room.id * 10 + index, room_id: room.id, room_name: room.name, notes: '', updated_at: new Date().toISOString() })));
  if (path.includes('/notifications/me')) return { unread_count: MOCK_NOTIFICATIONS.filter((item) => !item.read_at).length, poll_interval_seconds: 0, notifications: MOCK_NOTIFICATIONS.slice(0, 20) };
  if (path.includes('/notifications/') && path.endsWith('/read')) {
    const notificationId = Number(path.split('/').at(-2));
    const notification = MOCK_NOTIFICATIONS.find((item) => item.id === notificationId);
    if (notification) notification.read_at = new Date().toISOString();
    return notification || { id: notificationId, read_at: new Date().toISOString() };
  }
  if (path.endsWith('/reservations/me')) return [];
  if (path.includes('/admin/reports')) return { room_occupancy: [], violations: [] };
  if (path.includes('/reservations/') && path.endsWith('/qr')) return { token: 'DEMO-QR-TOKEN', ttl_seconds: MOCK_QR_TTL_SECONDS, expires_at: new Date(Date.now() + MOCK_QR_TTL_SECONDS * 1000).toISOString() };
  if (path.endsWith('/reservations') && method === 'POST') {
    const reservation = { id: Date.now(), ...JSON.parse(options.body), room_name: 'Demo room', status: 'CONFIRMED' };
    addMockNotification('BOOKING_CONFIRMED', 'Đặt phòng thành công', 'Lượt đặt demo đã được xác nhận.', reservation.id);
    return reservation;
  }
  if (path.endsWith('/cancel')) {
    addMockNotification('BOOKING_CANCELLED', 'Đã hủy lượt đặt', 'Lượt đặt demo đã được hủy.');
    return { status: 'CANCELLED' };
  }
  if (path.endsWith('/checkin/qr')) {
    addMockNotification('CHECKIN_SUCCESS', 'Check-in thành công', 'Bạn đã check-in trong chế độ dữ liệu mẫu.');
    return { status: 'CHECKED_IN' };
  }
  return { access: 'mock-access', refresh: 'mock-refresh', username: '52200001', is_staff: false };
}

async function apiFetch(path, options = {}) {
  if (USE_MOCK) return mockResponse(path, options);
  const headers = new Headers(options.headers || {});
  const token = localStorage.getItem('access');
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json');
  const response = await fetch(path.startsWith('/api/') ? path : `/api/v1${path}`, { ...options, headers });
  let payload = {};
  try { payload = await response.json(); } catch (_) { payload = {}; }
  if (!response.ok) {
    if (response.status === 401 && !path.includes('/auth/login')) window.location.href = '/login/';
    const message = payload?.error?.message || payload?.detail || 'Đã có lỗi xảy ra. Vui lòng thử lại.';
    const error = new Error(String(message));
    error.status = response.status;
    throw error;
  }
  return payload;
}

function formatCampusDateTime(value) {
  return new Intl.DateTimeFormat('vi-VN', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date(value));
}

function showAlert(element, message, type = 'danger') {
  element.className = `alert alert-${type}`;
  element.textContent = message;
}

function hideAlert(element) { element.classList.add('d-none'); }

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (character) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[character]);
}
