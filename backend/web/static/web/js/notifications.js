const notificationsNavItem = document.getElementById('notificationsNavItem');
const notificationUnreadCount = document.getElementById('notificationUnreadCount');
const notificationItems = document.getElementById('notificationItems');
const notificationEmpty = document.getElementById('notificationEmpty');
let notificationPollIntervalMs = null;
let notificationRequestInFlight = false;
let notificationTimer = null;

function notificationDate(value) {
  return new Intl.DateTimeFormat('vi-VN', {
    dateStyle: 'short', timeStyle: 'short', timeZone: 'Asia/Ho_Chi_Minh',
  }).format(new Date(value));
}

function renderNotifications(feed) {
  notificationUnreadCount.textContent = String(feed.unread_count);
  notificationUnreadCount.hidden = feed.unread_count < 1;
  notificationEmpty.hidden = feed.notifications.length > 0;
  notificationItems.replaceChildren();

  feed.notifications.forEach((notification) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = `notification-item${notification.read_at ? '' : ' unread'}`;
    button.dataset.notificationId = String(notification.id);
    const title = document.createElement('strong');
    title.textContent = notification.title;
    const message = document.createElement('span');
    message.className = 'notification-message';
    message.textContent = notification.message;
    const time = document.createElement('span');
    time.className = 'notification-message mt-1';
    time.textContent = notificationDate(notification.created_at);
    button.append(title, message, time);
    if (!notification.read_at) {
      button.addEventListener('click', async () => {
        button.disabled = true;
        try {
          await apiFetch(`/notifications/${notification.id}/read`, { method: 'POST', body: '{}' });
          await loadNotifications();
        } catch (_) {
          button.disabled = false;
        }
      });
    }
    notificationItems.append(button);
  });

  if (!notificationPollIntervalMs && feed.poll_interval_seconds) {
    notificationPollIntervalMs = feed.poll_interval_seconds * 1000;
  }
}

async function loadNotifications() {
  if (notificationRequestInFlight || !localStorage.getItem('access')) return;
  notificationRequestInFlight = true;
  window.clearTimeout(notificationTimer);
  try {
    const feed = await apiFetch('/notifications/me');
    renderNotifications(feed);
  } catch (_) {
    // The shared API helper handles expired sessions; keep transient errors unobtrusive.
  } finally {
    notificationRequestInFlight = false;
    if (notificationPollIntervalMs && localStorage.getItem('access')) {
      notificationTimer = window.setTimeout(loadNotifications, notificationPollIntervalMs);
    }
  }
}

if (localStorage.getItem('access')) {
  notificationsNavItem.hidden = false;
  loadNotifications();
  window.addEventListener('campus:notification-updated', loadNotifications);
  window.addEventListener('beforeunload', () => window.clearTimeout(notificationTimer));
}
