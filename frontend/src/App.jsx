import { apiFetch } from "./api";
import { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, useNavigate } from "react-router-dom";
import WebApp from "@twa-dev/sdk";

import OnboardingPage from "./pages/OnboardingPage";
import HomePage from "./pages/HomePage";
import PhotoUploadPage from "./pages/PhotoUploadPage";
import LabResultsPage from "./pages/LabResultsPage";
import ChatPage from "./pages/ChatPage";
import HistoryPage from "./pages/HistoryPage";
import BottomNav from "./components/BottomNav";
import { t } from "./i18n";
import { track, getReferrerId, getStartParam } from "./analytics";


function detectPlatform() {
  try {
    if (WebApp.platform) return WebApp.platform;
  } catch {}
  const ua = navigator.userAgent.toLowerCase();
  if (/iphone|ipad|ipod/.test(ua)) return "ios";
  if (/android/.test(ua)) return "android";
  if (/macintosh|windows|linux/.test(ua)) return "desktop";
  return "web";
}

function AppContent() {
  const [stage, setStage] = useState("loading");
  const navigate = useNavigate();

  useEffect(() => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 55000);
    async function authenticate() {
      const user = WebApp.initDataUnsafe.user;
      if (!user?.id) throw new Error("Telegram user missing");
      const platform = detectPlatform();
      const res = await apiFetch("users/auth", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          telegram_id: user.id,
          first_name: user.first_name,
          username: user.username,
          language_code: user.language_code || "ru",
          platform,
          start_param: getStartParam(),
        }),
      });
      const data = await res.json();
      if (typeof data.is_new !== "boolean" || (!data.is_new && data.user?.telegram_id !== user.id)) {
        throw new Error("Invalid auth response");
      }
      if (localStorage.getItem("vetai_telegram_id") !== String(user.id)) {
        for (const key of ["vetai_user", "vetai_chat_messages", "vetai_has_used"]) localStorage.removeItem(key);
      }
      localStorage.setItem("vetai_telegram_id", String(user.id));
      localStorage.setItem("vetai_language", (user.language_code || "ru").startsWith("ru") ? "ru" : "en");
      track("app_open", { platform });
      if (getReferrerId()) track("referral_landed", { start_param: getStartParam() });
      const pet = data.user?.pets?.[0];
      if (!pet) {
        setStage("onboarding");
        return;
      }
      localStorage.setItem("vetai_user", JSON.stringify({
        ...data.user, petType: pet.species, petName: pet.name, breed: pet.breed,
      }));
      setStage("ready");
    }
    authenticate().catch(() => {
      window.dispatchEvent(new Event("vetai-login-error"));
      setStage("error");
    }).finally(() => clearTimeout(timeout));
    return () => controller.abort();
  }, []);

  if (stage === "error") {
    return (
      <main className="flex flex-col items-center justify-center min-h-screen px-6 text-center gap-5">
        <p role="alert">Не удалось войти. Повторите попытку или откройте VetAI заново в Telegram.</p>
        <button className="bg-tg-blue text-white rounded-xl px-5 py-3" onClick={() => location.reload()}>
          Попробовать снова
        </button>
      </main>
    );
  }

  if (stage === "loading") {
    return (
      <div className="flex flex-col items-center justify-center h-screen gap-3">
        <div className="text-4xl">🐾</div>
        <div className="text-gray-500 text-sm">{t("connectingDisplay")}</div>
      </div>
    );
  }

  if (stage === "onboarding") {
    return (
      <OnboardingPage
        onComplete={(userData) => {
          localStorage.setItem("vetai_user", JSON.stringify(userData));
          setStage("ready");
          navigate("/");
        }}
      />
    );
  }

  return (
    <div className="safe-area flex flex-col h-screen">
      <div className="flex-1 overflow-y-auto">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/photo" element={<PhotoUploadPage />} />
          <Route path="/lab" element={<LabResultsPage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/history" element={<HistoryPage />} />
        </Routes>
      </div>
      <BottomNav />
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter basename={import.meta.env.BASE_URL}>
      <AppContent />
    </BrowserRouter>
  );
}
