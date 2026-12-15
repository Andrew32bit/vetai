// Fixed aggregate event names only. Never send the page URL, Telegram data or form contents.
(() => {
  if (location.origin !== "https://andrew32bit.github.io" || navigator.doNotTrack === "1" ||
      navigator.globalPrivacyControl || navigator.webdriver) return;
  const endpoint = "https://kombatdrew-vetai-backend.hf.space/api/v1/analytics/entry/";
  function count(event) {
    fetch(endpoint + event, {
      method: "POST", credentials: "omit", referrerPolicy: "no-referrer", keepalive: true,
    }).catch(() => {});
  }
  window.addEventListener("vetai-login-error", () => count("login_error"), { once: true });
  const launched = /[#?&]tgWebAppData=[^&]+/.test(location.hash) ||
    Boolean(window.Telegram?.WebApp?.initData);
  if (launched) {
    count("launch");
    return;
  }
  function viewed() {
    if (document.visibilityState !== "visible") return;
    document.removeEventListener("visibilitychange", viewed);
    count("site_view");
  }
  document.addEventListener("visibilitychange", viewed);
  viewed();
  document.addEventListener("click", event => {
    const link = event.target.closest?.("a");
    if (link?.origin === "https://t.me" && link.pathname === "/vetai_app_bot") count("bot_click");
  }, true);
})();
