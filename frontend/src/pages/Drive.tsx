import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ErrorNote, Field, Loading, PageTitle } from "../components/ui";
import { useAuth } from "../context/Auth";
import { useI18n } from "../context/I18n";
import { useLive } from "../context/Live";
import { api, get } from "../lib/api";
import { nearestBend, refreshOfflinePack } from "../lib/offlineGhat";
import type { Advice, LatLon, LiveVehicle, Vehicle } from "../lib/types";
import { speak } from "../lib/voice";
import { AdvicePanel } from "./Ghats";

interface GpsReply { advice: Advice | null; road: string | null; direction: number; km: number | null }

/** Shares the phone's GPS, with permission, and shows large, simple warnings. */
export function Drive() {
  const { t, pick, lang } = useI18n();
  const { user, setUser } = useAuth();
  const { vehicles } = useLive();
  const cars = useQuery({ queryKey: ["vehicles"], queryFn: () => get<Vehicle[]>("/vehicles"), enabled: !!user });
  const [vehicleId, setVehicleId] = useState<number | null>(null);
  const [sharing, setSharing] = useState(false);
  const [at, setAt] = useState<{ point: LatLon; speed: number; accuracy: number } | null>(null);
  const [reply, setReply] = useState<GpsReply | null>(null);
  const [offline, setOffline] = useState(false);
  const [problem, setProblem] = useState<unknown>(null);
  const [gpsDenied, setGpsDenied] = useState(false);
  const spoken = useRef(""), busy = useRef(false);
  const vehicle = cars.data?.find((v) => v.id === vehicleId) ?? cars.data?.[0];

  useEffect(() => { refreshOfflinePack().catch(() => undefined); }, []);
  useEffect(() => {
    if (!sharing || !vehicle) return;
    let lock: WakeLockSentinel | undefined;
    navigator.wakeLock?.request("screen").then((l) => { lock = l; }).catch(() => undefined);
    const watch = navigator.geolocation.watchPosition(async ({ coords, timestamp }) => {
      const speed = Math.max(0, (coords.speed ?? 0) * 3.6);
      setGpsDenied(false);
      setAt({ point: [coords.latitude, coords.longitude], speed, accuracy: coords.accuracy });
      if (busy.current) return;
      busy.current = true;
      try {
        const { data } = await api.post<GpsReply>("/gps", { vehicle_id: vehicle.id, lat: coords.latitude, lon: coords.longitude, speed_kmh: Math.min(speed, 250), accuracy_m: Math.min(coords.accuracy, 5000), recorded_at: new Date(timestamp).toISOString() }, { timeout: 5000 });
        setReply(data); setOffline(false); setProblem(null);
      } catch (e) {
        if ((e as { response?: unknown }).response) { setProblem(e); setSharing(false); } else { setOffline(true); setReply(null); }
      } finally { busy.current = false; }
    }, (e) => { if (e.code === e.PERMISSION_DENIED) { setGpsDenied(true); setSharing(false); } }, { enableHighAccuracy: true, maximumAge: 1000, timeout: 20_000 });
    return () => { navigator.geolocation.clearWatch(watch); void lock?.release(); api.delete(`/gps/${vehicle.id}`).catch(() => undefined); };
  }, [sharing, vehicle?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const bend = offline && at ? nearestBend(at.point) : null;
  useEffect(() => {
    const key = bend ? `${bend.turn.lat}` : "";
    if (key && key !== spoken.current) speak({ en: "Blind bend ahead. Live information is not available. Slow down.", kn: "ಮುಂದೆ ಕಾಣದ ತಿರುವು. ನೇರ ಮಾಹಿತಿ ಲಭ್ಯವಿಲ್ಲ. ನಿಧಾನವಾಗಿ ಹೋಗಿ." }, lang);
    spoken.current = key;
  }, [bend, lang]);

  if (!user) return <div className="page"><PageTitle title={t("drive_mode")}>{t("drive_intro")}</PageTitle><Link className="btn-main" to="/login?next=/drive">{t("login")}</Link></div>;
  if (cars.isLoading) return <Loading />;
  const allow = async () => { try { setUser((await api.patch("/users/me", { gps_opt_in: true })).data); setProblem(null); } catch (e) { setProblem(e); } };
  const me: LiveVehicle | null = at && vehicle ? { id: vehicle.pseudonym, category: vehicle.category, lat: at.point[0], lon: at.point[1], speed_kmh: at.speed, road: reply?.road ?? null, direction: reply?.direction ?? 0, chainage_m: null, age_s: 0, is_simulated: false } : null;
  return (
    <div className="page max-w-xl">
      <PageTitle title={t("drive_mode")}>{t("drive_intro")}</PageTitle>
      <div className="grid gap-4">
        {problem != null && <ErrorNote error={problem} />}
        {gpsDenied && <p role="alert" className="rounded-md border border-danger p-3">{t("location_failed")}</p>}
        {!vehicle ? <p>{t("need_vehicle")} <Link className="link" to="/profile">{t("add_vehicle")}</Link></p>
          : !user.gps_opt_in ? <div className="panel p-4"><h2 className="text-lg">{t("consent_title")}</h2><p className="my-2 text-soft">{t("consent_body")}</p><button type="button" className="btn-main" onClick={allow}>{t("consent_yes")}</button></div>
            : !sharing ? <><Field label={t("vehicle")}><select className="input" value={vehicle.id} onChange={(e) => setVehicleId(+e.target.value)}>{cars.data!.map((v) => <option key={v.id} value={v.id}>{v.label} ({t(`v_${v.category}`)})</option>)}</select></Field>
              <button type="button" className="btn-main min-h-14 text-lg" onClick={() => { setSharing(true); speak({ en: "Drive mode is on.", kn: "ಡ್ರೈವ್ ಮೋಡ್ ಆನ್ ಆಗಿದೆ." }, lang); }}>{t("start_sharing")}</button></>
              : <>
                <div className="flex items-end justify-between rounded-lg border border-line bg-panel p-4"><p><span className="text-5xl font-extrabold">{Math.round(at?.speed ?? 0)}</span> km/h</p><p className="text-right text-soft">{at ? t("gps_accuracy", { n: Math.round(at.accuracy) }) : t("waiting_gps")}<br />{reply?.km != null && `km ${reply.km}`}</p></div>
                {offline ? <div role="alert" className="rounded-lg border-3 border-caution bg-panel p-4"><p className="text-xl font-extrabold text-caution">{bend ? t("offline_bend", { n: Math.round(bend.distance / 10) * 10 }) : t("offline_title")}</p>{bend && <p>{pick(bend.turn.ghat)}</p>}<p className="mt-1">{t("offline_body")}</p></div>
                  : me && <AdvicePanel advice={reply?.advice ?? undefined} me={me} vehicles={vehicles} />}
                <button type="button" className="btn-quiet min-h-14 text-lg" onClick={() => { setSharing(false); setReply(null); }}>{t("stop_sharing")}</button>
              </>}
        <p className="text-sm text-soft">{t("drive_limits")}</p>
      </div>
    </div>
  );
}
