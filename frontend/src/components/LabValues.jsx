import { t } from "../i18n";

export default function LabValues({ values }) {
  const rows = Object.entries(values || {});
  if (!rows.length) return null;
  return (
    <details open className="p-3 bg-white border border-gray-200 rounded-xl">
      <summary className="cursor-pointer font-semibold text-sm text-gray-900">
        {t("labValues")} ({rows.length})
      </summary>
      <p className="text-xs text-gray-600 my-2">{t("labCompare")}</p>
      <dl className="divide-y divide-gray-100 text-sm">
        {rows.map(([name, value]) => (
          <div className="flex items-start gap-2 py-2 break-words" key={name}>
            <dt className="w-1/3 font-semibold text-gray-800">{name}</dt>
            <dd className="flex-1 min-w-0 text-gray-700 tabular-nums">
              {typeof value === "object" ? JSON.stringify(value) : String(value)}
            </dd>
          </div>
        ))}
      </dl>
    </details>
  );
}
