"""Decides who should hear about something new. Used by the API and the simulator."""
from sqlalchemy.orm import Session

from app.models import CommunityReport, TrafficIncident, WildlifeReport, WildlifeSpecies
from app.services import traffic, wildlife
from app.services.intelligence import IntelligenceEngine
from app.services.messages import INCIDENT, say


def new_wildlife(db: Session, report: WildlifeReport) -> int:
    if report.road_id is None or (report.status != "verified" and report.confidence < wildlife.ALERT_CONFIDENCE):
        return 0
    engine = IntelligenceEngine(db)
    road = engine.network.by_id[report.road_id]
    species = db.get(WildlifeSpecies, report.species_id)
    return engine.notify_travellers(road, "wildlife", "critical" if report.status == "verified" else "caution",
                                    wildlife.alert_text(report, species, road), f"wildlife:{report.id}:{report.status}",
                                    report.is_simulated)


def new_incident(db: Session, incident: TrafficIncident) -> int:
    engine = IntelligenceEngine(db)
    road = engine.network.by_id[incident.road_id]
    return engine.notify_travellers(road, "accident" if incident.kind == "accident" else "traffic", "warning",
                                    traffic.alert_text(incident, road), f"incident:{incident.id}", incident.is_simulated)


def approved_report(db: Session, report: CommunityReport) -> int:
    if report.road_id is None:
        return 0
    engine = IntelligenceEngine(db)
    road = engine.network.by_id[report.road_id]
    closed = report.category == "closure"
    text = say("road_closed", road=road.name) if closed else say("road_report", incident=INCIDENT[report.category], road=road.name)
    category = "closure" if closed else "accident" if report.category == "accident" else "traffic"
    return engine.notify_travellers(road, category, "critical" if closed else "warning", text, f"report:{report.id}")
