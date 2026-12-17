// Shows the "your bus is 2 stops away" notification (lega/push.py) and opens the pin when it is tapped.
self.addEventListener("push", event => {
  const { title, body, url } = event.data.json();
  event.waitUntil(self.registration.showNotification(title, { body, icon: "icon-192.png", tag: url, data: { url } }));
});

self.addEventListener("notificationclick", event => {
  event.notification.close();
  event.waitUntil(self.clients.openWindow(event.notification.data.url));
});
