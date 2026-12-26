import { useState } from "react";
import { useI18n } from "../context/I18n";
import type { LatLon } from "../lib/types";
import { MapView, PickLayer } from "./MapView";

export function ReportLocation({ value, onChange, error }: { value: LatLon | null; onChange: (at: LatLon) => void; error?: boolean }) {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const locate = () => {
    setBusy(true); setFailed(false);
    navigator.geolocation?.getCurrentPosition((p) => { onChange([+p.coords.latitude.toFixed(5), +p.coords.longitude.toFixed(5)]); setBusy(false); }, () => { setFailed(true); setBusy(false); }, { enableHighAccuracy: true, timeout: 10_000 });
  };
  return (
    <fieldset>
      <legend className="mb-1 font-semibold">{t("location")}</legend>
      <div className="mb-2 flex flex-wrap items-center gap-3"><button type="button" className="btn-quiet" onClick={locate} disabled={busy}>{t("use_my_location")}</button><span className="text-sm text-soft">{t("or_tap_map")}</span></div>
      <div className={`h-60 overflow-hidden rounded-md border ${error ? "border-danger" : "border-line"}`}><MapView onLocate={onChange}><PickLayer value={value} onPick={onChange} /></MapView></div>
      <p className={`mt-1 text-sm ${error || failed ? "text-danger" : "text-soft"}`} role={error || failed ? "alert" : undefined}>{failed ? t("location_failed") : value ? t("location_set", { at: value.join(", ") }) : t("location_needed")}</p>
    </fieldset>
  );
}
