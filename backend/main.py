
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from typing import Literal
from sqlalchemy.orm import Session
from groq import Groq
from dotenv import load_dotenv
from pathlib import Path

import os
import uuid
import re
import json

from datetime import datetime
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import URLError, HTTPError

from database import engine, Base, SessionLocal
from models import IncidentDB, EmergencyAlertDB


# Load environment variables
load_dotenv(Path(__file__).resolve().parent / ".env")

api_key = os.getenv("GROQ_API_KEY")
client = Groq(api_key=api_key) if api_key else None


# Create database tables
Base.metadata.create_all(bind=engine)


# Initialize FastAPI
app = FastAPI(
    title="RoadRescue AI",
    description="AI-powered Road Incident Reporting and Analysis System",
    version="1.0.0"
)


ALLOWED_URGENCY = ["Low", "Medium", "High", "Critical"]


# Database connection
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Incident Request Model
class IncidentRequest(BaseModel):

    incident_type: str = Field(min_length=3, max_length=100)
    location: str = Field(min_length=3, max_length=300)
    description: str = Field(min_length=10, max_length=1000)

    severity: Literal["Low", "Medium", "High", "Critical"]

    @field_validator(
        "incident_type",
        "location",
        "description",
        mode="before"
    )
    @classmethod
    def validate_text(cls, value):

        if not isinstance(value, str):
            raise ValueError("Value must be text")

        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty")

        return value

    @field_validator("severity", mode="before")
    @classmethod
    def validate_severity(cls, value):

        if not isinstance(value, str):
            raise ValueError("Severity must be text")

        value = value.strip().capitalize()

        if value not in ALLOWED_URGENCY:
            raise ValueError(
                "Severity must be Low, Medium, High, or Critical"
            )

        return value


# Location Request Model
class LocationRequest(BaseModel):

    address: str = Field(min_length=3, max_length=300)

    @field_validator("address", mode="before")
    @classmethod
    def validate_address(cls, value):

        if not isinstance(value, str):
            raise ValueError("Address must be text")

        value = value.strip()

        if not value:
            raise ValueError("Address cannot be empty")

        return value


# Emergency Alert Request Model
class EmergencyAlertRequest(BaseModel):

    incident_id: str = Field(min_length=1)
    contact: str = Field(min_length=5, max_length=20)
    message: str = Field(min_length=5, max_length=1000)

    @field_validator(
        "incident_id",
        "contact",
        "message",
        mode="before"
    )
    @classmethod
    def validate_alert_fields(cls, value):

        if not isinstance(value, str):
            raise ValueError("Value must be text")

        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty")

        return value


# Home endpoint
@app.get("/")
def home():

    return {
        "message": "Welcome to RoadRescue AI",
        "status": "Backend Running Successfully",
        "version": "1.0.0"
    }


# Location Geocoding Endpoint - LocationIQ
@app.post("/location/geocode")
def geocode_location(request: LocationRequest):

    locationiq_key = os.getenv("LOCATIONIQ_API_KEY")

    if not locationiq_key:
        raise HTTPException(
            status_code=503,
            detail="Location service API key is not configured."
        )

    params = urlencode({
        "key": locationiq_key,
        "q": request.address,
        "format": "json"
    })

    url = f"https://us1.locationiq.com/v1/search?{params}"

    try:

        with urlopen(url, timeout=15) as response:
            data = json.loads(response.read().decode("utf-8"))

        if not data:
            raise HTTPException(
                status_code=404,
                detail="Location not found. Please enter a valid address."
            )

        result = data[0]

        return {
            "message": "Location coordinates retrieved successfully",
            "input_address": request.address,
            "formatted_address": result["display_name"],
            "latitude": float(result["lat"]),
            "longitude": float(result["lon"])
        }

    except HTTPException:
        raise

    except HTTPError as error:

        print("LOCATIONIQ HTTP ERROR:", error.code)

        raise HTTPException(
            status_code=503,
            detail="Location service request failed. Please check the API configuration."
        )

    except (URLError, TimeoutError, ValueError, KeyError) as error:

        print("LOCATIONIQ ERROR:", repr(error))

        raise HTTPException(
            status_code=503,
            detail="Location service is temporarily unavailable. Please try again later."
        )


# Validate AI Urgency Level
def validate_urgency(ai_text, reported_severity):

    match = re.search(
        r"Suggested Urgency Level\s*[:\-*]*\s*(Low|Medium|High|Critical)\b",
        ai_text,
        re.IGNORECASE
    )

    if match:
        return match.group(1).capitalize()

    if reported_severity in ALLOWED_URGENCY:
        return reported_severity

    return "Unclassified"


# AI Incident Analysis
def analyze_incident(incident):

    if client is None:
        raise HTTPException(
            status_code=503,
            detail="Groq API key is missing."
        )

    prompt = f"""
You are RoadRescue AI, an AI assistant for road incident reporting.

Analyze this incident using only the provided information.

Incident Type: {incident.incident_type}
Location: {incident.location}
Description: {incident.description}
Reported Severity: {incident.severity}

Return these sections:

1. Incident Summary

2. Suggested Urgency Level:
Choose exactly ONE:
Low, Medium, High, Critical

3. General Safety Recommendations

4. Prevention Recommendations

STRICT SAFETY RULES:

- Never invent facts, injuries, casualties, or damage.
- Never generate emergency phone numbers.
- Never invent hospitals, police stations, or addresses.
- Never claim emergency services have been contacted.
- Do not instruct untrained people to approach accident vehicles.
- Do not instruct people to place warning triangles or objects
  on or near roads.
- Do not instruct people to control traffic or handle hazards.
- Recommend moving to a safe location away from traffic.
- Recommend contacting emergency responders through official
  channels when needed.
- Do not exaggerate the reported severity.
- Urgency is only an AI-generated suggestion.

Keep the response short and structured.
"""

    try:

        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            max_completion_tokens=800
        )

        ai_text = response.choices[0].message.content

        if not ai_text:
            raise ValueError("Empty AI response")

        unsafe_phrases = [
            "place a reflective warning triangle",
            "place a warning triangle",
            "direct traffic",
            "control traffic",
            "move the damaged vehicle",
            "approach the accident vehicle",
            "handle fuel spills"
        ]

        if any(
            phrase in ai_text.lower()
            for phrase in unsafe_phrases
        ):

            return (
                "AI analysis contained unsafe recommendations "
                "and was not displayed.\n\n"
                "General Safety Guidance:\n"
                "- Move to a safe location away from traffic.\n"
                "- Do not approach accident vehicles or road hazards.\n"
                "- Contact emergency responders through official "
                "channels when needed.\n"
                "- Follow instructions from emergency responders.\n\n"
                "Suggested Urgency Level: Unclassified"
            )

        urgency = validate_urgency(
            ai_text,
            incident.severity
        )

        ai_text = re.sub(
            r"(?im)^\s*(?:\*\*)?\s*(?:2\.\s*)?Suggested Urgency Level.*$",
            "",
            ai_text
        )

        ai_text = re.sub(
            r"(?im)^\s*(?:Low|Medium|High|Critical)\s*$",
            "",
            ai_text
        )

        ai_text = re.sub(
            r"\s*\([^)]*\b(?:112|100|101|102|108)\b[^)]*\)",
            "",
            ai_text
        )

        ai_text = re.sub(
            r"\b(?:112|100|101|102|108)\b",
            "official emergency channels",
            ai_text
        )

        ai_text = re.sub(
            r"\n{3,}",
            "\n\n",
            ai_text
        ).strip()

        urgency_section = (
            f"2. Suggested Urgency Level: {urgency}"
        )

        safety_heading = re.search(
            r"(?im)^\s*(?:\*\*)?3\.\s*General Safety Recommendations",
            ai_text
        )

        if safety_heading:

            ai_text = (
                ai_text[:safety_heading.start()].rstrip()
                + "\n\n"
                + urgency_section
                + "\n\n"
                + ai_text[safety_heading.start():].lstrip()
            )

        else:

            ai_text += "\n\n" + urgency_section

        return ai_text

    except HTTPException:
        raise

    except Exception as error:

        print("GROQ ERROR:", repr(error))

        raise HTTPException(
            status_code=502,
            detail="AI analysis failed. Please try again."
        )


# Report Incident Endpoint
@app.post("/report-incident")
def report_incident(
    incident: IncidentRequest,
    db: Session = Depends(get_db)
):

    incident_uuid = str(uuid.uuid4())

    ai_analysis = analyze_incident(incident)

    new_incident = IncidentDB(
        incident_id=incident_uuid,
        incident_type=incident.incident_type,
        location=incident.location,
        description=incident.description,
        severity=incident.severity,
        reported_at=datetime.now().isoformat(),
        status="Reported",
        analysis=ai_analysis
    )

    try:

        db.add(new_incident)
        db.commit()
        db.refresh(new_incident)

    except Exception as error:

        db.rollback()

        print("DATABASE ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Failed to save incident."
        )

    return {
        "message": "Incident reported successfully",
        "incident_id": new_incident.incident_id,
        "database_id": new_incident.id,
        "analysis": new_incident.analysis
    }


# Get All Incidents
@app.get("/incidents")
def get_incidents(db: Session = Depends(get_db)):

    incidents = (
        db.query(IncidentDB)
        .order_by(IncidentDB.id.desc())
        .all()
    )

    return {
        "total_incidents": len(incidents),
        "incidents": [
            {
                "database_id": item.id,
                "incident_id": item.incident_id,
                "incident_type": item.incident_type,
                "location": item.location,
                "description": item.description,
                "severity": item.severity,
                "reported_at": item.reported_at,
                "status": item.status,
                "analysis": item.analysis
            }
            for item in incidents
        ]
    }


# Get Incident By UUID
@app.get("/incidents/{incident_id}")
def get_incident(
    incident_id: str,
    db: Session = Depends(get_db)
):

    incident = (
        db.query(IncidentDB)
        .filter(IncidentDB.incident_id == incident_id)
        .first()
    )

    if not incident:

        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    return {
        "database_id": incident.id,
        "incident_id": incident.incident_id,
        "incident_type": incident.incident_type,
        "location": incident.location,
        "description": incident.description,
        "severity": incident.severity,
        "reported_at": incident.reported_at,
        "status": incident.status,
        "analysis": incident.analysis
    }


# Create Emergency Alert
@app.post("/emergency-alert")
def create_emergency_alert(
    request: EmergencyAlertRequest,
    db: Session = Depends(get_db)
):

    incident = (
        db.query(IncidentDB)
        .filter(IncidentDB.incident_id == request.incident_id)
        .first()
    )

    if not incident:

        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    new_alert = EmergencyAlertDB(
        alert_id=str(uuid.uuid4()),
        incident_id=request.incident_id,
        contact=request.contact,
        message=request.message,
        status="Pending",
        created_at=datetime.now().isoformat()
    )

    try:

        db.add(new_alert)
        db.commit()
        db.refresh(new_alert)

    except Exception as error:

        db.rollback()

        print("EMERGENCY ALERT ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Failed to save emergency alert."
        )

    return {
        "message": "Emergency alert recorded successfully",
        "alert_id": new_alert.alert_id,
        "incident_id": new_alert.incident_id,
        "status": new_alert.status,
        "created_at": new_alert.created_at
    }


# Get All Emergency Alerts
@app.get("/emergency-alerts")
def get_emergency_alerts(db: Session = Depends(get_db)):

    alerts = (
        db.query(EmergencyAlertDB)
        .order_by(EmergencyAlertDB.id.desc())
        .all()
    )

    return {
        "total_alerts": len(alerts),
        "alerts": [
            {
                "alert_id": alert.alert_id,
                "incident_id": alert.incident_id,
                "contact": alert.contact,
                "message": alert.message,
                "status": alert.status,
                "created_at": alert.created_at
            }
            for alert in alerts
        ]
    }


# Emergency Alert Status Request
class AlertStatusRequest(BaseModel):

    status: Literal["Pending", "Acknowledged", "Resolved"]


# Update Emergency Alert Status
@app.put("/emergency-alerts/{alert_id}/status")
def update_emergency_alert_status(
    alert_id: str,
    request: AlertStatusRequest,
    db: Session = Depends(get_db)
):

    alert = (
        db.query(EmergencyAlertDB)
        .filter(EmergencyAlertDB.alert_id == alert_id)
        .first()
    )

    if not alert:
        raise HTTPException(
            status_code=404,
            detail="Emergency alert not found"
        )

    alert.status = request.status

    try:

        db.commit()
        db.refresh(alert)

    except Exception as error:

        db.rollback()

        print("ALERT STATUS UPDATE ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Failed to update emergency alert status."
        )

    return {
        "message": "Emergency alert status updated successfully",
        "alert_id": alert.alert_id,
        "incident_id": alert.incident_id,
        "status": alert.status,
        "created_at": alert.created_at
    }


# Dashboard Statistics API
@app.get("/dashboard/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):

    incidents = db.query(IncidentDB).all()
    alerts = db.query(EmergencyAlertDB).all()

    severity_counts = {
        "Low": 0,
        "Medium": 0,
        "High": 0,
        "Critical": 0
    }

    for incident in incidents:
        if incident.severity in severity_counts:
            severity_counts[incident.severity] += 1

    alert_status_counts = {
        "Pending": 0,
        "Acknowledged": 0,
        "Resolved": 0
    }

    for alert in alerts:
        if alert.status in alert_status_counts:
            alert_status_counts[alert.status] += 1

    return {
        "total_incidents": len(incidents),
        "total_emergency_alerts": len(alerts),
        "incidents_by_severity": severity_counts,
        "alerts_by_status": alert_status_counts
    }


# Incident Status Request Model
class IncidentStatusRequest(BaseModel):

    status: Literal["Reported", "In Progress", "Resolved"]


# Update Incident Status
@app.put("/incidents/{incident_id}/status")
def update_incident_status(
    incident_id: str,
    request: IncidentStatusRequest,
    db: Session = Depends(get_db)
):

    incident = (
        db.query(IncidentDB)
        .filter(IncidentDB.incident_id == incident_id)
        .first()
    )

    if not incident:
        raise HTTPException(
            status_code=404,
            detail="Incident not found"
        )

    incident.status = request.status

    try:

        db.commit()
        db.refresh(incident)

    except Exception as error:

        db.rollback()

        print("INCIDENT STATUS UPDATE ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Failed to update incident status."
        )

    return {
        "message": "Incident status updated successfully",
        "incident_id": incident.incident_id,
        "status": incident.status
    }


# Filter Incidents By Severity
@app.get("/incidents/filter/{severity}")
def filter_incidents_by_severity(
    severity: Literal["Low", "Medium", "High", "Critical"],
    db: Session = Depends(get_db)
):

    incidents = (
        db.query(IncidentDB)
        .filter(IncidentDB.severity == severity)
        .order_by(IncidentDB.id.desc())
        .all()
    )

    return {
        "severity": severity,
        "total_incidents": len(incidents),
        "incidents": [
            {
                "database_id": item.id,
                "incident_id": item.incident_id,
                "incident_type": item.incident_type,
                "location": item.location,
                "description": item.description,
                "severity": item.severity,
                "reported_at": item.reported_at,
                "status": item.status
            }
            for item in incidents
        ]
    }


# Filter Incidents By Status
@app.get("/incidents/status/{status}")
def filter_incidents_by_status(
    status: Literal["Reported", "In Progress", "Resolved"],
    db: Session = Depends(get_db)
):

    incidents = (
        db.query(IncidentDB)
        .filter(IncidentDB.status == status)
        .order_by(IncidentDB.id.desc())
        .all()
    )

    return {
        "status": status,
        "total_incidents": len(incidents),
        "incidents": [
            {
                "database_id": item.id,
                "incident_id": item.incident_id,
                "incident_type": item.incident_type,
                "location": item.location,
                "severity": item.severity,
                "reported_at": item.reported_at,
                "status": item.status
            }
            for item in incidents
        ]
    }
