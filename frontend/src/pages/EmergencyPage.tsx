import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Mail, Phone, Siren, Trash2 } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Empty, ErrorNote, Field, Loading, PageTitle, SubmitButton, Tag } from "../components/ui";
import { useAuth } from "../context/Auth";
import { useI18n, type StringKey } from "../context/I18n";
import { api, get } from "../lib/api";
import { dayClock } from "../lib/format";
import type { Emergency } from "../lib/types";

interface Contact { id: number; name: string; relation: string | null; email: string | null; phone: string | null }
const KINDS = ["sos", "accident", "breakdown", "medical", "wildlife"] as const;
const HOLD_MS = 1500;

export function EventCard({ event, onClose }: { event: Emergency; onClose?: (status: "resolved" | "cancelled") => void }) {
  const { t, locale } = useI18n();
  return (
    <article className="panel p-4"><h3 className="flex flex-wrap items-center gap-2 text-lg">{t(`ek_${event.kind}` as StringKey)}{event.user && <span className="text-soft">{event.user}</span>}<Tag color={event.status === "active" ? "#f5696d" : undefined}>{t(`es_${event.status}` as StringKey)}</Tag>{event.is_demo && <Tag color="#e8c4f1">{t("demo")}</Tag>}</h3>
      <p className="text-soft">{dayClock(event.created_at, locale)}. {event.lat !== null ? <a className="link" target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/?mlat=${event.lat}&mlon=${event.lon}#map=16/${event.lat}/${event.lon}`}>{t("see_location")}</a> : t("location_not_shared")}</p>
      {event.message && <p className="mt-1">{event.message}</p>}
      <ul className="mt-2 grid gap-1">{event.deliveries.length ? event.deliveries.map((d, i) => <li key={i} className="flex gap-2"><strong>{d.contact}</strong><span className={d.status === "sent" ? "text-safe" : "text-soft"}>{t(`ds_${d.status}` as StringKey)}</span></li>) : <li className="text-soft">{t("nobody_told")}</li>}</ul>
      {event.status === "active" && onClose && <div className="mt-3 flex gap-2"><button type="button" className="btn-main" onClick={() => onClose("resolved")}>{t("i_am_safe")}</button><button type="button" className="btn-quiet" onClick={() => onClose("cancelled")}>{t("by_mistake")}</button></div>}
    </article>
  );
}

function locationNow(): Promise<GeolocationCoordinates | null> {
  return new Promise((resolve) => navigator.geolocation ? navigator.geolocation.getCurrentPosition((p) => resolve(p.coords), () => resolve(null), { enableHighAccuracy: true, timeout: 8000, maximumAge: 30_000 }) : resolve(null));
}

export function EmergencyPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const queries = useQueryClient();
  const reload = () => queries.invalidateQueries({ queryKey: ["emergency"] });
  const events = useQuery({ queryKey: ["emergency", "events"], queryFn: () => get<Emergency[]>("/emergency/events"), enabled: !!user });
  const contacts = useQuery({ queryKey: ["emergency", "contacts"], queryFn: () => get<Contact[]>("/emergency/contacts"), enabled: !!user });
  const [kind, setKind] = useState<(typeof KINDS)[number]>("sos");
  const [demo, setDemo] = useState(false);
  const [holding, setHolding] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const sos = useMutation({ mutationFn: async () => { const c = await locationNow(); return api.post<Emergency>("/emergency/sos", { kind, is_demo: demo, ...(c ? { lat: c.latitude, lon: c.longitude, accuracy_m: Math.min(c.accuracy, 100_000) } : {}) }); }, onSuccess: reload });
  const close = useMutation({ mutationFn: ({ id, status }: { id: number; status: string }) => api.post(`/emergency/events/${id}/close`, { status }), onSuccess: reload });
  const press = () => { if (sos.isPending) return; setHolding(true); timer.current = window.setTimeout(() => { setHolding(false); navigator.vibrate?.(200); sos.mutate(); }, HOLD_MS); };
  const release = () => { setHolding(false); window.clearTimeout(timer.current); };
  const [form, setForm] = useState({ name: "", relation: "", email: "", phone: "" });
  const add = useMutation({ mutationFn: () => api.post("/emergency/contacts", { name: form.name, ...(form.relation ? { relation: form.relation } : {}), ...(form.email ? { email: form.email } : {}), ...(form.phone ? { phone: form.phone } : {}) }), onSuccess: () => { setForm({ name: "", relation: "", email: "", phone: "" }); void reload(); } });
  const remove = useMutation({ mutationFn: (id: number) => api.delete(`/emergency/contacts/${id}`), onSuccess: reload });
  const active = events.data?.find((e) => e.status === "active");
  return (
    <div className="page"><PageTitle title={t("nav_emergency")} />
      <div className="mb-6 flex flex-wrap items-center gap-4 rounded-lg border-2 border-danger bg-danger/10 p-4"><div className="min-w-56 flex-1"><h2 className="text-xl">{t("call_first")}</h2><p className="text-soft">{t("call_first_body")}</p></div><a href="tel:112" className="btn-danger min-h-14 px-7 text-xl"><Phone className="size-6" aria-hidden />112</a></div>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <section className="panel p-5"><h2 className="text-xl">{t("sos_title")}</h2><p className="mt-1 mb-4 text-soft">{t("sos_body")}</p>
          {!user ? <Link className="btn-main" to="/login?next=/emergency">{t("login")}</Link> : (
            <><Field label={t("what_happened")}><select className="input" value={kind} onChange={(e) => setKind(e.target.value as typeof kind)}>{KINDS.map((k) => <option key={k} value={k}>{t(`ek_${k}`)}</option>)}</select></Field>
              <button type="button" onPointerDown={press} onPointerUp={release} onPointerLeave={release} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && !e.repeat && press()} onKeyUp={release} onContextMenu={(e) => e.preventDefault()} disabled={sos.isPending}
                className="relative mx-auto my-5 flex size-44 touch-none flex-col items-center justify-center gap-1 overflow-hidden rounded-full border-4 border-white/85 bg-[#c9343b] text-white select-none disabled:opacity-60">
                <span className="absolute inset-x-0 bottom-0 bg-[#7c161b]" style={{ height: holding ? "100%" : 0, transition: holding ? `height ${HOLD_MS}ms linear` : "none" }} aria-hidden /><Siren className="relative size-10" aria-hidden /><span className="relative text-3xl font-extrabold">SOS</span><span className="relative text-sm">{t(sos.isPending ? "sending" : "hold")}</span></button>
              <label className="flex min-h-11 cursor-pointer items-center gap-3"><input type="checkbox" className="size-5 accent-sign" checked={demo || user.is_demo} disabled={user.is_demo} onChange={(e) => setDemo(e.target.checked)} />{t("practice")}</label>
              {sos.error && <ErrorNote error={sos.error} />}</>)}
          {active && <div className="mt-4" role="status"><EventCard event={active} onClose={(status) => close.mutate({ id: active.id, status })} /></div>}
        </section>
        {user && <section><h2 className="text-xl">{t("contacts")}</h2><p className="mb-3 text-soft">{t("contacts_body")}</p>
          {contacts.data?.length ? <ul className="mb-4">{contacts.data.map((c) => <li key={c.id} className="flex items-center gap-3 border-b border-line py-2.5"><div className="min-w-0 flex-1"><p className="font-semibold">{c.name}{c.relation && <span className="font-normal text-soft"> {c.relation}</span>}</p><p className="flex flex-wrap gap-x-4 text-sm text-soft">{c.email && <span className="flex items-center gap-1 break-all"><Mail className="size-4 shrink-0" aria-hidden />{c.email}</span>}{c.phone && <a className="link flex items-center gap-1" href={`tel:${c.phone.replaceAll(" ", "")}`}><Phone className="size-4" aria-hidden />{c.phone}</a>}</p></div><button type="button" aria-label={`${t("delete")} ${c.name}`} className="grid size-11 place-items-center text-soft hover:text-danger" onClick={() => remove.mutate(c.id)}><Trash2 className="size-5" aria-hidden /></button></li>)}</ul> : contacts.isLoading ? <Loading /> : <div className="mb-4"><Empty>{t("no_contacts")}</Empty></div>}
          <form className="grid gap-3 sm:grid-cols-2" onSubmit={(e: FormEvent) => { e.preventDefault(); add.mutate(); }}><Field label={t("name")}><input className="input" required minLength={2} maxLength={80} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field><Field label={t("relation")}><input className="input" maxLength={40} value={form.relation} onChange={(e) => setForm({ ...form, relation: e.target.value })} /></Field><Field label={t("email")} hint={t("email_gets_sos")}><input type="email" className="input" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field><Field label={t("phone")} hint={t("phone_you_call")}><input type="tel" className="input" value={form.phone} pattern="\+?[0-9 ]{7,18}" onChange={(e) => setForm({ ...form, phone: e.target.value })} /></Field>
            {add.error && <div className="sm:col-span-2"><ErrorNote error={add.error} /></div>}<div className="sm:col-span-2"><SubmitButton className="btn-quiet" busy={add.isPending} disabled={!form.name || (!form.email && !form.phone)}>{t("add_contact")}</SubmitButton></div></form></section>}
      </div>
      {!!events.data?.filter((e) => e.status !== "active").length && <section className="mt-8"><h2 className="mb-3 text-xl">{t("history")}</h2><div className="grid gap-3 md:grid-cols-2">{events.data.filter((e) => e.status !== "active").map((e) => <EventCard key={e.id} event={e} />)}</div></section>}
    </div>
  );
}
