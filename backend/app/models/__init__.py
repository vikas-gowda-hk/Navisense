from app.core.db import Base
from app.models.operations import AppSetting, AuditLog, EmergencyContact, EmergencyDelivery, EmergencyEvent, Notification, Trip
from app.models.reports import (
                                   CommunityReport,
                                   TrafficIncident,
                                   VerificationRecord,
                                   WeatherRecord,
                                   WildlifeReport,
                                   WildlifeSpecies,
)
from app.models.roads import BlindTurn, ForestZone, GhatZone, Place, Road, RoadRule, RoadSegment
from app.models.users import FleetOperator, PasswordReset, RevokedToken, Role, User, Vehicle, VehiclePosition

__all__ = [name for name in dir() if name[0].isupper()]
