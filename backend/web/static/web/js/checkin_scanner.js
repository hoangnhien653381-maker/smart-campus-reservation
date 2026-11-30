const scannerAlert = document.getElementById('scannerAlert');
const startScannerButton = document.getElementById('startScanner');
const stopScannerButton = document.getElementById('stopScanner');
const scanner = new Html5Qrcode('qrReader');
let scannerRunning = false;
let processingCode = false;

if (localStorage.getItem('is_staff') !== 'true') window.location.href = '/rooms/';

async function startScanner() {
  hideAlert(scannerAlert);
  startScannerButton.disabled = true;
  try {
    await scanner.start(
      { facingMode: 'environment' },
      { fps: 10, qrbox: { width: 240, height: 240 }, aspectRatio: 1 },
      handleDecodedCode,
      () => {},
    );
    scannerRunning = true;
    stopScannerButton.disabled = false;
  } catch (error) {
    showAlert(scannerAlert, error.message || 'Không thể mở camera. Hãy kiểm tra quyền truy cập camera của trình duyệt.');
    startScannerButton.disabled = false;
  }
}

async function stopScanner() {
  if (!scannerRunning) return;
  await scanner.stop();
  scannerRunning = false;
  startScannerButton.disabled = false;
  stopScannerButton.disabled = true;
}

async function handleDecodedCode(decodedText) {
  if (processingCode) return;
  processingCode = true;
  try {
    await scanner.pause(true);
    const reservation = await apiFetch('/checkin/qr', {
      method: 'POST',
      body: JSON.stringify({ token: decodedText }),
    });
    showAlert(
      scannerAlert,
      `Check-in thành công: ${reservation.room_name}, ${formatCampusDateTime(reservation.start_time)}.`,
      'success',
    );
    window.dispatchEvent(new Event('campus:notification-updated'));
  } catch (error) {
    showAlert(scannerAlert, error.message);
    if (scannerRunning) await scanner.resume();
  } finally {
    processingCode = false;
  }
}

startScannerButton.addEventListener('click', startScanner);
stopScannerButton.addEventListener('click', stopScanner);
window.addEventListener('beforeunload', () => {
  if (scannerRunning) scanner.stop();
});
