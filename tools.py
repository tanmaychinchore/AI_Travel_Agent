"""
tools.py — LangChain Tool definitions for the Agentic AI Travel Planner.

Provides three tools:
  1. search_places  — geocode/search places via Nominatim
  2. get_weather    — fetch 5-day weather forecast via OpenWeatherMap
  3. estimate_budget — compute an itemised INR budget for Indian destinations
"""

import os
import requests
from dotenv import load_dotenv
from langchain.tools import Tool

load_dotenv()

OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")

# ---------------------------------------------------------------------------
# Tool 1 — Search Places (Nominatim)
# ---------------------------------------------------------------------------

def search_places(query: str) -> str:
    """Search for places using the Nominatim geocoding API.

    Args:
        query: A place name or search string (e.g. "Goa beaches").

    Returns:
        A formatted string listing up to 5 matching places with coordinates,
        or an error/fallback message.
    """
    try:
        url = "https://nominatim.openstreetmap.org/search"
        params = {
            "q": query,
            "format": "json",
            "limit": 5,
            "addressdetails": 1,
        }
        headers = {
            "User-Agent": "AgenticTravelPlanner/1.0 (student-project)"
        }
        response = requests.get(url, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()

        if not data:
            return f"No places found for '{query}'. Try a different or more specific search term."

        results = []
        for place in data:
            name = place.get("display_name", "Unknown")
            lat = place.get("lat", "N/A")
            lon = place.get("lon", "N/A")
            place_type = place.get("type", "N/A")
            results.append(
                f"📍 {name}\n   Type: {place_type} | Coordinates: ({lat}, {lon})"
            )

        return f"Found {len(results)} result(s) for '{query}':\n\n" + "\n\n".join(results)

    except requests.exceptions.Timeout:
        return f"⏱️ Search timed out for '{query}'. The Nominatim service may be busy — please try again."
    except requests.exceptions.RequestException as e:
        return f"❌ Error searching for '{query}': {str(e)}. Please try again later."
    except Exception as e:
        return f"❌ Unexpected error while searching for '{query}': {str(e)}"


search_places_tool = Tool(
    name="search_places",
    func=search_places,
    description=(
        "Search for places, attractions, and destinations using the Nominatim geocoding API. "
        "Input should be a place name or search query (e.g. 'Goa beaches', 'Taj Mahal', 'Kerala backwaters'). "
        "Returns a list of matching places with coordinates."
    ),
)


# ---------------------------------------------------------------------------
# Tool 2 — Get Weather (OpenWeatherMap)
# ---------------------------------------------------------------------------

# Fallback weather data for major Indian destinations (when API key is missing)
FALLBACK_WEATHER = {
    "goa": "Goa (typical): 25–33 °C, humid & sunny. Dec–Feb is dry season; Jun–Sep is monsoon.",
    "kerala": "Kerala (typical): 23–32 °C, tropical. Oct–Feb is best; Jun–Aug heavy monsoon.",
    "rajasthan": "Rajasthan (typical): 10–42 °C (varies by season). Oct–Mar pleasant; Apr–Jun extreme heat.",
    "himachal": "Himachal Pradesh (typical): 0–25 °C. Mar–Jun pleasant; Dec–Feb snowfall in higher areas.",
    "delhi": "Delhi (typical): 5–45 °C. Oct–Mar is best; summers are extreme; Jul–Aug monsoon rains.",
    "mumbai": "Mumbai (typical): 20–35 °C, humid. Nov–Feb is comfortable; Jun–Sep heavy monsoon.",
    "manali": "Manali (typical): -5–25 °C. Mar–Jun pleasant; Dec–Feb heavy snow; great for winter sports.",
    "jaipur": "Jaipur (typical): 8–42 °C. Oct–Mar pleasant for sightseeing; avoid Apr–Jun heat.",
    "udaipur": "Udaipur (typical): 10–40 °C. Sep–Mar is ideal; monsoon (Jul–Aug) brings lush greenery.",
    "darjeeling": "Darjeeling (typical): 5–20 °C. Mar–May and Oct–Nov are best; Jun–Sep rainy.",
}


def get_weather(city_and_dates: str) -> str:
    """Get weather forecast for a city and date range.

    Args:
        city_and_dates: A string in the format "CityName, YYYY-MM-DD to YYYY-MM-DD".

    Returns:
        A formatted weather summary string, or fallback data if the API key
        is not configured.
    """
    try:
        # Parse input
        parts = city_and_dates.split(",", 1)
        city = parts[0].strip()
        date_range = parts[1].strip() if len(parts) > 1 else "upcoming days"

        # If no API key, return fallback
        if not OPENWEATHER_API_KEY or OPENWEATHER_API_KEY == "placeholder":
            city_lower = city.lower()
            for key, weather in FALLBACK_WEATHER.items():
                if key in city_lower or city_lower in key:
                    return f"⚠️ Using typical weather data (no API key configured).\n\n{weather}"
            return (
                f"⚠️ No API key configured and no fallback data for '{city}'.\n"
                f"General India tip: Check weather closer to your travel dates at weather.com."
            )

        # Step 1: Geocode the city
        geo_url = "http://api.openweathermap.org/geo/1.0/direct"
        geo_params = {"q": city, "limit": 1, "appid": OPENWEATHER_API_KEY}
        geo_response = requests.get(geo_url, params=geo_params, timeout=10)
        geo_response.raise_for_status()
        geo_data = geo_response.json()

        if not geo_data:
            return f"Could not find location '{city}'. Please check the city name."

        lat = geo_data[0]["lat"]
        lon = geo_data[0]["lon"]
        resolved_name = geo_data[0].get("name", city)

        # Step 2: Get 5-day forecast
        forecast_url = "https://api.openweathermap.org/data/2.5/forecast"
        forecast_params = {
            "lat": lat,
            "lon": lon,
            "appid": OPENWEATHER_API_KEY,
            "units": "metric",
        }
        forecast_response = requests.get(forecast_url, params=forecast_params, timeout=10)
        forecast_response.raise_for_status()
        forecast_data = forecast_response.json()

        # Summarise forecast
        forecasts = forecast_data.get("list", [])
        if not forecasts:
            return f"No forecast data available for {resolved_name}."

        daily_summary = {}
        for entry in forecasts:
            date = entry["dt_txt"].split(" ")[0]
            temp = entry["main"]["temp"]
            condition = entry["weather"][0]["description"]
            if date not in daily_summary:
                daily_summary[date] = {"temps": [], "conditions": []}
            daily_summary[date]["temps"].append(temp)
            daily_summary[date]["conditions"].append(condition)

        result_lines = [f"🌤️ Weather forecast for {resolved_name} ({date_range}):\n"]
        for date, info in list(daily_summary.items())[:5]:
            avg_temp = sum(info["temps"]) / len(info["temps"])
            min_temp = min(info["temps"])
            max_temp = max(info["temps"])
            # Pick most common condition
            condition = max(set(info["conditions"]), key=info["conditions"].count)
            result_lines.append(
                f"  📅 {date}: {min_temp:.0f}–{max_temp:.0f} °C (avg {avg_temp:.0f} °C), {condition}"
            )

        return "\n".join(result_lines)

    except requests.exceptions.Timeout:
        return f"⏱️ Weather API timed out for '{city_and_dates}'. Please try again."
    except requests.exceptions.RequestException as e:
        return f"❌ Error fetching weather: {str(e)}"
    except Exception as e:
        return f"❌ Unexpected error getting weather: {str(e)}"


get_weather_tool = Tool(
    name="get_weather",
    func=get_weather,
    description=(
        "Get weather forecast for a city and date range. "
        "Input format: 'CityName, YYYY-MM-DD to YYYY-MM-DD' "
        "(e.g. 'Goa, 2024-12-20 to 2024-12-25'). "
        "Returns temperature and weather condition summary."
    ),
)


# ---------------------------------------------------------------------------
# Tool 3 — Estimate Budget
# ---------------------------------------------------------------------------

# Per-night costs in INR: {hotel, food_per_day, transport_per_day, activities_per_day}
BUDGET_DATA = {
    "goa": {
        "budget":  {"hotel": 800,  "food": 500,  "transport": 300,  "activities": 400},
        "mid":     {"hotel": 2500, "food": 1000, "transport": 600,  "activities": 800},
        "luxury":  {"hotel": 7000, "food": 2500, "transport": 1500, "activities": 2000},
    },
    "kerala": {
        "budget":  {"hotel": 900,  "food": 500,  "transport": 400,  "activities": 500},
        "mid":     {"hotel": 3000, "food": 1200, "transport": 800,  "activities": 1000},
        "luxury":  {"hotel": 8000, "food": 3000, "transport": 2000, "activities": 2500},
    },
    "rajasthan": {
        "budget":  {"hotel": 700,  "food": 400,  "transport": 350,  "activities": 400},
        "mid":     {"hotel": 2200, "food": 900,  "transport": 700,  "activities": 800},
        "luxury":  {"hotel": 6500, "food": 2000, "transport": 1500, "activities": 1800},
    },
    "himachal": {
        "budget":  {"hotel": 800,  "food": 450,  "transport": 400,  "activities": 350},
        "mid":     {"hotel": 2500, "food": 1000, "transport": 800,  "activities": 700},
        "luxury":  {"hotel": 7000, "food": 2200, "transport": 1800, "activities": 1500},
    },
    "delhi": {
        "budget":  {"hotel": 1000, "food": 500,  "transport": 300,  "activities": 400},
        "mid":     {"hotel": 3000, "food": 1200, "transport": 600,  "activities": 900},
        "luxury":  {"hotel": 8000, "food": 2500, "transport": 1500, "activities": 2000},
    },
    "mumbai": {
        "budget":  {"hotel": 1200, "food": 600,  "transport": 400,  "activities": 500},
        "mid":     {"hotel": 3500, "food": 1300, "transport": 800,  "activities": 1000},
        "luxury":  {"hotel": 9000, "food": 3000, "transport": 2000, "activities": 2500},
    },
    "default": {
        "budget":  {"hotel": 900,  "food": 500,  "transport": 400,  "activities": 400},
        "mid":     {"hotel": 2800, "food": 1100, "transport": 700,  "activities": 800},
        "luxury":  {"hotel": 7500, "food": 2500, "transport": 1500, "activities": 2000},
    },
}

FLIGHT_ESTIMATE = 5000  # Fixed flight/long-distance travel estimate in INR


def estimate_budget(query: str) -> str:
    """Estimate travel budget for an Indian destination.

    Args:
        query: A string in the format "destination, N nights, budget_type"
               where budget_type is one of: budget, mid, luxury.

    Returns:
        An itemised INR breakdown with total cost.
    """
    try:
        parts = [p.strip().lower() for p in query.split(",")]
        if len(parts) < 3:
            return (
                "❌ Invalid input format. Please use: 'destination, N nights, budget_type'\n"
                "Example: 'Goa, 5 nights, budget'"
            )

        destination = parts[0]
        nights_str = parts[1].replace("nights", "").replace("night", "").strip()
        budget_type = parts[2].strip()

        try:
            nights = int(nights_str)
        except ValueError:
            return f"❌ Could not parse number of nights from '{parts[1]}'. Use a number like '5 nights'."

        if budget_type not in ("budget", "mid", "luxury"):
            return f"❌ Invalid budget type '{budget_type}'. Choose from: budget, mid, luxury."

        # Look up cost data
        dest_key = None
        for key in BUDGET_DATA:
            if key in destination or destination in key:
                dest_key = key
                break
        if dest_key is None or dest_key == "default":
            dest_key = "default"

        costs = BUDGET_DATA[dest_key][budget_type]

        accommodation = costs["hotel"] * nights
        food = costs["food"] * nights
        transport = costs["transport"] * nights
        activities = costs["activities"] * nights
        flights = FLIGHT_ESTIMATE
        total = accommodation + food + transport + activities + flights

        label = destination.title()
        tier = budget_type.upper()

        return (
            f"💰 Budget Estimate for {label} — {nights} night(s), {tier} tier:\n\n"
            f"  🏨 Accommodation : ₹{accommodation:,}\n"
            f"  🍽️  Food & Dining  : ₹{food:,}\n"
            f"  🚗 Local Transport: ₹{transport:,}\n"
            f"  🎯 Activities     : ₹{activities:,}\n"
            f"  ✈️  Flights (est.) : ₹{flights:,}\n"
            f"  {'─' * 34}\n"
            f"  🧾 TOTAL          : ₹{total:,}\n\n"
            f"  ℹ️  Rates are per-person estimates for the {tier.lower()} tier"
            f" in {label}."
        )

    except Exception as e:
        return f"❌ Error estimating budget: {str(e)}"


estimate_budget_tool = Tool(
    name="estimate_budget",
    func=estimate_budget,
    description=(
        "Estimate travel budget for Indian destinations. "
        "Input format: 'destination, N nights, budget_type' "
        "where budget_type is one of: budget, mid, luxury. "
        "Example: 'Goa, 5 nights, budget'. "
        "Returns an itemised INR cost breakdown with total."
    ),
)


# ---------------------------------------------------------------------------
# Export all tools
# ---------------------------------------------------------------------------

ALL_TOOLS = [search_places_tool, get_weather_tool, estimate_budget_tool]
