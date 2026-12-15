import { useState, useEffect } from "react";
import { Cat, Dog } from "lucide-react";
import { apiFetch } from "../api";
import { t } from "../i18n";
import { track } from "../analytics";

export default function OnboardingPage({ onComplete }) {
  const [petType, setPetType] = useState(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(false);
  useEffect(() => { track("onboarding_start"); }, []);

  async function register(event) {
    event.preventDefault();
    if (!petType || saving) return;
    const values = new FormData(event.currentTarget);
    const petName = values.get("petName").trim();
    const breed = values.get("breed").trim();
    const city = values.get("city").trim();
    setSaving(true);
    setSaveError(false);
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30000);
    try {
      const response = await apiFetch("users/register", {
        method: "POST",
        signal: controller.signal,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          telegram_id: Number(localStorage.getItem("vetai_telegram_id")),
          pet: { name: petName || null, species: petType, breed: breed || null },
          city: city || null,
        }),
      });
      if (!(await response.json()).ok) throw new Error("Registration incomplete");
    } catch {
      setSaving(false);
      setSaveError(true);
      return;
    } finally {
      clearTimeout(timeout);
    }
    if (!petName && !breed && !city) track("onboarding_skip");
    track("onboarding_complete", { species: petType, has_breed: !!breed, has_city: !!city });
    onComplete({ petType, petName, breed, city, plan: "beta" });
  }

  return (
    <main className="flex flex-col items-center justify-center min-h-screen px-5 py-6 bg-gradient-to-b from-blue-50 to-white text-gray-900">
      <form className="text-center w-full max-w-sm" onSubmit={register}>
        <div className="flex items-center justify-center gap-2 text-xl font-bold mb-4">
          <img alt="" className="rounded-xl" width="36" height="36" src={import.meta.env.BASE_URL + "vetai.png"} /> VetAI
        </div>
        <h1 className="text-2xl font-bold">{t("onboardingPetQuestion")}</h1>
        <p className="text-sm text-gray-600 mt-2 mb-5">{t("onboardingWelcomeDesc")}</p>
        <fieldset disabled={saving}>
          <div className="flex gap-3">
            {[
              ["cat", Cat, t("onboardingCat")],
              ["dog", Dog, t("onboardingDog")],
            ].map(([type, Icon, label]) => (
              <button key={type} type="button" aria-pressed={petType === type}
                onClick={() => setPetType(type)}
                className={`flex flex-col items-center gap-2 p-4 rounded-2xl border-2 flex-1 font-semibold ${
                  petType === type ? "border-blue-600 bg-blue-50 text-blue-800" : "border-gray-200 bg-white"
                }`}>
                <Icon size={38} strokeWidth={1.6} aria-hidden="true" />
                {label}
              </button>
            ))}
          </div>
          <details className="text-left my-4 text-sm text-gray-700">
            <summary className="cursor-pointer py-2">{t("onboardingPetDetails")}</summary>
            {[["petName", "onboardingPetName"], ["breed", "onboardingBreed"], ["city", "onboardingCity"]].map(([name, key]) => (
              <input key={name} name={name} placeholder={t(key)} aria-label={t(key)}
                className="w-full px-4 py-3 rounded-xl border border-gray-200 mt-2 text-base" />
            ))}
          </details>
          {saveError && <p role="alert" className="text-sm text-red-700 mb-3">{t("onboardingRetry")}</p>}
          <button disabled={!petType || saving} aria-busy={saving}
            className="w-full bg-blue-600 disabled:bg-slate-500 text-white font-semibold py-3 rounded-xl">
            {saving ? t("onboardingSaving") : t("onboardingStart")}
          </button>
        </fieldset>
        <p className="text-sm font-semibold text-teal-800 mt-4">{t("onboardingDailyLimitDesc")}</p>
        <p className="text-xs text-gray-600 mt-3">{t("onboardingDisclaimer")}</p>
      </form>
    </main>
  );
}
