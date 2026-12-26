import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useQuery } from "@tanstack/react-query";
import { LocateFixed, Moon, Sun } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { GeoJSON, MapContainer, Marker, Pane, Polyline, Popup, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";
import { useI18n } from "../context/I18n";
import { SEVERITY_COLOR } from "../lib/format";
import type { LatLon, LiveVehicle, MapAlert, Road } from "../lib/types";
import { usePlaces } from "./pickers";
import { CATEGORY_ICON, SimTag } from "./ui";
import { VehicleIcon } from "./VehicleIcon";

const TILE_URL: string = import.meta.env.VITE_MAP_TILE_URL || "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const TILE_CREDIT: string = import.meta.env.VITE_MAP_ATTRIBUTION || '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
const BIG_TOWNS = new Set(["mysuru", "bengaluru", "mangaluru", "hassan", "shivamogga", "madikeri", "chikkamagaluru", "udupi", "tumakuru", "gundlupet"]);

const MEDIUM_TOWNS = new Set(["mandya", "sakleshpur", "belur", "ujire", "sullia", "hunsur", "kutta", "agumbe", "tiptur", "kadur", "thirthahalli", "ramanagara"]);

function useOutline() {
  return useQuery({ queryKey: ["outline"], staleTime: Infinity, queryFn: async () => (await fetch("/karnataka.json")).json() as Promise<GeoJSON.FeatureCollection> });
}

/** Moves the map when `points` changes, for example when another route is chosen. */
function FitTo({ points }: { points?: LatLon[] }) {
  const map = useMap();
  const key = points?.length ? `${points[0]}|${points[points.length - 1]}|${points.length}` : "";
  useEffect(() => {
    if (points?.length) map.fitBounds(L.latLngBounds(points), { padding: [28, 28], maxZoom: 15, animate: false });
  }, [key, map]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}
function KeepSize() {
  const map = useMap();
  useEffect(() => {
    map.attributionControl?.setPrefix("Leaflet");
    const observer = new ResizeObserver(() => map.invalidateSize());
    observer.observe(map.getContainer());
    return () => observer.disconnect();
  }, [map]);
  return null;
}
function PlaceLabels() {
  const { pick } = useI18n();
  const places = usePlaces().data ?? [];
  const [zoom, setZoom] = useState(useMap().getZoom());
  useMapEvents({ zoomend: (e) => setZoom(e.target.getZoom()) });
  const shown = places.filter((p) => (zoom >= 9 ? true : zoom >= 8 ? p.selectable && !/\((TN|KL)\)/.test(p.name.en) && (BIG_TOWNS.has(p.slug) || MEDIUM_TOWNS.has(p.slug)) : BIG_TOWNS.has(p.slug)));
  return shown.map((p) => (
    <Marker key={p.slug} position={[p.lat, p.lon]} interactive={false} keyboard={false}
      icon={L.divIcon({ className: "", iconSize: [7, 7], html: '<span style="display:block;width:7px;height:7px;border-radius:9px;background:#eaf1fb;border:1px solid #0a1730"></span>' })}>
      <Tooltip permanent direction="right" className="place-label" offset={[2, 0]}>{pick(p.name)}</Tooltip>
    </Marker>
  ));
}
function LocateButton({ onFound }: { onFound?: (at: LatLon) => void }) {
  const map = useMap();
  const { t } = useI18n();
  const [state, setState] = useState<"idle" | "busy" | "failed">("idle");
  const locate = () => {
    if (!navigator.geolocation) return setState("failed");
    setState("busy");
    navigator.geolocation.getCurrentPosition((p) => {
      const at: LatLon = [p.coords.latitude, p.coords.longitude];
      map.setView(at, 12); onFound?.(at); setState("idle");
    }, () => setState("failed"), { enableHighAccuracy: true, timeout: 10_000 });
  };
  return (
    <>
      <button type="button" onClick={locate} aria-label={t("my_location")} title={t("my_location")} className="grid size-10 place-items-center rounded-md border border-line bg-panel hover:border-signlight">
        <LocateFixed className={`size-5 ${state === "busy" ? "animate-pulse" : ""}`} aria-hidden />
      </button>
      {state === "failed" && <p role="alert" className="absolute top-0 right-12 w-52 rounded-md border border-danger bg-panel p-2 text-sm">{t("location_failed")}</p>}
    </>
  );
}

export function MapView({ children, fit, className = "h-full", labels = true, onLocate }: {
  children?: ReactNode; fit?: LatLon[]; className?: string; labels?: boolean; onLocate?: (at: LatLon) => void;
}) {
  const { t } = useI18n();
  const outline = useOutline().data;
  const loaded = useRef(false), failures = useRef(0);
  const [tilesMissing, setTilesMissing] = useState(false);
  const [dark, setDark] = useState(true);
  return (
    <div className={`relative isolate overflow-hidden ${dark ? "map-dark" : ""} ${className}`}>
      <MapContainer center={[12.75, 76.1]} zoom={8} minZoom={6} className="h-full w-full" attributionControl zoomControl={false}>
        <TileLayer url={TILE_URL} attribution={TILE_CREDIT} maxZoom={19} eventHandlers={{
          tileload: () => { loaded.current = true; setTilesMissing(false); },
          tileerror: () => { failures.current += 1; if (!loaded.current && failures.current > 3) setTilesMissing(true); },
        }} />
        {outline && tilesMissing && <Pane name="outline" style={{ zIndex: 250 }}><GeoJSON data={outline} interactive={false} style={(f) => f?.properties.kind === "state"
          ? { color: "#5d86c9", weight: 2, fillColor: "#142a52", fillOpacity: 1 } : { color: "#2c4a7c", weight: 0.8, fill: false }} /></Pane>}
        {labels && <PlaceLabels />}
        <FitTo points={fit} />
        <KeepSize />
        {children}
        <div className="absolute top-3 right-3 z-[1000] flex flex-col gap-2">
          <LocateButton onFound={onLocate} />
          {!tilesMissing && (
            <button type="button" onClick={() => setDark(!dark)} aria-label={t("map_style")} title={t("map_style")} className="grid size-10 place-items-center rounded-md border border-line bg-panel hover:border-signlight">
              {dark ? <Sun className="size-5" aria-hidden /> : <Moon className="size-5" aria-hidden />}
            </button>
          )}
        </div>
      </MapContainer>
      {tilesMissing && <p className="pointer-events-none absolute bottom-6 left-2 z-[1000] max-w-[70%] rounded bg-night/85 px-2 py-1 text-xs text-soft">{t("map_offline")}</p>}
    </div>
  );
}

// ---- layers --------------------------------------------------------------------------------------------

const iconCache = new Map<string, L.DivIcon>();
function vehicleIcon(v: LiveVehicle, highlight: boolean): L.DivIcon {
  const heavy = v.category === "bus" || v.category === "truck";
  const key = `${v.category}|${v.direction}|${highlight}|${v.age_s > 10}|${v.is_simulated}`;
  const saved = iconCache.get(key);
  if (saved) return saved;
  const size = heavy ? 32 : 26;
  const color = v.age_s > 10 ? "#64748b" : highlight ? "#1f6feb" : heavy ? "#c2571a" : "#28446f";
  const icon = L.divIcon({
    className: "vehicle-pin", iconSize: [size, size], iconAnchor: [size / 2, size / 2],
    html: renderToStaticMarkup(
      <span className="pin relative" style={{ width: size, height: size, background: color, borderStyle: v.is_simulated ? "dashed" : "solid", borderColor: "#fff" }}>
        <VehicleIcon type={v.category} color="#fff" size={heavy ? 18 : 15} />
      </span>),
  });
  iconCache.set(key, icon);
  return icon;
}

export function VehicleLayer({ vehicles, selected, onSelect }: { vehicles: LiveVehicle[]; selected?: string | null; onSelect?: (id: string) => void }) {
  const { t } = useI18n();
  return vehicles.map((v) => (
    <Marker key={v.id} position={[v.lat, v.lon]} icon={vehicleIcon(v, v.id === selected)} zIndexOffset={v.id === selected ? 900 : 500}
      title={`${t(`v_${v.category}`)} ${v.id}`} eventHandlers={onSelect ? { click: () => onSelect(v.id) } : undefined}>
      {!onSelect && (
        <Popup>
          <strong>{t(`v_${v.category}`)}</strong> {v.is_simulated && <SimTag />}
          <p>{v.id}</p><p>{t("speed_now", { n: v.speed_kmh })}. {t("data_age", { n: v.age_s })}.</p>
        </Popup>
      )}
    </Marker>
  ));
}

export function pinIcon(node: ReactNode, color: string, size = 30, pulse = false): L.DivIcon {
  return L.divIcon({
    className: "", iconSize: [size, size], iconAnchor: [size / 2, size / 2],
    html: renderToStaticMarkup(<span className={`pin relative ${pulse ? "pulse" : ""}`} style={{ width: size, height: size, background: "#0f2040", borderColor: color, color }}>{node}</span>),
  });
}

export function AlertLayer({ alerts }: { alerts: MapAlert[] }) {
  const { pick } = useI18n();
  return alerts.map((a) => {
    const Icon = CATEGORY_ICON[a.category];
    return (
      <Marker key={a.id} position={a.point} zIndexOffset={400} title={pick(a.text.title)} icon={pinIcon(<Icon size={16} />, SEVERITY_COLOR[a.severity], 32, a.severity === "critical")}>
        <Popup><strong>{pick(a.text.title)}</strong> {a.is_simulated && <SimTag />}<p>{pick(a.text.body)}</p></Popup>
      </Marker>
    );
  });
}

export function RoadLayer({ roads, faint }: { roads: Road[]; faint?: boolean }) {
  const { t } = useI18n();
  return roads.map((r) => (
    <Polyline key={r.slug} positions={r.line} pathOptions={{ color: r.ghat ? "#f5b13d" : r.forest ? "#3cc783" : "#5f86c4", weight: r.ghat || r.forest ? 4 : 2.5, opacity: faint ? 0.45 : 0.9 }}>
      <Popup><strong>{r.name}</strong><p>{t("km_approx", { n: r.length_km })}</p></Popup>
    </Polyline>
  ));
}

/** Lets the user point at a place on the map. */
export function PickLayer({ value, onPick }: { value: LatLon | null; onPick: (at: LatLon) => void }) {
  useMapEvents({ click: (e) => onPick([+e.latlng.lat.toFixed(5), +e.latlng.lng.toFixed(5)]) });
  return value && <Marker position={value} icon={L.divIcon({ className: "", iconSize: [22, 22], html: '<span class="pin" style="width:22px;height:22px;background:#1f6feb"></span>' })} />;
}
