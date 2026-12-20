
from sqlalchemy import Column, Integer, String, Text
from database import Base


class IncidentDB(Base):
    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    incident_id = Column(String, unique=True, nullable=True)
    incident_type = Column(String, nullable=False)
    location = Column(String, nullable=False)
    description = Column(String, nullable=False)
    severity = Column(String, nullable=False)
    reported_at = Column(String, nullable=True)
    status = Column(String, nullable=True)
    analysis = Column(Text, nullable=True)


class EmergencyAlertDB(Base):
    __tablename__ = "emergency_alerts"

    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(String, unique=True, nullable=False)
    incident_id = Column(String, nullable=False)
    contact = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    status = Column(String, default="Pending")
    created_at = Column(String, nullable=False)
