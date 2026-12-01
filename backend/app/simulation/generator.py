from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from random import Random


TARGETS = {
    "airports": 10,
    "aircraft": 40,
    "flights_per_day": 150,
    "pilots": 120,
    "flight_attendants": 240,
    "itineraries_per_day": 20_000,
    "hotels": 10,
    "transport_providers": 5,
    "historical_days": 30,
}


@dataclass(frozen=True)
class GeneratedNetwork:
    seed: int
    generator_version: str
    airports: tuple[str, ...]
    aircraft: tuple[str, ...]
    flights: tuple[dict, ...]
    crew: tuple[dict, ...]
    resources: tuple[dict, ...]
    itinerary_count: int

    def passenger_groups(self):
        for index in range(self.itinerary_count):
            flight = self.flights[index % len(self.flights)]
            yield {
                "id": f"PG{index:07d}",
                "flight_id": flight["id"],
                "itinerary_id": f"IT{index:07d}",
                "passenger_count": 1,
                "connecting_count": 1 if index % 5 == 0 else 0,
            }


def generate_network(seed: int = 20261130, days: int = TARGETS["historical_days"]) -> GeneratedNetwork:
    rng = Random(seed)
    airports = ("MCI", "MDW", "STL", "DEN", "DAL", "HOU", "BWI", "LAS", "PHX", "LAX")
    aircraft = tuple(f"A{index:03d}" for index in range(1, TARGETS["aircraft"] + 1))
    flights: list[dict] = []
    start = date(2026, 10, 1)
    for day_index in range(days):
        current_date = start + timedelta(days=day_index)
        for flight_index in range(TARGETS["flights_per_day"]):
            origin_index = flight_index % len(airports)
            destination_index = (origin_index + 1 + (flight_index % (len(airports) - 1))) % len(airports)
            departure = datetime.combine(
                current_date,
                time(hour=5 + (flight_index % 16), minute=(flight_index * 4) % 60),
                tzinfo=timezone.utc,
            )
            flights.append(
                {
                    "id": f"F{day_index:02d}{flight_index:03d}",
                    "origin": airports[origin_index],
                    "destination": airports[destination_index],
                    "aircraft_id": aircraft[flight_index % len(aircraft)],
                    "departure_at": departure,
                    "arrival_at": departure + timedelta(minutes=90 + rng.randrange(61)),
                }
            )
    crew = tuple(
        {
            "id": f"P{index:03d}",
            "role": "pilot",
            "base_airport": airports[index % len(airports)],
            "duty_hours_remaining": 8.0,
        }
        for index in range(TARGETS["pilots"])
    ) + tuple(
        {
            "id": f"FA{index:03d}",
            "role": "flight_attendant",
            "base_airport": airports[index % len(airports)],
            "duty_hours_remaining": 10.0,
        }
        for index in range(TARGETS["flight_attendants"])
    )
    resources = tuple(
        {
            "id": f"H{index:02d}",
            "resource_type": "hotel",
            "name": f"MCI Partner Hotel {index + 1}",
            "location": "MCI",
            "capacity": 200,
            "available": 200,
        }
        for index in range(TARGETS["hotels"])
    ) + tuple(
        {
            "id": f"T{index:02d}",
            "resource_type": "transport",
            "name": f"MCI Transport Provider {index + 1}",
            "location": "MCI",
            "capacity": 10,
            "available": 10,
        }
        for index in range(TARGETS["transport_providers"])
    )
    return GeneratedNetwork(
        seed,
        "phase1-v1",
        airports,
        aircraft,
        tuple(flights),
        crew,
        resources,
        TARGETS["itineraries_per_day"] * days,
    )
