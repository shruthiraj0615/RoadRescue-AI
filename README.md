# RoadRescue AI 🚗

### AI-Powered Road Incident Reporting and Analysis System

RoadRescue AI is an AI-powered backend system designed to report road incidents, analyze incident details using AI, and manage incident records through REST APIs.

## 🚀 Features

- **Incident Reporting:** Submit road incidents with type, location, description, and severity.
- **AI-Based Analysis:** Generate incident assessments using Groq AI.
- **Location Geocoding:** Convert location names into geographic coordinates.
- **Incident Management:** Retrieve all reported incidents or fetch an individual incident by ID.
- **Input Validation:** Validate required fields, descriptions, and severity levels.
- **Database Integration:** Store incident records using SQLite.

## 🛠️ Tech Stack

- Python
- FastAPI
- SQLAlchemy
- SQLite
- Groq AI API
- Geopy / Nominatim
- Uvicorn
- Render

## 📌 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Check backend status |
| POST | `/location/geocode` | Convert address into coordinates |
| POST | `/report-incident` | Report and analyze an incident |
| GET | `/incidents` | Retrieve all incidents |
| GET | `/incidents/{incident_id}` | Retrieve an incident by ID |

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/shruthiraj0615/RoadRescue-AI.git
cd RoadRescue-AI
```

### 2. Create a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r backend/requirements.txt
```

### 4. Configure environment variables

Create a `.env` file inside the backend folder and add:

```env
GROQ_API_KEY=your_groq_api_key
```

### 5. Run the backend

```bash
cd backend
python3 -m uvicorn main:app --reload --port 8000
```

## 📖 API Documentation

After starting the backend, open:

`http://127.0.0.1:8000/docs`

## 🌐 Live Deployment

**Backend URL:** https://roadrescue-ai.onrender.com

**API Documentation:** https://roadrescue-ai.onrender.com/docs

## 👩‍💻 Project Team

Developed as part of the **IIT Madras Road Safety Hackathon 2027**.

---

**RoadRescue AI – Making Road Incident Reporting Smarter with AI.**