from dataclasses import dataclass


@dataclass(frozen=True)
class AirportReference:
    code: str
    name: str
    timezone: str


FAA_LOCATION_IDENTIFIER_SOURCE = (
    "https://www.faa.gov/air_traffic/flight_info/aeronav/aero_data/Loc_ID_Search/"
)

STATIC_AIRPORTS = (
    AirportReference("MCI", "Kansas City International Airport", "America/Chicago"),
    AirportReference("MDW", "Chicago Midway International Airport", "America/Chicago"),
    AirportReference("STL", "St. Louis Lambert International Airport", "America/Chicago"),
    AirportReference("DEN", "Denver International Airport", "America/Denver"),
    AirportReference("DAL", "Dallas Love Field", "America/Chicago"),
    AirportReference("HOU", "William P. Hobby Airport", "America/Chicago"),
    AirportReference("BWI", "Baltimore/Washington International Airport", "America/New_York"),
    AirportReference("LAS", "Harry Reid International Airport", "America/Los_Angeles"),
    AirportReference("PHX", "Phoenix Sky Harbor International Airport", "America/Phoenix"),
    AirportReference("LAX", "Los Angeles International Airport", "America/Los_Angeles"),
    AirportReference("ATL", "Hartsfield-Jackson Atlanta International Airport", "America/New_York"),
    AirportReference("AUS", "Austin-Bergstrom International Airport", "America/Chicago"),
    AirportReference("BNA", "Nashville International Airport", "America/Chicago"),
    AirportReference("CUN", "Cancun International Airport", "America/Cancun"),
    AirportReference("LGA", "LaGuardia Airport", "America/New_York"),
    AirportReference("MCO", "Orlando International Airport", "America/New_York"),
    AirportReference("MSY", "Louis Armstrong New Orleans International Airport", "America/Chicago"),
    AirportReference("SAN", "San Diego International Airport", "America/Los_Angeles"),
    AirportReference("TPA", "Tampa International Airport", "America/New_York"),
)

AIRPORTS_BY_CODE = {airport.code: airport for airport in STATIC_AIRPORTS}
