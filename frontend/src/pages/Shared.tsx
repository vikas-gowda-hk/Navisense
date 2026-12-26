import { useQuery } from "@tanstack/react-query";
import { MapPin } from "lucide-react";
import { Marker, Polyline } from "react-leaflet";
import { useParams } from "react-router-dom";
import { MapView, pinIcon } from "../components/MapView";
import { ErrorNote, Loading } from "../components/ui";
import { useI18n, type StringKey } from "../context/I18n";
import { get } from "../lib/api";
import { ago, dayClock } from "../lib/format";
import type { LatLon, Text, VehicleType } from "../lib/types";

interface SharedTrip { names: { origin: Text; destination: Text }; vehicle: VehicleType; status: string; depart_at: string; arrive_at: string; lines: LatLon[][]; lat: number | null; lon: number | null; last_seen_at: string | null }
export function Shared() {
  const { token } = useParams();
  const { t, pick, locale } = useI18n();
  const { data, error } = useQuery({ queryKey: ["shared", token], queryFn: () => get<SharedTrip>(`/shared/${token}`), refetchInterval: 30_000, retry: false });
  if (error) return <div className="page"><ErrorNote error={error} /></div>;
  if (!data) return <Loading />;
  return (
    <div className="flex h-full flex-col"><header className="p-4 sm:p-5"><h1 className="text-2xl">{pick(data.names.origin)} – {pick(data.names.destination)}</h1><p className="text-soft">{t(`v_${data.vehicle}`)}, {t(`trip_${data.status}` as StringKey)}. {dayClock(data.depart_at, locale)}</p><p>{data.last_seen_at ? t("last_seen", { ago: ago(data.last_seen_at, t) }) : t("no_location_yet")}</p></header>
      <div className="min-h-72 flex-1"><MapView fit={data.lines.flatMap((l) => [l[0], l[l.length - 1]])}>{data.lines.map((l, i) => <Polyline key={i} positions={l} pathOptions={{ color: "#4C8DF6", weight: 5 }} />)}{data.lat !== null && <Marker position={[data.lat, data.lon!]} icon={pinIcon(<MapPin size={18} />, "#3cc783", 34, true)} />}</MapView></div></div>
  );
}
