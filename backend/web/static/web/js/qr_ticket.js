const qrAlert = document.getElementById('qrAlert');
const countdown = document.getElementById('countdown');
const qrBox = document.getElementById('ticketQr');
let refreshInterval = null;
let countdownInterval = null;
let expiresAt = 0;
let ttlSeconds = 0;

async function refreshTicket() {
  try {
    const data = await apiFetch(`/reservations/${window.RESERVATION_ID}/qr`);
    expiresAt = new Date(data.expires_at).getTime();
    ttlSeconds = data.ttl_seconds;
    qrBox.replaceChildren();
    new QRCode(qrBox, { text: data.token, width: 210, height: 210, correctLevel: QRCode.CorrectLevel.M });
    hideAlert(qrAlert);
    window.clearInterval(refreshInterval);
    refreshInterval = window.setInterval(refreshTicket, ttlSeconds * 1000);
  } catch (error) {
    showAlert(qrAlert, error.message);
    window.clearInterval(refreshInterval);
  }
}

function updateCountdown() {
  const seconds = Math.max(0, Math.ceil((expiresAt - Date.now()) / 1000));
  countdown.textContent = String(seconds);
}

refreshTicket();
countdownInterval = window.setInterval(updateCountdown, 1000);
window.addEventListener('beforeunload', () => {
  window.clearInterval(refreshInterval);
  window.clearInterval(countdownInterval);
});
