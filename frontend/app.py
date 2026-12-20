
import streamlit as st
import requests
import pandas as pd
import pydeck as pdk

# ==================================================
# CONFIGURATION
# ==================================================

API_URL = "https://roadrescue-ai.onrender.com"
OSRM_URL = "https://router.project-osrm.org"

st.set_page_config(
    page_title="RoadRescue AI",
    page_icon="🚗",
    layout="wide"
)


# ==================================================
# API HELPERS
# ==================================================

def api_get(endpoint):
    try:
        response = requests.get(
            f"{API_URL}{endpoint}",
            timeout=60
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        st.error(f"Backend connection error: {e}")

        if e.response is not None:
            st.error(e.response.text)

        return None


def api_post(endpoint, data):
    try:
        response = requests.post(
            f"{API_URL}{endpoint}",
            json=data,
            timeout=60
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        st.error(f"Request failed: {e}")

        if e.response is not None:
            st.error(e.response.text)

        return None


def api_put(endpoint, data):
    try:
        response = requests.put(
            f"{API_URL}{endpoint}",
            json=data,
            timeout=30
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        st.error(f"Update failed: {e}")

        if e.response is not None:
            st.error(e.response.text)

        return None


def get_incident_list(data):
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        return data.get("incidents", data.get("data", []))

    return []


def get_alert_list(data):
    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        return data.get("alerts", data.get("data", []))

    return []


def get_coordinates(result):
    if not isinstance(result, dict):
        return None, None

    latitude = result.get("latitude", result.get("lat"))
    longitude = result.get(
        "longitude",
        result.get("lon", result.get("lng"))
    )

    try:
        if latitude is None or longitude is None:
            return None, None

        return float(latitude), float(longitude)

    except (ValueError, TypeError):
        return None, None


# ==================================================
# LOCATION HELPERS
# ==================================================

def normalize_location(location):
    location = str(location).strip()

    if "maisammaguda" in location.lower():
        return "Maisammaguda, Medchal, Telangana, India"

    if "telangana" not in location.lower():
        location += ", Telangana"

    if "india" not in location.lower():
        location += ", India"

    return location


def geocode_location(address):
    full_address = normalize_location(address)

    result = api_post(
        "/location/geocode",
        {"address": full_address}
    )

    return get_coordinates(result)


# ==================================================
# ROUTE CALCULATION
# ==================================================

def calculate_route(start_lat, start_lon, end_lat, end_lon):

    try:
        url = (
            f"{OSRM_URL}/route/v1/driving/"
            f"{start_lon},{start_lat};{end_lon},{end_lat}"
        )

        response = requests.get(
            url,
            params={
                "overview": "full",
                "geometries": "geojson",
                "steps": "false"
            },
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        if data.get("code") != "Ok" or not data.get("routes"):
            st.error("No driving route found between these locations.")
            return None

        route = data["routes"][0]

        return {
            "coordinates": route["geometry"]["coordinates"],
            "distance_km": route["distance"] / 1000,
            "duration_min": route["duration"] / 60
        }

    except requests.RequestException as e:
        st.error(f"Routing service error: {e}")
        return None


# ==================================================
# ROUTE MAP
# ==================================================

def display_route_map(
    route_coordinates,
    start_lat,
    start_lon,
    end_lat,
    end_lon
):

    route_data = [{
        "path": route_coordinates
    }]

    incident_data = [{
        "position": [start_lon, start_lat]
    }]

    hospital_data = [{
        "position": [end_lon, end_lat]
    }]

    layers = [

        pdk.Layer(
            "PathLayer",
            data=route_data,
            get_path="path",
            get_color=[0, 100, 255],
            width_scale=10,
            width_min_pixels=5,
            pickable=True
        ),

        pdk.Layer(
            "ScatterplotLayer",
            data=incident_data,
            get_position="position",
            get_fill_color=[255, 0, 0],
            get_radius=150,
            radius_min_pixels=8,
            pickable=True
        ),

        pdk.Layer(
            "ScatterplotLayer",
            data=hospital_data,
            get_position="position",
            get_fill_color=[0, 180, 0],
            get_radius=150,
            radius_min_pixels=8,
            pickable=True
        )
    ]

    view_state = pdk.ViewState(
        latitude=(start_lat + end_lat) / 2,
        longitude=(start_lon + end_lon) / 2,
        zoom=11,
        pitch=0
    )

    deck = pdk.Deck(
        layers=layers,
        initial_view_state=view_state,
        tooltip={
            "text": "RoadRescue AI Route"
        }
    )

    st.pydeck_chart(
        deck,
        use_container_width=True
    )


# ==================================================
# HEADER
# ==================================================

st.title("🚗 RoadRescue AI")

st.subheader(
    "AI-Powered Road Incident Reporting and Analysis"
)

st.caption(
    "Smart incident reporting • AI assessment • Location management"
)


# ==================================================
# SIDEBAR
# ==================================================

st.sidebar.title("Navigation")

page = st.sidebar.radio(
    "Choose a page",
    [
        "Dashboard",
        "Report Incident",
        "Incidents",
        "Emergency Alerts",
        "Map"
    ]
)

st.sidebar.markdown("---")

st.sidebar.write("Backend API")

st.sidebar.link_button(
    "Open API Documentation",
    f"{API_URL}/docs"
)


# ==================================================
# DASHBOARD
# ==================================================

if page == "Dashboard":

    st.header("📊 Dashboard Overview")

    stats = api_get("/dashboard/stats")

    if isinstance(stats, dict):

        values = list(stats.items())

        if values:

            columns = st.columns(min(len(values), 4))

            for i, (key, value) in enumerate(values[:4]):

                if isinstance(value, dict):
                    display_value = " | ".join(
                        f"{k}: {v}" for k, v in value.items()
                    )
                else:
                    display_value = value

                columns[i].metric(
                    key.replace("_", " ").title(),
                    display_value
                )

        else:
            st.info("No dashboard statistics available.")

    else:
        st.warning("Could not load dashboard statistics.")

    st.markdown("---")

    st.subheader("🚨 Recent Incidents")

    data = api_get("/incidents")
    incidents = get_incident_list(data)

    if incidents:

        df = pd.DataFrame(incidents)

        st.write(f"Total incidents: {len(df)}")

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No incidents available yet.")

    if st.button("🔄 Refresh Dashboard"):
        st.rerun()


# ==================================================
# REPORT INCIDENT
# ==================================================

elif page == "Report Incident":

    st.header("🚨 Report a Road Incident")

    with st.form("incident_form"):

        incident_type = st.selectbox(
            "Incident Type",
            [
                "Road Accident",
                "Vehicle Breakdown",
                "Road Hazard",
                "Other"
            ]
        )

        location = st.text_input(
            "Incident Location",
            placeholder="Enter location"
        )

        description = st.text_area(
            "Incident Description",
            placeholder="Describe what happened..."
        )

        severity = st.selectbox(
            "Severity",
            [
                "Low",
                "Medium",
                "High"
            ]
        )

        submitted = st.form_submit_button(
            "Submit Incident Report"
        )

    if submitted:

        if not location.strip() or not description.strip():

            st.warning(
                "Please enter both location and description."
            )

        else:

            payload = {
                "incident_type": incident_type,
                "location": location.strip(),
                "description": description.strip(),
                "severity": severity
            }

            with st.spinner(
                "Submitting incident and generating AI analysis..."
            ):

                result = api_post(
                    "/report-incident",
                    payload
                )

            if result:

                st.success(
                    "Incident submitted successfully!"
                )

                st.subheader("🤖 AI Incident Assessment")

                st.json(result)


# ==================================================
# INCIDENT MANAGEMENT
# ==================================================

elif page == "Incidents":

    st.header("📋 Incident Management")

    data = api_get("/incidents")
    incidents = get_incident_list(data)

    if incidents:

        df = pd.DataFrame(incidents)

        st.write(f"Total incidents: {len(df)}")

        if "severity" in df.columns:

            severity_filter = st.selectbox(
                "Filter by Severity",
                [
                    "All",
                    "Low",
                    "Medium",
                    "High",
                    "Critical"
                ]
            )

            if severity_filter != "All":

                df = df[
                    df["severity"].astype(str).str.lower()
                    == severity_filter.lower()
                ]

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

        st.markdown("---")

        st.subheader("🔍 Search Incident")

        incident_id = st.text_input(
            "Enter Incident ID"
        )

        if st.button("Find Incident"):

            if incident_id.strip():

                result = api_get(
                    f"/incidents/{incident_id.strip()}"
                )

                if result:

                    st.subheader("Incident Details")
                    st.json(result)

            else:
                st.warning("Enter an Incident ID.")

    else:
        st.info("No incident records found.")


# ==================================================
# EMERGENCY ALERTS
# ==================================================

elif page == "Emergency Alerts":

    st.header("🚑 Emergency Alert Management")

    data = api_get("/incidents")
    incidents = get_incident_list(data)

    incident_options = {
        item["incident_id"]: item
        for item in incidents
        if item.get("incident_id")
    }

    if incident_options:

        st.subheader("Create Emergency Alert")

        selected_id = st.selectbox(
            "Select Incident",
            list(incident_options.keys())
        )

        selected_incident = incident_options[selected_id]

        st.write("Selected Incident Details")

        st.json({
            "Incident ID": selected_id,
            "Location": selected_incident.get("location"),
            "Severity": selected_incident.get("severity"),
            "Incident Type": selected_incident.get("incident_type")
        })

        st.markdown("---")

        st.subheader("Emergency Alert Details")

        contact = st.text_input(
            "Emergency Contact",
            max_chars=20,
            placeholder="Enter contact details"
        )

        message = st.text_area(
            "Alert Message",
            placeholder="Enter emergency alert message"
        )

        if st.button("Create Emergency Alert"):

            if not contact.strip() or not message.strip():

                st.warning("Please fill in all fields.")

            else:

                payload = {
                    "incident_id": selected_id,
                    "contact": contact.strip(),
                    "message": message.strip()
                }

                result = api_post(
                    "/emergency-alert",
                    payload
                )

                if result is not None:

                    st.success(
                        "Emergency alert created successfully!"
                    )

                    st.json(result)

                    st.rerun()

    else:

        st.info("No incidents available. Report an incident first.")

    st.markdown("---")

    st.subheader("📢 Existing Emergency Alerts")

    alerts = api_get("/emergency-alerts")
    alert_list = get_alert_list(alerts)

    if alert_list:

        st.dataframe(
            pd.DataFrame(alert_list),
            use_container_width=True,
            hide_index=True
        )

        st.markdown("---")

        st.subheader("🔄 Update Emergency Alert Status")

        alert_options = {
            str(alert["alert_id"]): alert
            for alert in alert_list
            if alert.get("alert_id")
        }

        if alert_options:

            selected_alert_id = st.selectbox(
                "Select Alert to Update",
                list(alert_options.keys())
            )

            current_alert = alert_options[selected_alert_id]

            st.write(
                "Current Status:",
                current_alert.get("status", "Unknown")
            )

            new_status = st.selectbox(
                "Choose New Status",
                [
                    "Pending",
                    "Acknowledged",
                    "Resolved"
                ]
            )

            if st.button("Update Alert Status"):

                payload = {
                    "status": new_status
                }

                result = api_put(
                    f"/emergency-alerts/{selected_alert_id}/status",
                    payload
                )

                if result is not None:

                    st.success(
                        "Emergency alert status updated successfully!"
                    )

                    st.json(result)

                    st.rerun()

        else:
            st.info("No valid alert IDs found.")

    elif alerts is not None:
        st.info("No emergency alerts found.")


# ==================================================
# MAP AND AMBULANCE ROUTE
# ==================================================

elif page == "Map":

    st.header("🗺️ Road Incident Location Map")

    st.write(
        "View reported incident locations and calculate "
        "estimated driving routes to hospitals."
    )

    # ----------------------------------------------
    # LOAD ALL INCIDENT LOCATIONS
    # ----------------------------------------------

    if st.button("📍 Load All Incident Locations"):

        with st.spinner("Fetching and locating incidents..."):

            data = api_get("/incidents")
            incidents = get_incident_list(data)

            map_points = []
            map_details = []
            location_cache = {}

            for incident in incidents:

                location = incident.get("location")

                if not location:
                    continue

                full_address = normalize_location(location)

                if full_address not in location_cache:

                    latitude, longitude = geocode_location(
                        full_address
                    )

                    location_cache[full_address] = (
                        latitude,
                        longitude
                    )

                latitude, longitude = location_cache[full_address]

                if latitude is not None and longitude is not None:

                    map_points.append({
                        "lat": latitude,
                        "lon": longitude
                    })

                    map_details.append({
                        "Incident ID": incident.get("incident_id", "N/A"),
                        "Incident Type": incident.get("incident_type", "N/A"),
                        "Location": location,
                        "Severity": incident.get("severity", "N/A"),
                        "Status": incident.get("status", "N/A"),
                        "Latitude": latitude,
                        "Longitude": longitude
                    })

        if map_points:

            st.success(
                f"Successfully located {len(map_points)} incident(s)."
            )

            st.subheader("📍 Incident Map")

            map_df = pd.DataFrame(map_points)

            st.map(
                map_df,
                latitude="lat",
                longitude="lon",
                size=100
            )

            st.subheader("📋 Mapped Incident Details")

            st.dataframe(
                pd.DataFrame(map_details),
                use_container_width=True,
                hide_index=True
            )

        elif data is not None:

            if incidents:
                st.warning("No incident locations could be geocoded.")
            else:
                st.info("No incidents available to display on the map.")

    # ----------------------------------------------
    # FIND A SPECIFIC LOCATION
    # ----------------------------------------------

    st.markdown("---")

    st.subheader("🔎 Find a Specific Location")

    address = st.text_input(
        "Enter an incident location",
        placeholder="Example: Maisammaguda, Medchal, Telangana, India"
    )

    if st.button("Find Location"):

        if address.strip():

            with st.spinner("Finding location..."):

                latitude, longitude = geocode_location(address)

            if latitude is not None and longitude is not None:

                st.success("Location found!")

                st.write(
                    f"Latitude: {latitude}, Longitude: {longitude}"
                )

                map_data = pd.DataFrame({
                    "lat": [latitude],
                    "lon": [longitude]
                })

                st.map(
                    map_data,
                    latitude="lat",
                    longitude="lon"
                )

            else:
                st.warning("Could not find this location.")

        else:
            st.warning("Please enter a location.")

    # ----------------------------------------------
    # AMBULANCE ROUTE VISUALIZATION
    # ----------------------------------------------

    st.markdown("---")

    st.header("🚑 Ambulance Route Visualization")

    st.caption(
        "Calculate an estimated driving route from an incident "
        "location to a selected hospital."
    )

    incident_data = api_get("/incidents")
    incident_list = get_incident_list(incident_data)

    incident_options = {
        incident.get("incident_id"): incident
        for incident in incident_list
        if incident.get("incident_id")
    }

    if incident_options:

        selected_incident_id = st.selectbox(
            "Select Reported Incident",
            list(incident_options.keys()),
            key="route_incident"
        )

        selected_incident = incident_options[selected_incident_id]

        incident_location = selected_incident.get("location", "")

        st.info(
            f"Incident Location: {incident_location}"
        )

        hospital_address = st.text_input(
            "Destination Hospital Address",
            placeholder="Example: Government Hospital, Medchal, Telangana, India",
            key="hospital_address"
        )

        if st.button("🚑 Calculate Ambulance Route"):

            if not hospital_address.strip():

                st.warning("Please enter the hospital address.")

            else:

                with st.spinner(
                    "Finding locations and calculating route..."
                ):

                    start_lat, start_lon = geocode_location(
                        incident_location
                    )

                    end_lat, end_lon = geocode_location(
                        hospital_address
                    )

                    if (
                        start_lat is not None
                        and start_lon is not None
                        and end_lat is not None
                        and end_lon is not None
                    ):

                        route = calculate_route(
                            start_lat,
                            start_lon,
                            end_lat,
                            end_lon
                        )

                    else:
                        route = None
                        st.error(
                            "Could not locate the incident or hospital. "
                            "Check the addresses and try again."
                        )

                if route:

                    st.success("Estimated driving route calculated!")

                    col1, col2 = st.columns(2)

                    col1.metric(
                        "Estimated Distance",
                        f"{route['distance_km']:.2f} km"
                    )

                    col2.metric(
                        "Estimated Travel Time",
                        f"{route['duration_min']:.0f} minutes"
                    )

                    st.subheader("🗺️ Route Map")

                    display_route_map(
                        route["coordinates"],
                        start_lat,
                        start_lon,
                        end_lat,
                        end_lon
                    )

                    st.markdown(
                        "**Red marker:** Incident location"
                    )

                    st.markdown(
                        "**Green marker:** Destination hospital"
                    )

                    st.markdown(
                        "**Blue line:** Estimated driving route"
                    )

    else:

        st.info(
            "No incidents available. Report an incident first "
            "to calculate a route."
        )

    st.markdown("---")

    st.caption(
        "RoadRescue AI | Incident geocoding and estimated "
        "driving route visualization. "
        "Routes use OSRM and do not provide live traffic, "
        "ambulance dispatch, or real-time tracking."
    )


# ==================================================
# FOOTER
# ==================================================

st.markdown("---")

st.caption(
    "RoadRescue AI | IIT Madras Road Safety Hackathon 2027"
)
