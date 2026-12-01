# Phase 1 Operational Data Implementation Record

## Scope

Phase 1 establishes the operational data foundation only. It implements
canonical SQLite models, isolated Live/Test engines, read-only workbook
staging, provenance metadata, deterministic target-scale generation, and
baseline seed/reset boundaries. NOAA/BTS ingestion, monitoring, recovery
services, rules/scoring, agents, and frontend work remain deferred.

## Dependency resolution

The verified Phase 0 OpenAI pins were preserved:

```text
openai==2.44.0
openai-agents==0.6.9
```

Compatible Phase 1 packages were added without introducing a direct Pydantic
pin:

```text
SQLAlchemy==2.0.36
alembic==1.14.0
pandas==2.2.3
openpyxl==3.1.5
Faker==35.2.0
```

The environment uses Python 3.12 and `pip check` reports no broken
requirements.

## Data foundation

Implemented modules cover:

- SQLite engines with per-connection foreign-key enforcement.
- Immutable Live/Test environment context.
- Source registry, import batches, raw workbook rows, and state snapshots.
- Canonical airports, aircraft, flights, crew, passenger groups, and recovery
  resources.
- Canonical operational-mode, itinerary, weather, event, analysis, candidate
  plan, rule evaluation, recommendation, decision, execution-task, and audit
  boundaries with foreign-key relationships.
- Alembic configuration and the initial operational-foundation revision.
- Read-only workbook inspection and staging with SHA-256 source hashes.
- Validated promotion of MCI workbook aircraft, flight, passenger, and airport
  rows into canonical tables. Original staged rows remain available, including
  duplicate or quarantined records.
- MVP generated flight-crew assignments link every flight to two pilots and
  three flight attendants with unique crew membership per flight.
- MVP generated itineraries link each passenger group to one persisted segment
  and flight. This preserves the canonical relationship boundary without
  introducing recovery or multi-leg planning logic.
- `PhX` -> `PHX` normalization with original-value preservation.
- Ambiguous `MDM` and `BOX` values reserved for quarantine.
- Static public FAA airport-reference metadata for the MCI-centered network and
  workbook destinations, with source provenance. NOAA/BTS ingestion remains
  deferred to Phase 2.
- Deterministic MCI-centered generation with explicit provenance classes.
- Test-only reset boundary and separate Live/Test database files. Test reset
  removes operational state while retaining audit-event history.

The staged source row remains available even when a row is later rejected or
quarantined. Invalid rows are not inserted into canonical tables.

## Target generation

The generator preserves the approved targets:

- 10 airports
- 40 aircraft
- 150 flights per day
- 120 pilots
- 240 flight attendants
- 20,000 passenger itineraries per day
- 10 hotels
- 5 transport providers
- 30 historical days

Generated records are labeled `synthetic_generated`; workbook records are
`synthetic_imported`. Neither class represents real Southwest operations.

## Validation evidence

- `pip check`: `No broken requirements found.`
- Backend test suite: 7 tests passed.
- Backend Python compilation: passed.
- Read-only MCI workbook staging: 257 non-empty source rows staged in a
  temporary Test database.
- Canonical MCI workbook promotion: validated rows persisted and ambiguous
  rows quarantined while raw staging remained intact.
- Full 30-day temporary SQLite persistence: 10 airports, 40 aircraft, 4,500
  flights, 360 crew members, 600,000 passenger groups, 15 recovery resources,
  22,500 crew assignments, 600,000 itineraries, 600,000 itinerary segments,
  and one passed baseline snapshot. SQLite foreign-key check returned zero
  errors and no flight capacity violations were found.
- Test reset validation: mutated Test state was discarded and regenerated from
  the saved seed/baseline parameters. Restored counts matched the original
  baseline, the Live baseline remained available, and the reset boundary
  retains audit-event rows.
- Live/Test isolation seed test: passed.
- Same-seed generation reproducibility test: passed.
- Schema creation for both environments: passed.
- No OpenAI API requests were made.
- No NOAA, BTS, FAA SWIM, or OpenSky calls were made.

## Known limitations

- The initial migration uses SQLAlchemy metadata creation as the migration
  operation; later phases should evolve it into reviewed incremental revisions.
- Workbook promotion currently covers the MCI aircraft, passenger-recovery,
  and flight mappings; later capacity, reserve-crew, hotel, and transportation
  sheets remain staged for a later data-quality iteration.
- Static airport data is a reviewed embedded reference sourced to the FAA
  Location Identifier Search documentation; it is not a live FAA download.
- The generated baseline validates structural targets and relationships, not
  certified airline legality or real operational performance.
- Multi-leg itinerary optimization, legality-aware crew scheduling, and
  recovery-service assignment remain deferred. Phase 1 now provides the
  linked MVP records and validation boundaries required by the data foundation.
- No production scheduler, monitoring loop, recovery workflow, or model call
  exists in Phase 1.
