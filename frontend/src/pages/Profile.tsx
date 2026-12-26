import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link, Navigate } from "react-router-dom";
import { VehicleIcon, VEHICLES } from "../components/VehicleIcon";
import { ErrorNote, Field, Loading, PageTitle, SubmitButton } from "../components/ui";
import { useAuth } from "../context/Auth";
import { useI18n } from "../context/I18n";
import { api, get } from "../lib/api";
import type { Category, Channels, User, Vehicle, VehicleType } from "../lib/types";

const CATEGORIES: Category[] = ["ghat", "wildlife", "weather", "traffic", "accident", "closure", "emergency"];
const CHANNELS: (keyof Channels)[] = ["in_app", "browser", "voice", "email"];
const Block = ({ title, note, children }: { title: string; note?: string; children: ReactNode }) => <section className="grid gap-x-8 gap-y-3 border-t border-line py-6 md:grid-cols-[230px_1fr]"><div><h2 className="text-lg">{title}</h2>{note && <p className="text-sm text-soft">{note}</p>}</div><div className="min-w-0">{children}</div></section>;

export function Profile() {
  const { t } = useI18n();
  const { user, setUser, signOut, loading } = useAuth();
  const queries = useQueryClient();
  const [name, setName] = useState(user?.name ?? "");
  const [car, setCar] = useState({ label: "", category: "motorcycle" as VehicleType });
  const [passwords, setPasswords] = useState({ current_password: "", password: "" });
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [permission, setPermission] = useState(() => ("Notification" in window ? Notification.permission : "denied"));
  const vehicles = useQuery({ queryKey: ["vehicles"], queryFn: () => get<Vehicle[]>("/vehicles"), enabled: !!user });
  const patch = useMutation({ mutationFn: async (body: object) => (await api.patch<User>("/users/me", body)).data, onSuccess: setUser, onMutate: () => ({ before: user }), onError: (_e, _v, saved) => saved?.before && setUser(saved.before) });
  const prefs = useMutation({ mutationFn: async (body: User["notification_prefs"]) => (await api.put<User>("/users/me/notification-preferences", body)).data, onSuccess: setUser, onMutate: () => ({ before: user }), onError: (_e, _v, saved) => saved?.before && setUser(saved.before) });
  const reload = () => queries.invalidateQueries({ queryKey: ["vehicles"] });
  const add = useMutation({ mutationFn: () => api.post("/vehicles", car), onSuccess: () => { setCar({ ...car, label: "" }); void reload(); } });
  const remove = useMutation({ mutationFn: (id: number) => api.delete(`/vehicles/${id}`), onSuccess: reload });
  const change = useMutation({ mutationFn: () => api.post("/users/me/password", passwords), onSuccess: () => setPasswords({ current_password: "", password: "" }) });
  const wipe = useMutation({ mutationFn: () => api.delete("/users/me/gps-history") });
  const erase = useMutation({ mutationFn: () => api.delete("/users/me"), onSuccess: () => signOut() });
  if (loading) return <Loading />;
  if (!user) return <Navigate to="/login?next=/profile" replace />;
  const toggle = (c: Category, ch: keyof Channels) => {
    const next = { ...user.notification_prefs, [c]: { ...user.notification_prefs[c], [ch]: !user.notification_prefs[c][ch] } };
    setUser({ ...user, notification_prefs: next }); // show it at once; undone if the server refuses
    prefs.mutate(next);
  };
  return (
    <div className="page max-w-4xl"><PageTitle title={t("nav_profile")} />
      <Block title={t("account")}><form className="grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end" onSubmit={(e: FormEvent) => { e.preventDefault(); patch.mutate({ name }); }}><Field label={t("name")}><input className="input" minLength={2} maxLength={80} required value={name} onChange={(e) => setName(e.target.value)} /></Field><SubmitButton className="btn-quiet" busy={patch.isPending} disabled={name === user.name}>{t("save")}</SubmitButton></form><p className="mt-2 text-soft">{user.email}, {t(`role_${user.role}`)}</p>{patch.error && <ErrorNote error={patch.error} />}<button type="button" className="btn-quiet mt-3" onClick={() => signOut()}>{t("logout")}</button></Block>
      <Block title={t("privacy")} note={t("privacy_note")}><label className="flex cursor-pointer items-start gap-3"><input type="checkbox" className="mt-1 size-5 shrink-0 accent-sign" checked={user.gps_opt_in} onChange={(e) => { setUser({ ...user, gps_opt_in: e.target.checked }); patch.mutate({ gps_opt_in: e.target.checked }); }} /><span><strong>{t("consent_yes")}</strong><span className="block text-soft">{t("consent_body")}</span></span></label><div className="mt-3 flex flex-wrap items-center gap-3"><Link to="/drive" className="btn-main">{t("drive_mode")}</Link><button type="button" className="btn-quiet" onClick={() => wipe.mutate()}>{t("delete_gps")}</button>{wipe.isSuccess && <span role="status" className="text-safe">{t("deleted")}</span>}</div></Block>
      <Block title={t("my_vehicles")} note={t("vehicles_note")}>{vehicles.data?.map((v) => <div key={v.id} className="flex items-center gap-3 border-b border-line py-2"><VehicleIcon type={v.category} className="size-6 text-soft" /><div className="flex-1"><p className="font-semibold">{v.label}</p><p className="text-sm text-soft">{t("others_see", { id: v.pseudonym })}</p></div><button type="button" aria-label={`${t("delete")} ${v.label}`} className="grid size-11 place-items-center text-soft hover:text-danger" onClick={() => remove.mutate(v.id)}><Trash2 className="size-5" aria-hidden /></button></div>)}
        <form className="mt-3 grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end" onSubmit={(e: FormEvent) => { e.preventDefault(); add.mutate(); }}><Field label={t("vehicle_name")}><input className="input" required maxLength={60} placeholder={t("vehicle_example")} value={car.label} onChange={(e) => setCar({ ...car, label: e.target.value })} /></Field><Field label={t("vehicle")}><select className="input" value={car.category} onChange={(e) => setCar({ ...car, category: e.target.value as VehicleType })}>{VEHICLES.map((v) => <option key={v} value={v}>{t(`v_${v}`)}</option>)}</select></Field><SubmitButton className="btn-quiet" busy={add.isPending} disabled={!car.label.trim()}>{t("add_vehicle")}</SubmitButton></form>{(add.error || remove.error) && <div className="mt-2"><ErrorNote error={add.error ?? remove.error} /></div>}</Block>
      <Block title={t("notifications")} note={t("notifications_note")}>{permission === "default" && <button type="button" className="btn-quiet mb-3" onClick={async () => setPermission(await Notification.requestPermission())}>{t("allow_browser")}</button>}{permission === "denied" && <p className="mb-3 text-soft">{t("browser_blocked")}</p>}
        <div className="overflow-x-auto"><table className="w-full text-left"><thead><tr className="border-b border-line text-sm text-soft"><th scope="col" className="py-2"><span className="sr-only">{t("category")}</span></th>{CHANNELS.map((c) => <th key={c} scope="col" className="px-1 py-2 text-center font-semibold">{t(`ch_${c}`)}</th>)}</tr></thead><tbody>{CATEGORIES.map((c) => <tr key={c} className="border-b border-line/60"><th scope="row" className="py-1 font-semibold">{t(`cat_${c}`)}</th>{CHANNELS.map((ch) => <td key={ch} className="text-center"><label className="inline-grid size-11 cursor-pointer place-items-center"><input type="checkbox" className="size-5 accent-sign" aria-label={`${t(`cat_${c}`)}: ${t(`ch_${ch}`)}`} checked={user.notification_prefs[c][ch]} onChange={() => toggle(c, ch)} /></label></td>)}</tr>)}</tbody></table></div>{prefs.error && <ErrorNote error={prefs.error} />}</Block>
      <Block title={t("password")}><form className="grid gap-3 sm:grid-cols-2" onSubmit={(e: FormEvent) => { e.preventDefault(); change.mutate(); }}><Field label={t("current_password")}><input type="password" autoComplete="current-password" required className="input" value={passwords.current_password} onChange={(e) => setPasswords({ ...passwords, current_password: e.target.value })} /></Field><Field label={t("new_password")} hint={t("password_hint")}><input type="password" autoComplete="new-password" required minLength={8} className="input" value={passwords.password} onChange={(e) => setPasswords({ ...passwords, password: e.target.value })} /></Field><div><SubmitButton className="btn-quiet" busy={change.isPending}>{t("change_password")}</SubmitButton></div></form>{change.isSuccess && <p role="status" className="mt-2 text-safe">{t("password_changed")}</p>}{change.error && <div className="mt-2"><ErrorNote error={change.error} /></div>}</Block>
      <Block title={t("delete_account")} note={t("delete_note")}>{confirmDelete ? <div className="flex flex-wrap gap-2"><button type="button" className="btn-danger" onClick={() => erase.mutate()}>{t("delete_yes")}</button><button type="button" className="btn-quiet" onClick={() => setConfirmDelete(false)}>{t("keep_account")}</button></div> : <button type="button" className="btn-quiet" onClick={() => setConfirmDelete(true)}>{t("delete_account")}</button>}{erase.error && <div className="mt-2"><ErrorNote error={erase.error} /></div>}</Block>
    </div>
  );
}
