document.addEventListener("DOMContentLoaded", () => {
  const alerts = document.querySelectorAll(".alert");
  if (!alerts || alerts.length === 0) return;

  // Bootstrap 5 alert close requires the Bootstrap JS runtime.
  if (!window.bootstrap || !window.bootstrap.Alert) return;

  alerts.forEach((el) => {
    const instance = window.bootstrap.Alert.getOrCreateInstance(el);
    setTimeout(() => instance.close(), 5000);
  });
});

