const KEY = 'skilllink_desktop_notifications';

export function desktopNotificationsSupported() {
  return 'Notification' in window;
}

export function desktopNotificationsOn() {
  return desktopNotificationsSupported() && Notification.permission === 'granted'
    && localStorage.getItem(KEY) === 'on';
}

/** Turns them on (asking the browser for permission) or off. Returns whether they are on now. */
export async function setDesktopNotifications(on) {
  if (!on || !desktopNotificationsSupported()) {
    localStorage.setItem(KEY, 'off');
    return false;
  }
  const permission = await Notification.requestPermission();
  localStorage.setItem(KEY, permission === 'granted' ? 'on' : 'off');
  return permission === 'granted';
}

/** Shows a message for a new SkillLink notification while the tab is in the background. */
export function showDesktopNotification({ title, message }) {
  if (document.visibilityState === 'visible' || !desktopNotificationsOn()) return;
  try {
    new Notification(title, { body: message });
  } catch {
    // Some mobile browsers only allow this from a service worker.
  }
}
