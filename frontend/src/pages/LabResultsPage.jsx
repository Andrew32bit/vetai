import LabValues from "../components/LabValues";
import { apiFetch } from "../api";
import { useState, useRef } from "react";
import { FileText, Upload, Loader2, Share2 } from "lucide-react";
import { t, getLang } from "../i18n";
import { track, shareResult } from "../analytics";
import StarRating from "../components/StarRating";


export default function LabResultsPage() {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const fileRef = useRef();

  const handleFile = (e) => {
    const f = e.target.files[0];
    if (f) { setFile(f); setResult(null); setLimitError(null); }
  };

  const [limitError, setLimitError] = useState(null);

  const analyze = async () => {
    if (!file) return;
    setLoading(true);
    setLimitError(null);
    track("ai_start", { feature: "lab" });
    try {
      const telegramId = localStorage.getItem("vetai_telegram_id");
      const language = getLang();
      const form = new FormData();
      form.append("file", file);
      const pet = JSON.parse(localStorage.getItem("vetai_user") || "{}").petType;
      if (pet) form.append("species", language === "en" ? pet : pet === "dog" ? "собаки" : "кошки");
      form.append("language", language);

      const res = await apiFetch("diagnosis/lab-results", {
        method: "POST",
        headers: { "x-telegram-id": telegramId },
        body: form,
      });

      if (res.status === 429) {
        setLimitError(t("labLimitExhausted"));
        track("ai_failure", { feature: "lab", reason: "limit" });
        return;
      }

      const data = await res.json();
      if (!data.summary?.trim()) throw new Error("Empty AI result");
      setResult(data);
      track("ai_success", { feature: "lab", has_anomalies: !!(data.anomalies?.length) });
    } catch (err) {
      console.error(err);
      const isServerDown = err.message?.includes("Failed to fetch") || err.message?.includes("NetworkError") || err.message?.includes("503");
      setLimitError(err.message === "HTTP 422" ? t("labUnreadable") : isServerDown ? t("serverOverloaded") : t("chatError"));
      track("ai_failure", { feature: "lab", reason: isServerDown ? "server_down" : "error" });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="px-4 py-6">
      <h1 className="text-xl font-bold mb-4 text-gray-900">{t("labTitle")}</h1>
      <p className="text-sm text-gray-600 mb-6">
        {t("labSubtitle")}
      </p>

      <button
        onClick={() => fileRef.current.click()}
        className="w-full h-32 border-2 border-dashed border-gray-300 rounded-2xl flex flex-col items-center justify-center gap-2 text-gray-400 hover:border-tg-blue transition-colors"
      >
        <FileText size={32} />
        <span className="font-medium text-sm">
          {file ? file.name : t("labFilePrompt")}
        </span>
      </button>

      <input
        ref={fileRef}
        type="file"
        accept="image/*,.pdf"
        onChange={handleFile}
        className="hidden"
      />

      {file && !result && (
        <button
          onClick={analyze}
          disabled={loading}
          className="w-full mt-4 bg-tg-blue text-white font-semibold py-3 rounded-xl flex items-center justify-center gap-2 disabled:opacity-50"
        >
          {loading ? <Loader2 className="animate-spin" size={20} /> : <Upload size={20} />}
          {loading ? t("labRecognizing") : t("labDecode")}
        </button>
      )}

      {/* Limit error */}
      {limitError && (
        <div className="mt-4 p-4 rounded-2xl bg-red-50 border border-red-200 text-center text-sm text-red-600 font-medium">
          {limitError}
        </div>
      )}

      {result && (
        <div className="mt-4 space-y-3">
          <LabValues values={result.parsed_values} />
          {result.anomalies?.length > 0 && (
            <div className="p-4 rounded-2xl bg-red-50 border border-red-100">
              <div className="font-bold text-red-600 mb-2">{t("labAnomalies")}</div>
              {result.anomalies.map((a, i) => (
                <div key={i} className="text-sm text-red-700">• {typeof a === "string" ? a : JSON.stringify(a)}</div>
              ))}
            </div>
          )}

          {result.diagnosis && (
            <div className="p-4 rounded-2xl bg-yellow-50 border border-yellow-200">
              <div className="font-bold text-yellow-700 mb-2">{t("labDiagnosis")}</div>
              <div className="text-sm text-gray-700">{result.diagnosis}</div>
            </div>
          )}

          <div className="p-4 rounded-2xl bg-blue-50 border border-blue-100">
            <div className="font-bold text-tg-blue mb-2">{t("labConclusion")}</div>
            <div className="text-sm text-gray-700">{result.summary}</div>
          </div>

          <div className="text-xs text-gray-400 text-center px-4">
            {t("labDisclaimer")}
          </div>
          {result.diagnosis_id && <StarRating diagnosisId={result.diagnosis_id} />}
          <button
            onClick={() => shareResult(result.diagnosis || null)}
            className="w-full flex items-center justify-center gap-2 text-sm font-medium text-tg-blue border border-tg-blue/30 rounded-xl py-2.5 active:opacity-70"
          >
            <Share2 size={16} /> {t("shareResult")}
          </button>
        </div>
      )}
    </div>
  );
}
