import { useQuery } from "@tanstack/react-query";
import { Link, Navigate } from "react-router-dom";
import { MapView, RoadLayer, VehicleLayer } from "../components/MapView";
import { useRoads } from "../components/pickers";
import { ErrorNote, Loading, PageTitle, Tag } from "../components/ui";
import { VehicleIcon } from "../components/VehicleIcon";
import { useAuth } from "../context/Auth";
import { useI18n } from "../context/I18n";
import { useLive } from "../context/Live";
import { get } from "../lib/api";
import type { LiveVehicle, Vehicle } from "../lib/types";

interface FleetData { company: string; gps_opt_in: boolean; online: number; in_ghat: number; vehicles: (Vehicle & { online: boolean; speed_kmh: number | null; road_name: string | null; in_ghat: boolean; lat: number | null; lon: number | null; age_s: number | null })[] }
export function Fleet() {
  const { t } = useI18n();
  const { user, loading } = useAuth();
  const roads = useRoads().data ?? [];
  const { vehicles } = useLive();
  const { data, error, refetch } = useQuery({ queryKey: ["fleet"], queryFn: () => get<FleetData>("/fleet/overview"), refetchInterval: 5000, enabled: user?.role === "fleet_operator" });
  if (loading) return <Loading />;
  if (user?.role !== "fleet_operator") return <Navigate to="/" replace />;
  if (error) return <div className="page"><ErrorNote error={error} retry={refetch} /></div>;
  if (!data) return <Loading />;
  const mine: LiveVehicle[] = data.vehicles.filter((v) => v.online).map((v) => ({ id: v.pseudonym, category: v.category, lat: v.lat!, lon: v.lon!, speed_kmh: v.speed_kmh!, road: null, direction: 0, chainage_m: null, age_s: v.age_s ?? 0, is_simulated: false }));
  return (
    <div className="page"><PageTitle title={data.company}>{t("fleet_intro")}</PageTitle>
      <dl className="mb-5 grid grid-cols-3 gap-4">{([["my_vehicles", data.vehicles.length], ["online_now", data.online], ["on_ghats", data.in_ghat]] as const).map(([k, n]) => <div key={k}><dt className="text-soft">{t(k)}</dt><dd className="text-3xl font-bold">{n}</dd></div>)}</dl>
      <div className="grid gap-5 lg:grid-cols-[1fr_380px]"><div className="h-[46vh] overflow-hidden rounded-lg border border-line lg:h-[60vh]"><MapView><RoadLayer roads={roads} faint /><VehicleLayer vehicles={[...vehicles.filter((v) => !mine.some((m) => m.id === v.id)), ...mine]} /></MapView></div>
        <div><ul>{data.vehicles.map((v) => <li key={v.id} className="flex items-center gap-3 border-b border-line py-3"><VehicleIcon type={v.category} className="size-6 text-soft" /><div className="flex-1"><p className="font-semibold">{v.label} <span className="font-normal text-soft">{v.pseudonym}</span></p><p className="text-sm text-soft">{v.online ? `${v.speed_kmh} km/h, ${v.road_name ?? t("off_network")}` : t("not_sharing")}</p></div><Tag color={v.online ? "#3cc783" : undefined}>{t(v.online ? "online" : "offline")}</Tag></li>)}</ul><p className="mt-4 text-soft">{t("fleet_how")} <Link className="link" to="/profile">{t("my_vehicles")}</Link></p></div></div>
    </div>
  );
}
