import { apiFetch } from "../api";
import { useState, useEffect } from "react";
import { PawPrint, Cat, Dog } from "lucide-react";
import { t } from "../i18n";
import { track } from "../analytics";

const steps = ["welcome", "pet_type", "pet_details", "plan"];

export default function OnboardingPage({ onComplete }) {
  const [step, setStep] = useState(0);
  useEffect(() => { track("onboarding_start"); }, []);
  const [petType, setPetType] = useState(null); // "cat" | "dog"
  const [petName, setPetName] = useState("");
  const [breed, setBreed] = useState("");
  const [city, setCity] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(false);
  // plan is always "beta" during beta period

  const next = () => setStep((s) => Math.min(s + 1, steps.length - 1));
  const current = steps[step];

  return (
    <div className="flex flex-col items-center justify-center min-h-screen px-6 bg-gradient-to-b from-blue-50 to-white">
      {/* Progress dots */}
      <div className="flex gap-2 mb-8">
        {steps.map((_, i) => (
          <div
            key={i}
            className={`w-2.5 h-2.5 rounded-full transition-colors ${
              i <= step ? "bg-tg-blue" : "bg-gray-200"
            }`}
          />
        ))}
      </div>

      {current === "welcome" && (
        <div className="text-center">
          <div className="text-6xl mb-4">🐾</div>
          <h1 className="text-2xl font-bold mb-2 text-gray-900">VetAI</h1>
          <p className="text-gray-500 mb-8">
            {t("onboardingWelcomeDesc")}
          </p>
          <button
            onClick={next}
            className="bg-tg-blue text-white font-semibold px-8 py-3 rounded-xl text-lg"
          >
            {t("onboardingStart")}
          </button>
        </div>
      )}

      {current === "pet_type" && (
        <div className="text-center w-full max-w-sm">
          <h2 className="text-xl font-bold mb-6 text-gray-900">{t("onboardingPetQuestion")}</h2>
          <div className="flex gap-4 justify-center">
            {[
              { type: "cat", emoji: "🐱", label: t("onboardingCat") },
              { type: "dog", emoji: "🐶", label: t("onboardingDog") },
            ].map((opt) => (
              <button
                key={opt.type}
                onClick={() => { setPetType(opt.type); next(); }}
                className={`flex flex-col items-center gap-2 p-6 rounded-2xl border-2 transition-all flex-1 ${
                  petType === opt.type ? "border-tg-blue bg-blue-50" : "border-gray-200"
                }`}
              >
                <span className="text-5xl">{opt.emoji}</span>
                <span className="font-semibold text-gray-900">{opt.label}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {current === "pet_details" && (
        <div className="w-full max-w-sm">
          <h2 className="text-xl font-bold mb-6 text-center text-gray-900">{t("onboardingPetDetails")}</h2>
          <div className="space-y-4">
            <input
              type="text"
              placeholder={t("onboardingPetName")}
              value={petName}
              onChange={(e) => setPetName(e.target.value)}
              className="w-full px-4 py-3 rounded-xl border border-gray-200 focus:border-tg-blue focus:outline-none"
            />
            <input
              type="text"
              placeholder={t("onboardingBreed")}
              value={breed}
              onChange={(e) => setBreed(e.target.value)}
              className="w-full px-4 py-3 rounded-xl border border-gray-200 focus:border-tg-blue focus:outline-none"
            />
            <input
              type="text"
              placeholder={t("onboardingCity")}
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="w-full px-4 py-3 rounded-xl border border-gray-200 focus:border-tg-blue focus:outline-none"
            />
            <button
              onClick={next}
              className="w-full bg-tg-blue text-white font-semibold py-3 rounded-xl"
            >
              {t("onboardingNext")}
            </button>
            <button
              onClick={() => { track("onboarding_skip"); next(); }}
              className="w-full text-center text-sm text-gray-400 py-1"
            >
              {t("onboardingSkip")}
            </button>
          </div>
        </div>
      )}

      {current === "plan" && (
        <div className="w-full max-w-sm text-center">
          <h2 className="text-xl font-bold mb-4 text-gray-900">{t("onboardingBetaTitle")}</h2>
          <div className="p-4 rounded-xl bg-blue-50 border border-blue-100 mb-4">
            <div className="text-sm font-semibold text-tg-blue mb-2">{t("onboardingDailyLimit")}</div>
            <div className="text-sm text-gray-700">
              {t("onboardingDailyLimitDesc")}
            </div>
          </div>
          <p className="text-xs text-gray-400 mb-6">
            {t("onboardingBetaNote")}
          </p>
          {saveError && <p role="alert" className="text-sm text-red-700 mb-3">Не удалось сохранить данные. Попробуйте ещё раз.</p>}
          <button
            disabled={saving}
            onClick={async () => {
              setSaving(true);
              setSaveError(false);
              const telegramId = localStorage.getItem("vetai_telegram_id");
              try {
                const response = await apiFetch("users/register", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({
                    telegram_id: Number(telegramId),
                    pet: { name: petName.trim() || null, species: petType, breed: breed.trim() || null },
                    city: city.trim() || null,
                  }),
                });
                if (!(await response.json()).ok) throw new Error("Registration incomplete");
              } catch {
                setSaving(false);
                setSaveError(true);
                return;
              }
              track("onboarding_complete", { species: petType, has_breed: !!breed, has_city: !!city });
              onComplete({ petType, petName, breed, city, plan: "beta" });
            }}
            className="w-full bg-tg-blue text-white font-semibold py-3 rounded-xl"
          >
            {t("onboardingStartUsing")}
          </button>
          <p className="text-[10px] text-gray-400 mt-4 leading-tight">
            {t("onboardingDisclaimer")}
          </p>
        </div>
      )}
    </div>
  );
}
