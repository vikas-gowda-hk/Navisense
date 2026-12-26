import { useQuery } from "@tanstack/react-query";
import { CloudSun, Mountain, Navigation, Siren, TrafficCone } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertLayer, MapView, RoadLayer, VehicleLayer } from "../components/MapView";
import { PlaceSelect, useRoads } from "../components/pickers";
import { AlertItem, Empty, ErrorNote, Loading } from "../components/ui";
import { useI18n } from "../context/I18n";
import { useLive } from "../context/Live";
import { get } from "../lib/api";
import type { LatLon, MapAlert, Text, Weather } from "../lib/types";

export interface Dashboard {
  near: Text; weather: Weather; traffic: { level: number; incidents: number }; ghat_vehicles: number; alerts: MapAlert[]; simulation: boolean;
}

export function Home() {
  const { t, pick } = useI18n();
  const { vehicles } = useLive();
  const navigate = useNavigate();
  const [here, setHere] = useState<LatLon>([12.2958, 76.6394]);
  const [from, setFrom] = useState("mysuru");
  const [to, setTo] = useState("");
  const [missing, setMissing] = useState(false);
  const roads = useRoads().data ?? [];
  const { data, error, refetch } = useQuery({
    queryKey: ["dashboard", here], queryFn: () => get<Dashboard>("/dashboard", { lat: here[0], lon: here[1] }), refetchInterval: 60_000, placeholderData: (old) => old });
  const search = (e: FormEvent) => {
    e.preventDefault();
    if (!from || !to || from === to) return setMissing(true);
    navigate(`/routes?from=${from}&to=${to}`);
  };
  const busy = data && (data.traffic.level >= 55 ? "high" : data.traffic.level >= 30 ? "moderate" : "low");
  return (
    <div className="flex min-h-full flex-col lg:h-full lg:flex-row-reverse">
      <div className="h-[42vh] shrink-0 lg:h-full lg:flex-1">
        <MapView onLocate={setHere}><RoadLayer roads={roads} faint /><AlertLayer alerts={data?.alerts ?? []} /><VehicleLayer vehicles={vehicles} /></MapView>
      </div>
      <div className="flex flex-col gap-5 p-4 sm:p-5 lg:w-[400px] lg:shrink-0 lg:overflow-y-auto lg:border-r lg:border-line">
        <form onSubmit={search} noValidate>
          <h1 className="mb-3 text-2xl">{t("home_title")}</h1>
          <div className="grid gap-2">
            <label className="grid grid-cols-[3.5rem_1fr] items-center gap-2"><span className="text-soft">{t("from")}</span><PlaceSelect value={from} onChange={setFrom} /></label>
            <label className="grid grid-cols-[3.5rem_1fr] items-center gap-2"><span className="text-soft">{t("to")}</span><PlaceSelect value={to} onChange={(v) => { setTo(v); setMissing(false); }} /></label>
          </div>
          {missing && <p role="alert" className="mt-2 text-sm text-danger">{t("err_same_place")}</p>}
          <button type="submit" className="btn-main mt-3 w-full"><Navigation className="size-4" aria-hidden />{t("compare_routes")}</button>
        </form>
        {error ? <ErrorNote error={error} retry={refetch} /> : !data ? <Loading /> : (
          <>
            <section aria-label={t("now_near", { place: pick(data.near) })}>
              <h2 className="mb-1 text-lg">{t("now_near", { place: pick(data.near) })}</h2>
              <ul className="divide-y divide-line">
                <li><Link to="/weather" className="flex min-h-13 items-center gap-3 py-2 hover:text-signlight"><CloudSun className="size-5 text-soft" aria-hidden />
                  <span className="flex-1">{t(`w_${data.weather.condition}`)}{data.weather.source === "sample" && <span className="block text-sm text-soft">{t("sample_weather")}</span>}</span><strong>{Math.round(data.weather.temperature_c)} °C</strong></Link></li>
                <li><Link to="/traffic" className="flex min-h-13 items-center gap-3 py-2 hover:text-signlight"><TrafficCone className="size-5 text-soft" aria-hidden />
                  <span className="flex-1">{t(`busy_${busy!}`)}<span className="block text-sm text-soft">{t("typical_hour")}</span></span><strong>{t("incidents_n", { n: data.traffic.incidents })}</strong></Link></li>
                <li><Link to="/ghats" className="flex min-h-13 items-center gap-3 py-2 hover:text-signlight"><Mountain className="size-5 text-soft" aria-hidden />
                  <span className="flex-1">{t("ghat_sharing")}</span><strong>{data.ghat_vehicles}</strong></Link></li>
              </ul>
            </section>
            <section><h2 className="text-lg">{t("active_alerts")}</h2>
              {data.alerts.length ? data.alerts.slice(0, 8).map((a) => <AlertItem key={a.id} category={a.category} severity={a.severity} title={pick(a.text.title)} body={pick(a.text.body)} simulated={a.is_simulated} footer={t("km_away", { n: a.distance_km })} />)
                : <div className="mt-2"><Empty>{t("no_alerts")}</Empty></div>}
            </section>
            <Link to="/emergency" className="btn-danger lg:hidden"><Siren className="size-5" aria-hidden />{t("nav_emergency")}</Link>
          </>
        )}
      </div>
    </div>
  );
}
