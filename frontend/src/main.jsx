import WebApp from "@twa-dev/sdk";

// The public HTML stays usable without JavaScript. Only a Telegram launch
// loads React and starts authentication. The API validates the full signature.
if (WebApp.initData) {
  WebApp.ready();
  WebApp.expand();
  const root = document.getElementById("root");
  root.textContent = "Открываем VetAI…";
  import("./mount").then(({ mount }) => mount(root)).catch(() => {
    window.dispatchEvent(new Event("vetai-login-error"));
    root.textContent = "Не удалось открыть VetAI. Перезапустите приложение в Telegram.";
  });
}
