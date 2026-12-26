import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Polyline, Popup } from "react-leaflet";
import { AlertLayer, MapView, RoadLayer, VehicleLayer } from "../components/MapView";
import { useRoads } from "../components/pickers";
import { SimTag } from "../components/ui";
import { useI18n, type StringKey } from "../context/I18n";
import { useLive } from "../context/Live";
import { get } from "../lib/api";
import type { WildlifeReport } from "../lib/types";
import type { Dashboard } from "./Home";

const LAYERS: { id: string; key: StringKey; color: string }[] = [
  { id: "ghats", key: "layer_ghats", color: "#f5b13d" }, { id: "forests", key: "layer_forests", color: "#3cc783" }, { id: "roads", key: "layer_roads", color: "#5f86c4" },
  { id: "vehicles", key: "layer_vehicles", color: "#c2571a" }, { id: "wildlife", key: "layer_wildlife", color: "#f5696d" }, { id: "incidents", key: "layer_incidents", color: "#ff8f4a" },
];

export function WildlifeStretches({ reports }: { reports: WildlifeReport[] }) {
  const { t, pick } = useI18n();
  return reports.filter((r) => r.stretch).map((r) => (
    <Polyline key={r.id} positions={r.stretch!} pathOptions={{ color: r.status === "verified" ? "#f5696d" : "#f5b13d", weight: 11, opacity: 0.75, dashArray: r.status === "verified" ? undefined : "4 14" }}>
      <Popup><strong>{pick(r.animal)}</strong> {r.is_simulated && <SimTag />}<p>{t(`ws_${r.status}`)}. {r.place && pick(r.place)}</p></Popup>
    </Polyline>
  ));
}

export function LiveMap() {
  const { t } = useI18n();
  const { vehicles } = useLive();
  const [on, setOn] = useState<Record<string, boolean>>(Object.fromEntries(LAYERS.map((l) => [l.id, true])));
  const roads = (useRoads().data ?? []).filter((r) => (r.ghat ? on.ghats : r.forest ? on.forests : on.roads));
  const alerts = useQuery({ queryKey: ["dashboard", "map"], queryFn: () => get<Dashboard>("/dashboard") }).data?.alerts ?? [];
  const wildlife = useQuery({ queryKey: ["wildlife"], queryFn: () => get<WildlifeReport[]>("/wildlife") }).data ?? [];
  return (
    <div className="relative h-full min-h-[70vh]">
      <h1 className="sr-only">{t("nav_map")}</h1>
      <MapView><RoadLayer roads={roads} />{on.wildlife && <WildlifeStretches reports={wildlife} />}
        <AlertLayer alerts={alerts.filter((a) => (a.category === "wildlife" ? on.wildlife : on.incidents))} />{on.vehicles && <VehicleLayer vehicles={vehicles} />}</MapView>
      <fieldset className="panel absolute top-3 left-3 z-[1000] max-w-[calc(100%-5rem)] p-3">
        <legend className="sr-only">{t("map_layers")}</legend>
        <div className="grid grid-cols-2 gap-x-4 sm:grid-cols-1">
          {LAYERS.map((l) => (
            <label key={l.id} className="flex min-h-9 cursor-pointer items-center gap-2 text-sm font-semibold">
              <input type="checkbox" className="size-4 accent-sign" checked={on[l.id]} onChange={(e) => setOn({ ...on, [l.id]: e.target.checked })} />
              <span className="h-1 w-4 rounded" style={{ background: l.color }} aria-hidden />{t(l.key)}</label>
          ))}
        </div>
      </fieldset>
    </div>
  );
}
