"""initial schema"""
from alembic import op
import sqlalchemy as sa
from geoalchemy2 import Geometry
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.create_table('app_settings',
    sa.Column('key', sa.String(length=40), nullable=False),
    sa.Column('value', sa.JSON(), nullable=False),
    sa.PrimaryKeyConstraint('key')
    )
    op.create_table('forest_zones',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('slug', sa.String(length=40), nullable=False),
    sa.Column('name_en', sa.String(length=80), nullable=False),
    sa.Column('name_kn', sa.String(length=160), nullable=False),
    sa.Column('base_risk', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('slug')
    )
    op.create_table('ghat_zones',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('slug', sa.String(length=40), nullable=False),
    sa.Column('name_en', sa.String(length=80), nullable=False),
    sa.Column('name_kn', sa.String(length=120), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('slug')
    )
    op.create_geospatial_table('places',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('slug', sa.String(length=40), nullable=False),
    sa.Column('name_en', sa.String(length=80), nullable=False),
    sa.Column('name_kn', sa.String(length=120), nullable=False),
    sa.Column('selectable', sa.Boolean(), nullable=False),
    sa.Column('geom', Geometry(geometry_type='POINT', srid=4326, dimension=2, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry', nullable=False), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('slug')
    )
    op.create_geospatial_index('idx_places_geom', 'places', ['geom'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_table('revoked_tokens',
    sa.Column('jti', sa.String(length=32), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('jti')
    )
    op.create_table('roles',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=32), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    op.create_geospatial_table('weather_records',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('geom', Geometry(geometry_type='POINT', srid=4326, dimension=2, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry', nullable=False), nullable=False),
    sa.Column('provider', sa.String(length=16), nullable=False),
    sa.Column('forecast_for', sa.DateTime(timezone=True), nullable=False),
    sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('temperature_c', sa.Float(), nullable=False),
    sa.Column('rain_mm', sa.Float(), nullable=False),
    sa.Column('wind_kmh', sa.Float(), nullable=False),
    sa.Column('visibility_m', sa.Float(), nullable=False),
    sa.Column('code', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_geospatial_index('idx_weather_records_geom', 'weather_records', ['geom'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_index(op.f('ix_weather_records_forecast_for'), 'weather_records', ['forecast_for'], unique=False)
    op.create_table('wildlife_species',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=24), nullable=False),
    sa.Column('name_en', sa.String(length=40), nullable=False),
    sa.Column('name_kn', sa.String(length=60), nullable=False),
    sa.Column('is_sensitive', sa.Boolean(), nullable=False),
    sa.Column('ttl_minutes', sa.Integer(), nullable=False),
    sa.Column('risk', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    op.create_geospatial_table('roads',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('slug', sa.String(length=40), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('start_id', sa.Integer(), nullable=False),
    sa.Column('end_id', sa.Integer(), nullable=False),
    sa.Column('road_class', sa.String(length=16), nullable=False),
    sa.Column('length_km', sa.Float(), nullable=False),
    sa.Column('ghat_id', sa.Integer(), nullable=True),
    sa.Column('forest_id', sa.Integer(), nullable=True),
    sa.Column('coverage', sa.String(length=10), nullable=False),
    sa.Column('geometry_source', sa.String(length=10), nullable=False),
    sa.Column('geom', Geometry(geometry_type='LINESTRING', srid=4326, dimension=2, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry', nullable=False), nullable=False),
    sa.CheckConstraint("road_class IN ('expressway', 'nh', 'sh', 'ghat', 'forest')", name='ck_roads_road_class'),
    sa.ForeignKeyConstraint(['end_id'], ['places.id'], ),
    sa.ForeignKeyConstraint(['forest_id'], ['forest_zones.id'], ),
    sa.ForeignKeyConstraint(['ghat_id'], ['ghat_zones.id'], ),
    sa.ForeignKeyConstraint(['start_id'], ['places.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('slug')
    )
    op.create_geospatial_index('idx_roads_geom', 'roads', ['geom'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_index(op.f('ix_roads_end_id'), 'roads', ['end_id'], unique=False)
    op.create_index(op.f('ix_roads_forest_id'), 'roads', ['forest_id'], unique=False)
    op.create_index(op.f('ix_roads_ghat_id'), 'roads', ['ghat_id'], unique=False)
    op.create_index(op.f('ix_roads_start_id'), 'roads', ['start_id'], unique=False)
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('email', sa.String(length=254), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('role_id', sa.Integer(), nullable=False),
    sa.Column('language', sa.String(length=2), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.Column('gps_opt_in', sa.Boolean(), nullable=False),
    sa.Column('notification_prefs', sa.JSON(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("language IN ('en', 'kn')", name='ck_users_language'),
    sa.ForeignKeyConstraint(['role_id'], ['roles.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)
    op.create_table('audit_logs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('actor_id', sa.Integer(), nullable=True),
    sa.Column('action', sa.String(length=60), nullable=False),
    sa.Column('target', sa.String(length=80), nullable=True),
    sa.Column('detail', sa.JSON(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['actor_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_audit_logs_action'), 'audit_logs', ['action'], unique=False)
    op.create_index(op.f('ix_audit_logs_actor_id'), 'audit_logs', ['actor_id'], unique=False)
    op.create_geospatial_table('blind_turns',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('road_id', sa.Integer(), nullable=False),
    sa.Column('chainage_m', sa.Float(), nullable=False),
    sa.Column('severity', sa.String(length=10), nullable=False),
    sa.Column('warn_m', sa.Float(), nullable=False),
    sa.Column('source', sa.String(length=10), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('geom', Geometry(geometry_type='POINT', srid=4326, dimension=2, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry', nullable=False), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("severity IN ('moderate', 'sharp', 'hairpin')", name='ck_blind_turns_severity'),
    sa.ForeignKeyConstraint(['road_id'], ['roads.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_geospatial_index('idx_blind_turns_geom', 'blind_turns', ['geom'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_index(op.f('ix_blind_turns_road_id'), 'blind_turns', ['road_id'], unique=False)
    op.create_geospatial_table('community_reports',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('reporter_id', sa.Integer(), nullable=True),
    sa.Column('category', sa.String(length=16), nullable=False),
    sa.Column('description', sa.String(length=500), nullable=False),
    sa.Column('geom', Geometry(geometry_type='POINT', srid=4326, dimension=2, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry', nullable=False), nullable=False),
    sa.Column('road_id', sa.Integer(), nullable=True),
    sa.Column('chainage_m', sa.Float(), nullable=True),
    sa.Column('image_name', sa.String(length=60), nullable=True),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('duplicate_of', sa.Integer(), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('is_simulated', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("category IN ('construction', 'diversion', 'closure', 'breakdown', 'accident', 'blockage', 'restriction', 'hazard')", name='ck_community_reports_category'),
    sa.CheckConstraint("status IN ('pending', 'approved', 'rejected', 'resolved', 'expired')", name='ck_community_reports_status'),
    sa.ForeignKeyConstraint(['duplicate_of'], ['community_reports.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['reporter_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['road_id'], ['roads.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_geospatial_index('idx_community_reports_geom', 'community_reports', ['geom'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_index(op.f('ix_community_reports_expires_at'), 'community_reports', ['expires_at'], unique=False)
    op.create_index(op.f('ix_community_reports_reporter_id'), 'community_reports', ['reporter_id'], unique=False)
    op.create_index(op.f('ix_community_reports_road_id'), 'community_reports', ['road_id'], unique=False)
    op.create_index(op.f('ix_community_reports_status'), 'community_reports', ['status'], unique=False)
    op.create_table('emergency_contacts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('relation', sa.String(length=40), nullable=True),
    sa.Column('email', sa.String(length=254), nullable=True),
    sa.Column('phone', sa.String(length=20), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_emergency_contacts_user_id'), 'emergency_contacts', ['user_id'], unique=False)
    op.create_geospatial_table('emergency_events',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('message', sa.String(length=300), nullable=True),
    sa.Column('geom', Geometry(geometry_type='POINT', srid=4326, dimension=2, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry'), nullable=True),
    sa.Column('accuracy_m', sa.Double(), nullable=True),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('active', 'resolved', 'cancelled')", name='ck_emergency_events_status'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_geospatial_index('idx_emergency_events_geom', 'emergency_events', ['geom'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_index(op.f('ix_emergency_events_user_id'), 'emergency_events', ['user_id'], unique=False)
    op.create_table('fleet_operators',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('company', sa.String(length=120), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id')
    )
    op.create_table('notifications',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('category', sa.String(length=12), nullable=False),
    sa.Column('severity', sa.String(length=10), nullable=False),
    sa.Column('title_en', sa.String(length=160), nullable=False),
    sa.Column('title_kn', sa.String(length=240), nullable=False),
    sa.Column('body_en', sa.Text(), nullable=False),
    sa.Column('body_kn', sa.Text(), nullable=False),
    sa.Column('dedupe_key', sa.String(length=120), nullable=False),
    sa.Column('is_simulated', sa.Boolean(), nullable=False),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("category IN ('wildlife', 'ghat', 'weather', 'traffic', 'accident', 'closure', 'emergency')", name='ck_notifications_category'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_notifications_dedupe', 'notifications', ['user_id', 'dedupe_key', 'created_at'], unique=False)
    op.create_index(op.f('ix_notifications_user_id'), 'notifications', ['user_id'], unique=False)
    op.create_table('password_resets',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('used', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token_hash')
    )
    op.create_index(op.f('ix_password_resets_user_id'), 'password_resets', ['user_id'], unique=False)
    op.create_table('road_rules',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('road_id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=40), nullable=False),
    sa.Column('vehicles', sa.JSON(), nullable=False),
    sa.Column('effect', sa.String(length=12), nullable=False),
    sa.Column('start_time', sa.Time(), nullable=True),
    sa.Column('end_time', sa.Time(), nullable=True),
    sa.Column('months', sa.JSON(), nullable=True),
    sa.Column('text_en', sa.Text(), nullable=False),
    sa.Column('text_kn', sa.Text(), nullable=False),
    sa.Column('source_name', sa.String(length=120), nullable=False),
    sa.Column('source_url', sa.Text(), nullable=True),
    sa.Column('source_date', sa.Date(), nullable=True),
    sa.Column('verification', sa.String(length=20), nullable=False),
    sa.Column('last_checked', sa.DateTime(timezone=True), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("effect IN ('closed', 'restricted')", name='ck_road_rules_effect'),
    sa.ForeignKeyConstraint(['road_id'], ['roads.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_road_rules_road_id'), 'road_rules', ['road_id'], unique=False)
    op.create_table('road_segments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('road_id', sa.Integer(), nullable=False),
    sa.Column('seq', sa.Integer(), nullable=False),
    sa.Column('from_m', sa.Float(), nullable=False),
    sa.Column('to_m', sa.Float(), nullable=False),
    sa.ForeignKeyConstraint(['road_id'], ['roads.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('road_id', 'seq')
    )
    op.create_index(op.f('ix_road_segments_road_id'), 'road_segments', ['road_id'], unique=False)
    op.create_geospatial_table('traffic_incidents',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('road_id', sa.Integer(), nullable=False),
    sa.Column('chainage_m', sa.Float(), nullable=False),
    sa.Column('geom', Geometry(geometry_type='POINT', srid=4326, dimension=2, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry', nullable=False), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('severity', sa.Integer(), nullable=False),
    sa.Column('lanes_total', sa.Integer(), nullable=False),
    sa.Column('lanes_blocked', sa.Integer(), nullable=False),
    sa.Column('speed_kmh', sa.Float(), nullable=False),
    sa.Column('queue_m', sa.Float(), nullable=False),
    sa.Column('inflow_vph', sa.Float(), nullable=False),
    sa.Column('outflow_vph', sa.Float(), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('cleared_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('is_simulated', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('congestion', 'accident', 'breakdown', 'closure', 'construction', 'bottleneck')", name='ck_traffic_incidents_kind'),
    sa.ForeignKeyConstraint(['road_id'], ['roads.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_geospatial_index('idx_traffic_incidents_geom', 'traffic_incidents', ['geom'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_index(op.f('ix_traffic_incidents_road_id'), 'traffic_incidents', ['road_id'], unique=False)
    op.create_index(op.f('ix_traffic_incidents_status'), 'traffic_incidents', ['status'], unique=False)
    op.create_geospatial_table('trips',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('origin', sa.String(length=40), nullable=False),
    sa.Column('destination', sa.String(length=40), nullable=False),
    sa.Column('stops', sa.JSON(), nullable=False),
    sa.Column('vehicle', sa.String(length=16), nullable=False),
    sa.Column('preference', sa.String(length=10), nullable=False),
    sa.Column('depart_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('arrive_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('road_slugs', sa.JSON(), nullable=False),
    sa.Column('summary', sa.JSON(), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('share_token_hash', sa.String(length=64), nullable=True),
    sa.Column('share_expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('last_geom', Geometry(geometry_type='POINT', srid=4326, dimension=2, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry'), nullable=True),
    sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('planned', 'active', 'completed', 'cancelled')", name='ck_trips_status'),
    sa.CheckConstraint("vehicle IN ('motorcycle', 'car', 'bus', 'truck')", name='ck_trips_vehicle'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('share_token_hash')
    )
    op.create_geospatial_index('idx_trips_last_geom', 'trips', ['last_geom'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_index(op.f('ix_trips_status'), 'trips', ['status'], unique=False)
    op.create_index(op.f('ix_trips_user_id'), 'trips', ['user_id'], unique=False)
    op.create_table('verification_records',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('report_type', sa.String(length=12), nullable=False),
    sa.Column('report_id', sa.Integer(), nullable=False),
    sa.Column('admin_id', sa.Integer(), nullable=True),
    sa.Column('from_status', sa.String(length=16), nullable=False),
    sa.Column('to_status', sa.String(length=16), nullable=False),
    sa.Column('note', sa.String(length=300), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['admin_id'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_verification_records_report_id'), 'verification_records', ['report_id'], unique=False)
    op.create_geospatial_table('wildlife_reports',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('species_id', sa.Integer(), nullable=False),
    sa.Column('reporter_id', sa.Integer(), nullable=True),
    sa.Column('reporter_type', sa.String(length=24), nullable=False),
    sa.Column('geom', Geometry(geometry_type='POINT', srid=4326, dimension=2, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry', nullable=False), nullable=False),
    sa.Column('road_id', sa.Integer(), nullable=True),
    sa.Column('chainage_m', sa.Float(), nullable=True),
    sa.Column('heading', sa.String(length=16), nullable=True),
    sa.Column('note', sa.String(length=300), nullable=True),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('confidence', sa.Float(), nullable=False),
    sa.Column('seen_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('is_simulated', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('unverified', 'under_review', 'verified', 'expired', 'rejected')", name='ck_wildlife_reports_status'),
    sa.ForeignKeyConstraint(['reporter_id'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['road_id'], ['roads.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['species_id'], ['wildlife_species.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_geospatial_index('idx_wildlife_reports_geom', 'wildlife_reports', ['geom'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_index(op.f('ix_wildlife_reports_expires_at'), 'wildlife_reports', ['expires_at'], unique=False)
    op.create_index(op.f('ix_wildlife_reports_reporter_id'), 'wildlife_reports', ['reporter_id'], unique=False)
    op.create_index(op.f('ix_wildlife_reports_road_id'), 'wildlife_reports', ['road_id'], unique=False)
    op.create_index(op.f('ix_wildlife_reports_status'), 'wildlife_reports', ['status'], unique=False)
    op.create_table('emergency_deliveries',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('event_id', sa.Integer(), nullable=False),
    sa.Column('contact_name', sa.String(length=80), nullable=False),
    sa.Column('channel', sa.String(length=10), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['event_id'], ['emergency_events.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_emergency_deliveries_event_id'), 'emergency_deliveries', ['event_id'], unique=False)
    op.create_table('vehicles',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('owner_id', sa.Integer(), nullable=False),
    sa.Column('fleet_id', sa.Integer(), nullable=True),
    sa.Column('label', sa.String(length=60), nullable=False),
    sa.Column('category', sa.String(length=16), nullable=False),
    sa.Column('pseudonym', sa.String(length=16), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("category IN ('motorcycle', 'car', 'bus', 'truck')", name='ck_vehicles_category'),
    sa.ForeignKeyConstraint(['fleet_id'], ['fleet_operators.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('pseudonym')
    )
    op.create_index(op.f('ix_vehicles_fleet_id'), 'vehicles', ['fleet_id'], unique=False)
    op.create_index(op.f('ix_vehicles_owner_id'), 'vehicles', ['owner_id'], unique=False)
    op.create_geospatial_table('vehicle_positions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('vehicle_id', sa.Integer(), nullable=False),
    sa.Column('geom', Geometry(geometry_type='POINT', srid=4326, dimension=2, spatial_index=False, from_text='ST_GeomFromEWKT', name='geometry', nullable=False), nullable=False),
    sa.Column('speed_kmh', sa.Float(), nullable=False),
    sa.Column('accuracy_m', sa.Float(), nullable=False),
    sa.Column('road_id', sa.Integer(), nullable=True),
    sa.Column('chainage_m', sa.Float(), nullable=True),
    sa.Column('direction', sa.Integer(), nullable=False),
    sa.Column('recorded_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['road_id'], ['roads.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['vehicle_id'], ['vehicles.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_geospatial_index('idx_vehicle_positions_geom', 'vehicle_positions', ['geom'], unique=False, postgresql_using='gist', postgresql_ops={})
    op.create_index('ix_positions_vehicle_time', 'vehicle_positions', ['vehicle_id', 'recorded_at'], unique=False)
    op.create_index(op.f('ix_vehicle_positions_recorded_at'), 'vehicle_positions', ['recorded_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_vehicle_positions_recorded_at'), table_name='vehicle_positions')
    op.drop_index('ix_positions_vehicle_time', table_name='vehicle_positions')
    op.drop_geospatial_index('idx_vehicle_positions_geom', table_name='vehicle_positions', postgresql_using='gist', column_name='geom')
    op.drop_geospatial_table('vehicle_positions')
    op.drop_index(op.f('ix_vehicles_owner_id'), table_name='vehicles')
    op.drop_index(op.f('ix_vehicles_fleet_id'), table_name='vehicles')
    op.drop_table('vehicles')
    op.drop_index(op.f('ix_emergency_deliveries_event_id'), table_name='emergency_deliveries')
    op.drop_table('emergency_deliveries')
    op.drop_index(op.f('ix_wildlife_reports_status'), table_name='wildlife_reports')
    op.drop_index(op.f('ix_wildlife_reports_road_id'), table_name='wildlife_reports')
    op.drop_index(op.f('ix_wildlife_reports_reporter_id'), table_name='wildlife_reports')
    op.drop_index(op.f('ix_wildlife_reports_expires_at'), table_name='wildlife_reports')
    op.drop_geospatial_index('idx_wildlife_reports_geom', table_name='wildlife_reports', postgresql_using='gist', column_name='geom')
    op.drop_geospatial_table('wildlife_reports')
    op.drop_index(op.f('ix_verification_records_report_id'), table_name='verification_records')
    op.drop_table('verification_records')
    op.drop_index(op.f('ix_trips_user_id'), table_name='trips')
    op.drop_index(op.f('ix_trips_status'), table_name='trips')
    op.drop_geospatial_index('idx_trips_last_geom', table_name='trips', postgresql_using='gist', column_name='last_geom')
    op.drop_geospatial_table('trips')
    op.drop_index(op.f('ix_traffic_incidents_status'), table_name='traffic_incidents')
    op.drop_index(op.f('ix_traffic_incidents_road_id'), table_name='traffic_incidents')
    op.drop_geospatial_index('idx_traffic_incidents_geom', table_name='traffic_incidents', postgresql_using='gist', column_name='geom')
    op.drop_geospatial_table('traffic_incidents')
    op.drop_index(op.f('ix_road_segments_road_id'), table_name='road_segments')
    op.drop_table('road_segments')
    op.drop_index(op.f('ix_road_rules_road_id'), table_name='road_rules')
    op.drop_table('road_rules')
    op.drop_index(op.f('ix_password_resets_user_id'), table_name='password_resets')
    op.drop_table('password_resets')
    op.drop_index(op.f('ix_notifications_user_id'), table_name='notifications')
    op.drop_index('ix_notifications_dedupe', table_name='notifications')
    op.drop_table('notifications')
    op.drop_table('fleet_operators')
    op.drop_index(op.f('ix_emergency_events_user_id'), table_name='emergency_events')
    op.drop_geospatial_index('idx_emergency_events_geom', table_name='emergency_events', postgresql_using='gist', column_name='geom')
    op.drop_geospatial_table('emergency_events')
    op.drop_index(op.f('ix_emergency_contacts_user_id'), table_name='emergency_contacts')
    op.drop_table('emergency_contacts')
    op.drop_index(op.f('ix_community_reports_status'), table_name='community_reports')
    op.drop_index(op.f('ix_community_reports_road_id'), table_name='community_reports')
    op.drop_index(op.f('ix_community_reports_reporter_id'), table_name='community_reports')
    op.drop_index(op.f('ix_community_reports_expires_at'), table_name='community_reports')
    op.drop_geospatial_index('idx_community_reports_geom', table_name='community_reports', postgresql_using='gist', column_name='geom')
    op.drop_geospatial_table('community_reports')
    op.drop_index(op.f('ix_blind_turns_road_id'), table_name='blind_turns')
    op.drop_geospatial_index('idx_blind_turns_geom', table_name='blind_turns', postgresql_using='gist', column_name='geom')
    op.drop_geospatial_table('blind_turns')
    op.drop_index(op.f('ix_audit_logs_actor_id'), table_name='audit_logs')
    op.drop_index(op.f('ix_audit_logs_action'), table_name='audit_logs')
    op.drop_table('audit_logs')
    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.drop_table('users')
    op.drop_index(op.f('ix_roads_start_id'), table_name='roads')
    op.drop_index(op.f('ix_roads_ghat_id'), table_name='roads')
    op.drop_index(op.f('ix_roads_forest_id'), table_name='roads')
    op.drop_index(op.f('ix_roads_end_id'), table_name='roads')
    op.drop_geospatial_index('idx_roads_geom', table_name='roads', postgresql_using='gist', column_name='geom')
    op.drop_geospatial_table('roads')
    op.drop_table('wildlife_species')
    op.drop_index(op.f('ix_weather_records_forecast_for'), table_name='weather_records')
    op.drop_geospatial_index('idx_weather_records_geom', table_name='weather_records', postgresql_using='gist', column_name='geom')
    op.drop_geospatial_table('weather_records')
    op.drop_table('roles')
    op.drop_table('revoked_tokens')
    op.drop_geospatial_index('idx_places_geom', table_name='places', postgresql_using='gist', column_name='geom')
    op.drop_geospatial_table('places')
    op.drop_table('ghat_zones')
    op.drop_table('forest_zones')
    op.drop_table('app_settings')
