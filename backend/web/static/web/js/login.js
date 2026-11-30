const loginForm = document.getElementById('loginForm');
const loginAlert = document.getElementById('loginAlert');

loginForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  hideAlert(loginAlert);
  const submit = loginForm.querySelector('button[type="submit"]');
  submit.disabled = true;
  try {
    const body = JSON.stringify({ username: loginForm.username.value.trim(), password: loginForm.password.value });
    const data = await apiFetch('/auth/login', { method: 'POST', body });
    localStorage.setItem('access', data.access);
    localStorage.setItem('refresh', data.refresh);
    localStorage.setItem('username', data.username);
    localStorage.setItem('is_staff', String(data.is_staff));
    window.location.href = data.is_staff ? '/admin-dashboard/' : '/rooms/';
  } catch (error) {
    showAlert(loginAlert, error.status === 401 ? 'Tên đăng nhập hoặc mật khẩu chưa chính xác.' : error.message);
  } finally { submit.disabled = false; }
});
