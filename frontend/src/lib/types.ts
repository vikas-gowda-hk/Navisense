export type Lang = "en" | "kn";
export type Text = Record<Lang, string>;
export type VehicleType = "motorcycle" | "car" | "bus" | "truck";
export type Preference = "fastest" | "safest" | "balanced";
export type Severity = "info" | "caution" | "warning" | "critical";
export type Category = "wildlife" | "ghat" | "weather" | "traffic" | "accident" | "closure" | "emergency";
export type Level = "low" | "moderate" | "high";
export type Role = "traveller" | "vehicle_contributor" | "verified_reporter" | "fleet_operator" | "administrator";
export type LatLon = [number, number];

export interface Channels { in_app: boolean; browser: boolean; voice: boolean; email: boolean }
export interface User {
  id: number; name: string; email: string; role: Role; language: Lang; gps_opt_in: boolean; is_demo: boolean;
  notification_prefs: Record<Category, Channels>;
}
export interface Place { slug: string; name: Text; lat: number; lon: number; selectable: boolean }
export interface Rule { effect: string; vehicles: VehicleType[]; text: Text; source_name: string; source_url: string | null; verification: string }
export interface Road {
  slug: string; name: string; road_class: string; length_km: number; coverage: string; geometry_source: string;
  ghat: string | null; forest: string | null; rules: Rule[]; line: LatLon[];
}
export interface Weather {
  temperature_c: number; rain_mm: number; wind_kmh: number; visibility_m: number; source: string;
  condition: "clear" | "cloudy" | "rain" | "heavy_rain" | "storm" | "fog";
}
export type Parts = Record<"traffic" | "weather" | "wildlife" | "restriction" | "ghat", number>;
export interface Segment {
  road: string; km_from: number; km_to: number; eta: string; minutes: number; risk: number; level: Level; parts: Parts;
  weather: Weather; road_class: string; line: LatLon[];
}
export interface RouteAlert {
  category: Category; severity: Severity; text: { title: Text; body: Text }; road: string; is_simulated: boolean;
  source?: { name: string; url: string | null; verification: string; date: string | null };
}
export interface RouteOption {
  minutes: number; km: number; risk: number; safety: number; level: Level; blocked: boolean; depart_at: string; arrive_at: string;
  via: Text[]; road_names: string[]; road_slugs: string[]; segments: Segment[]; alerts: RouteAlert[]; parts: Parts;
  ghats: Text[]; forests: Text[]; includes_simulated: boolean; best_for: Preference[]; extra_minutes?: number;
  sources: { weather: string[]; traffic: string; geometry: string[] };
}
export interface LiveVehicle {
  id: string; category: VehicleType; lat: number; lon: number; speed_kmh: number; road: string | null; direction: number;
  chainage_m: number | null; age_s: number; is_simulated: boolean; mine?: boolean;
}
export interface Advice {
  state: "opposite_detected" | "opposite_stale" | "no_data"; severity: Severity; distance_m: number;
  turn: { id: number; severity: string; chainage_m: number; lat: number; lon: number };
  text: { title: Text; body: Text }; confidence: number; data_age_s: number | null;
  opposing: { id: string; category: VehicleType; speed_kmh: number; distance_from_turn_m: number; is_simulated: boolean } | null;
  wait: { title: Text; body: Text } | null;
}
export interface Turn { id: number; km: number; chainage_m: number; severity: "moderate" | "sharp" | "hairpin"; warn_m: number; source: string; lat: number; lon: number }
export interface GhatStatus { vehicles: number; up: number; down: number; heavy: number; average_speed_kmh: number | null; newest_data_age_s: number | null }
export interface GhatSummary {
  slug: string; name: Text; road: string; road_name: string; length_km: number; geometry_source: string; turns: number;
  hairpins: number; from: Text; to: Text; status: GhatStatus;
}
export interface GhatSegment { from_km: number; to_km: number; vehicles: number; up: number; down: number; heavy: number; turns: number; density: string }
export interface GhatDetail extends Omit<GhatSummary, "turns" | "hairpins" | "status"> {
  line: LatLon[]; turns: Turn[]; status: GhatStatus & { segments: GhatSegment[] }; vehicles: LiveVehicle[];
}
export interface MapAlert {
  id: string; category: Category; status: string; severity: Severity; text: { title: Text; body: Text }; road: string;
  is_simulated: boolean; at: string; point: LatLon; distance_km: number;
}
export interface WildlifeReport {
  id: number; animal: Text; species: string; status: "unverified" | "under_review" | "verified" | "expired" | "rejected"; confidence: number;
  is_simulated: boolean; seen_minutes_ago: number; expires_at: string; heading: string | null; road: string | null; place: Text | null;
  stretch: LatLon[] | null; lat?: number; lon?: number; note?: string | null; reporter_type?: string; is_sensitive?: boolean;
}
export interface Species { code: string; name: Text; ttl_minutes: number; risk: number; is_sensitive: boolean }
export interface Forecast { low_min: number; likely_min: number; high_min: number; method: string; formula_min: number }
export interface ModelInfo { rows: number; mean_absolute_error_min: Record<string, number>; range_target: number; range_coverage: number }
export interface Incident {
  id: number; kind: string; road: string; road_name: string; km: number; lat: number; lon: number; description: string | null;
  severity: number; lanes_total: number; lanes_blocked: number; speed_kmh: number; queue_m: number; inflow_vph: number; outflow_vph: number;
  status: string; is_simulated: boolean; created_at: string; forecast: Forecast;
}
export interface RoadReport {
  id: number; category: string; description: string; lat: number; lon: number; road: string | null; road_name: string | null; km: number | null;
  image: string | null; status: string; duplicate_of: number | null; created_at: string; expires_at: string; is_simulated: boolean; reporter?: string | null;
}
export interface Notice {
  id: number; category: Category; severity: Severity; is_simulated: boolean; title: Text; body: Text; created_at: string; read: boolean;
}
export interface Vehicle { id: number; label: string; category: VehicleType; pseudonym: string }
export interface Departure { depart_at: string; arrive_at: string; minutes: number; risk: number; blocked: boolean; chosen: boolean }
export interface Plan {
  origin: string; destination: string; stops: string[]; vehicle: VehicleType; preference: Preference; names: { origin: Text; destination: Text };
  route: RouteOption; departures: Departure[]; better_departure: Departure | null; sections: { kind: string; text: Text }[];
  checklist: Text[]; ai_summary: string | null;
}
export interface Trip {
  id: number; origin: string; destination: string; vehicle: VehicleType; depart_at: string; arrive_at: string; status: string;
  names: { origin: Text; destination: Text }; km: number; risk: number; sections: { kind: string; text: Text }[]; shared: boolean;
}
export interface Emergency {
  id: number; kind: string; message: string | null; lat: number | null; lon: number | null; accuracy_m: number | null; is_demo: boolean; status: string;
  created_at: string; closed_at: string | null; deliveries: { contact: string; channel: string; status: string }[]; user?: string;
}
export interface SimState {
  status: "stopped" | "running" | "paused"; scenario: string | null; road: string | null; elapsed_s: number; time_scale: number;
  vehicles: { id: string; category: VehicleType; road: string; km: number; direction: number; speed_kmh: number; current_kmh: number }[];
  scenarios?: { code: string; name: Text; description: Text; road: string }[];
}
