-- Generated from backend/alembic. Do not edit by hand.
BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE app_settings (
    key VARCHAR(40) NOT NULL, 
    value JSON NOT NULL, 
    PRIMARY KEY (key)
);

CREATE TABLE forest_zones (
    id SERIAL NOT NULL, 
    slug VARCHAR(40) NOT NULL, 
    name_en VARCHAR(80) NOT NULL, 
    name_kn VARCHAR(160) NOT NULL, 
    base_risk INTEGER NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (slug)
);

CREATE TABLE ghat_zones (
    id SERIAL NOT NULL, 
    slug VARCHAR(40) NOT NULL, 
    name_en VARCHAR(80) NOT NULL, 
    name_kn VARCHAR(120) NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (slug)
);

CREATE TABLE places (
    id SERIAL NOT NULL, 
    slug VARCHAR(40) NOT NULL, 
    name_en VARCHAR(80) NOT NULL, 
    name_kn VARCHAR(120) NOT NULL, 
    selectable BOOLEAN NOT NULL, 
    geom geometry(POINT,4326) NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (slug)
);

CREATE INDEX idx_places_geom ON places USING gist (geom);

CREATE TABLE revoked_tokens (
    jti VARCHAR(32) NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (jti)
);

CREATE TABLE roles (
    id SERIAL NOT NULL, 
    name VARCHAR(32) NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (name)
);

CREATE TABLE weather_records (
    id SERIAL NOT NULL, 
    geom geometry(POINT,4326) NOT NULL, 
    provider VARCHAR(16) NOT NULL, 
    forecast_for TIMESTAMP WITH TIME ZONE NOT NULL, 
    fetched_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    temperature_c FLOAT NOT NULL, 
    rain_mm FLOAT NOT NULL, 
    wind_kmh FLOAT NOT NULL, 
    visibility_m FLOAT NOT NULL, 
    code INTEGER NOT NULL, 
    PRIMARY KEY (id)
);

CREATE INDEX idx_weather_records_geom ON weather_records USING gist (geom);

CREATE INDEX ix_weather_records_forecast_for ON weather_records (forecast_for);

CREATE TABLE wildlife_species (
    id SERIAL NOT NULL, 
    code VARCHAR(24) NOT NULL, 
    name_en VARCHAR(40) NOT NULL, 
    name_kn VARCHAR(60) NOT NULL, 
    is_sensitive BOOLEAN NOT NULL, 
    ttl_minutes INTEGER NOT NULL, 
    risk INTEGER NOT NULL, 
    PRIMARY KEY (id), 
    UNIQUE (code)
);

CREATE TABLE roads (
    id SERIAL NOT NULL, 
    slug VARCHAR(40) NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    start_id INTEGER NOT NULL, 
    end_id INTEGER NOT NULL, 
    road_class VARCHAR(16) NOT NULL, 
    length_km FLOAT NOT NULL, 
    ghat_id INTEGER, 
    forest_id INTEGER, 
    coverage VARCHAR(10) NOT NULL, 
    geometry_source VARCHAR(10) NOT NULL, 
    geom geometry(LINESTRING,4326) NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_roads_road_class CHECK (road_class IN ('expressway', 'nh', 'sh', 'ghat', 'forest')), 
    FOREIGN KEY(end_id) REFERENCES places (id), 
    FOREIGN KEY(forest_id) REFERENCES forest_zones (id), 
    FOREIGN KEY(ghat_id) REFERENCES ghat_zones (id), 
    FOREIGN KEY(start_id) REFERENCES places (id), 
    UNIQUE (slug)
);

CREATE INDEX idx_roads_geom ON roads USING gist (geom);

CREATE INDEX ix_roads_end_id ON roads (end_id);

CREATE INDEX ix_roads_forest_id ON roads (forest_id);

CREATE INDEX ix_roads_ghat_id ON roads (ghat_id);

CREATE INDEX ix_roads_start_id ON roads (start_id);

CREATE TABLE users (
    id SERIAL NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    email VARCHAR(254) NOT NULL, 
    password_hash VARCHAR(255) NOT NULL, 
    role_id INTEGER NOT NULL, 
    language VARCHAR(2) NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    is_demo BOOLEAN NOT NULL, 
    gps_opt_in BOOLEAN NOT NULL, 
    notification_prefs JSON NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_users_language CHECK (language IN ('en', 'kn')), 
    FOREIGN KEY(role_id) REFERENCES roles (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE audit_logs (
    id SERIAL NOT NULL, 
    actor_id INTEGER, 
    action VARCHAR(60) NOT NULL, 
    target VARCHAR(80), 
    detail JSON, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(actor_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_audit_logs_action ON audit_logs (action);

CREATE INDEX ix_audit_logs_actor_id ON audit_logs (actor_id);

CREATE TABLE blind_turns (
    id SERIAL NOT NULL, 
    road_id INTEGER NOT NULL, 
    chainage_m FLOAT NOT NULL, 
    severity VARCHAR(10) NOT NULL, 
    warn_m FLOAT NOT NULL, 
    source VARCHAR(10) NOT NULL, 
    is_active BOOLEAN NOT NULL, 
    geom geometry(POINT,4326) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_blind_turns_severity CHECK (severity IN ('moderate', 'sharp', 'hairpin')), 
    FOREIGN KEY(road_id) REFERENCES roads (id) ON DELETE CASCADE
);

CREATE INDEX idx_blind_turns_geom ON blind_turns USING gist (geom);

CREATE INDEX ix_blind_turns_road_id ON blind_turns (road_id);

CREATE TABLE community_reports (
    id SERIAL NOT NULL, 
    reporter_id INTEGER, 
    category VARCHAR(16) NOT NULL, 
    description VARCHAR(500) NOT NULL, 
    geom geometry(POINT,4326) NOT NULL, 
    road_id INTEGER, 
    chainage_m FLOAT, 
    image_name VARCHAR(60), 
    status VARCHAR(10) NOT NULL, 
    duplicate_of INTEGER, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    is_simulated BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_community_reports_category CHECK (category IN ('construction', 'diversion', 'closure', 'breakdown', 'accident', 'blockage', 'restriction', 'hazard')), 
    CONSTRAINT ck_community_reports_status CHECK (status IN ('pending', 'approved', 'rejected', 'resolved', 'expired')), 
    FOREIGN KEY(duplicate_of) REFERENCES community_reports (id) ON DELETE SET NULL, 
    FOREIGN KEY(reporter_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(road_id) REFERENCES roads (id) ON DELETE SET NULL
);

CREATE INDEX idx_community_reports_geom ON community_reports USING gist (geom);

CREATE INDEX ix_community_reports_expires_at ON community_reports (expires_at);

CREATE INDEX ix_community_reports_reporter_id ON community_reports (reporter_id);

CREATE INDEX ix_community_reports_road_id ON community_reports (road_id);

CREATE INDEX ix_community_reports_status ON community_reports (status);

CREATE TABLE emergency_contacts (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    name VARCHAR(80) NOT NULL, 
    relation VARCHAR(40), 
    email VARCHAR(254), 
    phone VARCHAR(20), 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_emergency_contacts_user_id ON emergency_contacts (user_id);

CREATE TABLE emergency_events (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    kind VARCHAR(16) NOT NULL, 
    message VARCHAR(300), 
    geom geometry(POINT,4326), 
    accuracy_m DOUBLE PRECISION, 
    is_demo BOOLEAN NOT NULL, 
    status VARCHAR(10) NOT NULL, 
    closed_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_emergency_events_status CHECK (status IN ('active', 'resolved', 'cancelled')), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX idx_emergency_events_geom ON emergency_events USING gist (geom);

CREATE INDEX ix_emergency_events_user_id ON emergency_events (user_id);

CREATE TABLE fleet_operators (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    company VARCHAR(120) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (user_id)
);

CREATE TABLE notifications (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    category VARCHAR(12) NOT NULL, 
    severity VARCHAR(10) NOT NULL, 
    title_en VARCHAR(160) NOT NULL, 
    title_kn VARCHAR(240) NOT NULL, 
    body_en TEXT NOT NULL, 
    body_kn TEXT NOT NULL, 
    dedupe_key VARCHAR(120) NOT NULL, 
    is_simulated BOOLEAN NOT NULL, 
    read_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_notifications_category CHECK (category IN ('wildlife', 'ghat', 'weather', 'traffic', 'accident', 'closure', 'emergency')), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_notifications_dedupe ON notifications (user_id, dedupe_key, created_at);

CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE TABLE password_resets (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    token_hash VARCHAR(64) NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    used BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (token_hash)
);

CREATE INDEX ix_password_resets_user_id ON password_resets (user_id);

CREATE TABLE road_rules (
    id SERIAL NOT NULL, 
    road_id INTEGER NOT NULL, 
    code VARCHAR(40) NOT NULL, 
    vehicles JSON NOT NULL, 
    effect VARCHAR(12) NOT NULL, 
    start_time TIME WITHOUT TIME ZONE, 
    end_time TIME WITHOUT TIME ZONE, 
    months JSON, 
    text_en TEXT NOT NULL, 
    text_kn TEXT NOT NULL, 
    source_name VARCHAR(120) NOT NULL, 
    source_url TEXT, 
    source_date DATE, 
    verification VARCHAR(20) NOT NULL, 
    last_checked TIMESTAMP WITH TIME ZONE, 
    is_active BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_road_rules_effect CHECK (effect IN ('closed', 'restricted')), 
    FOREIGN KEY(road_id) REFERENCES roads (id) ON DELETE CASCADE
);

CREATE INDEX ix_road_rules_road_id ON road_rules (road_id);

CREATE TABLE road_segments (
    id SERIAL NOT NULL, 
    road_id INTEGER NOT NULL, 
    seq INTEGER NOT NULL, 
    from_m FLOAT NOT NULL, 
    to_m FLOAT NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(road_id) REFERENCES roads (id) ON DELETE CASCADE, 
    UNIQUE (road_id, seq)
);

CREATE INDEX ix_road_segments_road_id ON road_segments (road_id);

CREATE TABLE traffic_incidents (
    id SERIAL NOT NULL, 
    kind VARCHAR(16) NOT NULL, 
    road_id INTEGER NOT NULL, 
    chainage_m FLOAT NOT NULL, 
    geom geometry(POINT,4326) NOT NULL, 
    description TEXT, 
    severity INTEGER NOT NULL, 
    lanes_total INTEGER NOT NULL, 
    lanes_blocked INTEGER NOT NULL, 
    speed_kmh FLOAT NOT NULL, 
    queue_m FLOAT NOT NULL, 
    inflow_vph FLOAT NOT NULL, 
    outflow_vph FLOAT NOT NULL, 
    status VARCHAR(10) NOT NULL, 
    cleared_at TIMESTAMP WITH TIME ZONE, 
    is_simulated BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_traffic_incidents_kind CHECK (kind IN ('congestion', 'accident', 'breakdown', 'closure', 'construction', 'bottleneck')), 
    FOREIGN KEY(road_id) REFERENCES roads (id) ON DELETE CASCADE
);

CREATE INDEX idx_traffic_incidents_geom ON traffic_incidents USING gist (geom);

CREATE INDEX ix_traffic_incidents_road_id ON traffic_incidents (road_id);

CREATE INDEX ix_traffic_incidents_status ON traffic_incidents (status);

CREATE TABLE trips (
    id SERIAL NOT NULL, 
    user_id INTEGER NOT NULL, 
    origin VARCHAR(40) NOT NULL, 
    destination VARCHAR(40) NOT NULL, 
    stops JSON NOT NULL, 
    vehicle VARCHAR(16) NOT NULL, 
    preference VARCHAR(10) NOT NULL, 
    depart_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    arrive_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    road_slugs JSON NOT NULL, 
    summary JSON NOT NULL, 
    status VARCHAR(10) NOT NULL, 
    share_token_hash VARCHAR(64), 
    share_expires_at TIMESTAMP WITH TIME ZONE, 
    last_geom geometry(POINT,4326), 
    last_seen_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_trips_status CHECK (status IN ('planned', 'active', 'completed', 'cancelled')), 
    CONSTRAINT ck_trips_vehicle CHECK (vehicle IN ('motorcycle', 'car', 'bus', 'truck')), 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (share_token_hash)
);

CREATE INDEX idx_trips_last_geom ON trips USING gist (last_geom);

CREATE INDEX ix_trips_status ON trips (status);

CREATE INDEX ix_trips_user_id ON trips (user_id);

CREATE TABLE verification_records (
    id SERIAL NOT NULL, 
    report_type VARCHAR(12) NOT NULL, 
    report_id INTEGER NOT NULL, 
    admin_id INTEGER, 
    from_status VARCHAR(16) NOT NULL, 
    to_status VARCHAR(16) NOT NULL, 
    note VARCHAR(300), 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(admin_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_verification_records_report_id ON verification_records (report_id);

CREATE TABLE wildlife_reports (
    id SERIAL NOT NULL, 
    species_id INTEGER NOT NULL, 
    reporter_id INTEGER, 
    reporter_type VARCHAR(24) NOT NULL, 
    geom geometry(POINT,4326) NOT NULL, 
    road_id INTEGER, 
    chainage_m FLOAT, 
    heading VARCHAR(16), 
    note VARCHAR(300), 
    status VARCHAR(16) NOT NULL, 
    confidence FLOAT NOT NULL, 
    seen_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    is_simulated BOOLEAN NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_wildlife_reports_status CHECK (status IN ('unverified', 'under_review', 'verified', 'expired', 'rejected')), 
    FOREIGN KEY(reporter_id) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(road_id) REFERENCES roads (id) ON DELETE SET NULL, 
    FOREIGN KEY(species_id) REFERENCES wildlife_species (id)
);

CREATE INDEX idx_wildlife_reports_geom ON wildlife_reports USING gist (geom);

CREATE INDEX ix_wildlife_reports_expires_at ON wildlife_reports (expires_at);

CREATE INDEX ix_wildlife_reports_reporter_id ON wildlife_reports (reporter_id);

CREATE INDEX ix_wildlife_reports_road_id ON wildlife_reports (road_id);

CREATE INDEX ix_wildlife_reports_status ON wildlife_reports (status);

CREATE TABLE emergency_deliveries (
    id SERIAL NOT NULL, 
    event_id INTEGER NOT NULL, 
    contact_name VARCHAR(80) NOT NULL, 
    channel VARCHAR(10) NOT NULL, 
    status VARCHAR(16) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(event_id) REFERENCES emergency_events (id) ON DELETE CASCADE
);

CREATE INDEX ix_emergency_deliveries_event_id ON emergency_deliveries (event_id);

CREATE TABLE vehicles (
    id SERIAL NOT NULL, 
    owner_id INTEGER NOT NULL, 
    fleet_id INTEGER, 
    label VARCHAR(60) NOT NULL, 
    category VARCHAR(16) NOT NULL, 
    pseudonym VARCHAR(16) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_vehicles_category CHECK (category IN ('motorcycle', 'car', 'bus', 'truck')), 
    FOREIGN KEY(fleet_id) REFERENCES fleet_operators (id) ON DELETE CASCADE, 
    FOREIGN KEY(owner_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (pseudonym)
);

CREATE INDEX ix_vehicles_fleet_id ON vehicles (fleet_id);

CREATE INDEX ix_vehicles_owner_id ON vehicles (owner_id);

CREATE TABLE vehicle_positions (
    id SERIAL NOT NULL, 
    vehicle_id INTEGER NOT NULL, 
    geom geometry(POINT,4326) NOT NULL, 
    speed_kmh FLOAT NOT NULL, 
    accuracy_m FLOAT NOT NULL, 
    road_id INTEGER, 
    chainage_m FLOAT, 
    direction INTEGER NOT NULL, 
    recorded_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(road_id) REFERENCES roads (id) ON DELETE SET NULL, 
    FOREIGN KEY(vehicle_id) REFERENCES vehicles (id) ON DELETE CASCADE
);

CREATE INDEX idx_vehicle_positions_geom ON vehicle_positions USING gist (geom);

CREATE INDEX ix_positions_vehicle_time ON vehicle_positions (vehicle_id, recorded_at);

CREATE INDEX ix_vehicle_positions_recorded_at ON vehicle_positions (recorded_at);

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

COMMIT;

