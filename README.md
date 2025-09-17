# School Bus Tracker — Architecture & Starter Code

A full-stack blueprint for a school‑bus tracking app with:

* **Python simulator**: emulates many buses moving along routes and posting GPS.
* **Java backend (Spring Boot)**: stores buses/students/stops, ingests telemetry, streams live locations to clients, computes distance to stop.
* **React apps**:

  * **Admin** (web) to manage students/buses/stops & associations.
  * **Parent** (mobile‑friendly PWA) to view their child’s bus on a map and see ETA/distance.

---

## 1) High‑Level Architecture

```mermaid
flowchart LR
  subgraph Sim[Python Bus Simulator]
    P1[Async Workers\nper bus]
  end
  subgraph BE[Spring Boot Backend]
    A[REST APIs]
    WS[SSE/WebSocket]
    SVC[Services]
    Q[Kafka/Redis Stream (optional)]
    DB[(PostgreSQL)]
    C[(Redis Cache)]
  end
  subgraph Admin[React Admin]
    AD[CRUD UI]
  end
  subgraph Parent[React PWA]
    PM[Map + Live Location\n+ Distance/ETA]
  end

  P1 -- POST /api/telemetry --> A
  A --> SVC --> DB
  SVC <--> C
  SVC -.push live.-> WS
  AD <--> A
  PM <--> A
  PM <== subscribe ==> WS
```

**Notes**

* Use **SSE** for simplicity (works well for PWAs) or **WebSocket** for richer signaling.
* **PostgreSQL** for relational data, **Redis** to cache latest bus locations & computed distances.
* Optional **Kafka/Redis Streams** layer if you expect very high update rates.

---

## 2) Data Model (PostgreSQL DDL)

```sql
CREATE TABLE school (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name TEXT NOT NULL
);

CREATE TABLE bus (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  school_id UUID NOT NULL REFERENCES school(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  plate TEXT,
  capacity INT,
  active BOOLEAN DEFAULT TRUE
);

CREATE TABLE stop (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  school_id UUID NOT NULL REFERENCES school(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  lat DOUBLE PRECISION NOT NULL,
  lon DOUBLE PRECISION NOT NULL
);

CREATE TABLE student (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  school_id UUID NOT NULL REFERENCES school(id) ON DELETE CASCADE,
  full_name TEXT NOT NULL,
  grade TEXT,
  guardian_phone TEXT
);

CREATE TABLE assignment (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  student_id UUID NOT NULL REFERENCES student(id) ON DELETE CASCADE,
  bus_id UUID NOT NULL REFERENCES bus(id) ON DELETE CASCADE,
  pickup_stop_id UUID NOT NULL REFERENCES stop(id),
  drop_stop_id UUID NOT NULL REFERENCES stop(id)
);

-- Telemetry (optional long-term store; latest location will also live in Redis)
CREATE TABLE bus_location (
  id BIGSERIAL PRIMARY KEY,
  bus_id UUID NOT NULL REFERENCES bus(id) ON DELETE CASCADE,
  lat DOUBLE PRECISION NOT NULL,
  lon DOUBLE PRECISION NOT NULL,
  speed_kmh DOUBLE PRECISION,
  ts TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX ON bus_location (bus_id, ts DESC);
```

---

## 3) API Design (Spring Boot)

### Auth

* **Admin**: JWT (username/password via school SSO or simple user store for demo).
* **Parent**: token obtained via minimal onboarding flow (student name + DOB/secret PIN). For demo, allow plain lookup by *student name* + *school*.

### REST Endpoints (sample)

```
POST   /api/auth/login                          -> {token}

POST   /api/schools                             -> create school (admin)
GET    /api/schools/:id                         -> fetch

POST   /api/buses                               -> create bus (admin)
GET    /api/buses?schoolId=...                  -> list (admin)
GET    /api/buses/:id                           -> details

POST   /api/stops                               -> create stop (admin)
GET    /api/stops?schoolId=...                  -> list

POST   /api/students                            -> create student (admin)
GET    /api/students?schoolId=...&q=...         -> search

POST   /api/assignments                         -> assign student->bus+stops (admin)
GET    /api/assignments/:studentId              -> get assignment

POST   /api/telemetry                           -> ingest {busId, lat, lon, speed, ts}
GET    /api/buses/:id/location                  -> latest location {lat, lon, ts}
GET    /api/students/:id/now                    -> {busId, latestLocation, pickupStop, distanceMeters, etaMinutes}

GET    /api/live/bus/:busId                     -> **SSE** stream of live location
GET    /api/live/student/:studentId             -> **SSE** stream for that student’s bus
```

### Event Payload (SSE message `data:`)

```json
{
  "busId": "...",
  "lat": 42.3601,
  "lon": -71.0589,
  "speedKmh": 28.5,
  "ts": "2025-09-11T23:00:00Z",
  "distanceMeters": 740,
  "etaMinutes": 3
}
```

---

## 4) Backend (Spring Boot 3 / Java 21) — Skeleton

**Gradle `build.gradle.kts`**

```kotlin
plugins {
  id("java")
  id("org.springframework.boot") version "3.3.4"
  id("io.spring.dependency-management") version "1.1.6"
}
java { toolchain { languageVersion.set(JavaLanguageVersion.of(21)) } }

dependencies {
  implementation("org.springframework.boot:spring-boot-starter-webflux")
  implementation("org.springframework.boot:spring-boot-starter-data-jpa")
  implementation("org.springframework.boot:spring-boot-starter-security")
  implementation("org.springframework.boot:spring-boot-starter-validation")
  implementation("org.springframework.boot:spring-boot-starter-actuator")
  implementation("org.springframework.boot:spring-boot-starter-data-redis")
  implementation("com.fasterxml.jackson.datatype:jackson-datatype-jsr310")
  runtimeOnly("org.postgresql:postgresql")
  testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

**Entities (excerpt)**

```java
@Entity class Bus { @Id UUID id; @ManyToOne School school; String name; String plate; Boolean active; Integer capacity; }
@Entity class Student { @Id UUID id; @ManyToOne School school; String fullName; String grade; String guardianPhone; }
@Entity class Stop { @Id UUID id; @ManyToOne School school; String name; double lat; double lon; }
@Entity class Assignment { @Id UUID id; @ManyToOne Student student; @ManyToOne Bus bus; @ManyToOne Stop pickupStop; @ManyToOne Stop dropStop; }
@Entity class BusLocation { @Id @GeneratedValue(strategy=GenerationType.IDENTITY) Long id; @ManyToOne Bus bus; double lat; double lon; Double speedKmh; Instant ts; }
```

**Location Cache Model (Redis)**

```java
public record BusLive(String busId, double lat, double lon, Double speedKmh, Instant ts) {}
```

**Service: Haversine & ETA**

```java
public final class Geo {
  static final double R = 6371000.0; // meters
  public static double distanceMeters(double lat1, double lon1, double lat2, double lon2) {
    double dLat = Math.toRadians(lat2 - lat1);
    double dLon = Math.toRadians(lon2 - lon1);
    double a = Math.sin(dLat/2)*Math.sin(dLat/2) +
               Math.cos(Math.toRadians(lat1))*Math.cos(Math.toRadians(lat2))*
               Math.sin(dLon/2)*Math.sin(dLon/2);
    double c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
    return R * c;
  }
  public static int etaMinutes(double distanceMeters, Double speedKmh) {
    if (speedKmh == null || speedKmh <= 1.0) return -1; // unknown/slow
    double mps = speedKmh / 3.6;
    return (int)Math.round(distanceMeters / mps / 60.0);
  }
}
```

**Controller: Telemetry Ingest**

```java
@RestController
@RequestMapping("/api/telemetry")
class TelemetryController {
  private final TelemetryService svc;
  TelemetryController(TelemetryService svc){this.svc=svc;}
  @PostMapping
  public Mono<Void> ingest(@RequestBody Mono<TelemetryDto> dto) {
    return dto.flatMap(svc::ingest).then();
  }
}
```

**Service: Telemetry**

```java
@Service
class TelemetryService {
  private final BusRepo busRepo; private final BusLocationRepo locRepo; private final RedisTemplate<String, BusLive> redis; private final Sinks.Many<LiveEvent> sink;
  TelemetryService(BusRepo b, BusLocationRepo l, RedisTemplate<String, BusLive> r){
    this.busRepo=b; this.locRepo=l; this.redis=r; this.sink = Sinks.many().multicast().onBackpressureBuffer();
  }
  Mono<Void> ingest(TelemetryDto t){
    return Mono.fromCallable(() -> {
      var bus = busRepo.findById(UUID.fromString(t.busId())).orElseThrow();
      var loc = new BusLocation(); loc.setBus(bus); loc.setLat(t.lat()); loc.setLon(t.lon()); loc.setSpeedKmh(t.speedKmh()); loc.setTs(Instant.ofEpochMilli(t.ts()));
      locRepo.save(loc);
      var live = new BusLive(t.busId(), t.lat(), t.lon(), t.speedKmh(), Instant.ofEpochMilli(t.ts()));
      redis.opsForValue().set("bus:"+t.busId(), live);
      sink.tryEmitNext(new LiveEvent(live));
      return (Void)null;
    }).subscribeOn(Schedulers.boundedElastic()).then();
  }
  Flux<ServerSentEvent<LiveDto>> streamBus(UUID busId){
    return sink.asFlux().filter(ev -> ev.busId().equals(busId.toString()))
      .map(ev -> ServerSentEvent.builder(toLiveDto(ev.live())).event("bus").build());
  }
}
```

**Controller: Live SSE**

```java
@RestController
@RequestMapping("/api/live")
class LiveController {
  private final TelemetryService svc; private final AssignmentRepo ar; private final StopRepo sr; private final RedisTemplate<String, BusLive> redis;
  LiveController(TelemetryService s, AssignmentRepo ar, StopRepo sr, RedisTemplate<String, BusLive> r){this.svc=s; this.ar=ar; this.sr=sr; this.redis=r;}

  @GetMapping(value="/bus/{busId}", produces=MediaType.TEXT_EVENT_STREAM_VALUE)
  Flux<ServerSentEvent<LiveDto>> bus(@PathVariable UUID busId){ return svc.streamBus(busId); }

  @GetMapping(value="/student/{studentId}", produces=MediaType.TEXT_EVENT_STREAM_VALUE)
  Flux<ServerSentEvent<LiveDto>> student(@PathVariable UUID studentId){
    var asg = ar.findByStudentId(studentId).orElseThrow();
    return svc.streamBus(asg.getBus().getId());
  }
}
```

**DTOs (examples)**

```java
public record TelemetryDto(String busId, double lat, double lon, Double speedKmh, long ts) {}
public record LiveDto(String busId, double lat, double lon, Double speedKmh, long ts, Double distanceMeters, Integer etaMinutes) {}
```

> **Production notes**: add authentication filters, rate limits for telemetry, and proper indices.

---

## 5) Python Bus Simulator (async)

Create many buses, each follows a path (polyline). Each worker posts JSON to the backend every 2–3 seconds.

```python
# simulator/main.py
import asyncio, aiohttp, random, time, math, uuid

BACKEND_URL = "http://localhost:8080/api/telemetry"
BUS_COUNT = 10

# Example demo route: simple circle around a center
def route_points(center=(42.3601, -71.0589), radius_km=3.0, points=200):
    lat0, lon0 = center
    r = radius_km / 111.32  # deg approx
    return [(
        lat0 + r*math.cos(2*math.pi*i/points),
        lon0 + r*math.sin(2*math.pi*i/points)
    ) for i in range(points)]

async def run_bus(session, bus_id:str, path):
    i = 0
    while True:
        lat, lon = path[i % len(path)]
        speed = 25 + random.random()*15  # km/h
        payload = {
            "busId": bus_id,
            "lat": lat,
            "lon": lon,
            "speedKmh": speed,
            "ts": int(time.time()*1000)
        }
        try:
            async with session.post(BACKEND_URL, json=payload, timeout=5) as resp:
                await resp.text()
        except Exception as e:
            print("telemetry error", e)
        await asyncio.sleep(2 + random.random())
        i += 1

async def main():
    paths = [route_points(center=(42.36+0.02*k, -71.05-0.02*k)) for k in range(BUS_COUNT)]
    bus_ids = [str(uuid.uuid4()) for _ in range(BUS_COUNT)]
    async with aiohttp.ClientSession() as session:
        await asyncio.gather(*[run_bus(session, b, p) for b,p in zip(bus_ids, paths)])

if __name__ == "__main__":
    asyncio.run(main())
```

Run: `python -m venv .venv && source .venv/bin/activate && pip install aiohttp && python simulator/main.py`

---

## 6) React — Parent PWA (Vite + React + Leaflet)

**Create app**

```bash
npm create vite@latest parent-app -- --template react
cd parent-app && npm i leaflet react-leaflet swr
```

**Map View Component**

```tsx
// src/BusMap.tsx
import { MapContainer, TileLayer, Marker, Popup } from 'react-leaflet';
import "leaflet/dist/leaflet.css";
import { useEffect, useRef, useState } from 'react';

type Live = { busId:string; lat:number; lon:number; speedKmh?:number; ts:number; distanceMeters?:number; etaMinutes?:number };

export default function BusMap({ studentId }:{studentId:string}){
  const [live,setLive] = useState<Live|null>(null);
  const esRef = useRef<EventSource|null>(null);

  useEffect(()=>{
    const es = new EventSource(`/api/live/student/${studentId}`);
    es.onmessage = (ev)=>{ setLive(JSON.parse(ev.data)); };
    es.onerror = ()=>{ es.close(); };
    esRef.current = es; return ()=> es.close();
  },[studentId]);

  if(!live){ return <div className="p-4">Connecting to live bus…</div>; }

  return (
    <div className="w-full h-[70vh]">
      <MapContainer center={[live.lat, live.lon]} zoom={14} style={{height:'100%', width:'100%'}}>
        <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>
        <Marker position={[live.lat, live.lon]}>
          <Popup>
            Bus {live.busId.slice(0,8)}<br/>
            Speed: {Math.round((live.speedKmh||0))} km/h
          </Popup>
        </Marker>
      </MapContainer>
      <div className="p-3 text-lg">
        {live.distanceMeters!=null ? (
          <span>🚌 is <b>{Math.round(live.distanceMeters)} m</b> away {live.etaMinutes && live.etaMinutes>0 ? `(~${live.etaMinutes} min)` : ''}</span>
        ) : <span>Calculating distance…</span>}
      </div>
    </div>
  );
}
```

**Student Lookup (minimal)**

```tsx
// src/App.tsx
import { useState } from 'react'
import BusMap from './BusMap'

export default function App(){
  const [studentId,setStudentId] = useState<string>('');
  const [submitted,setSubmitted] = useState<boolean>(false);
  return (
    <div className="p-4 max-w-md mx-auto">
      <h1 className="text-2xl font-bold mb-3">Track My Bus</h1>
      {!submitted ? (
        <form onSubmit={e=>{e.preventDefault(); setSubmitted(true);}}>
          <label className="block mb-2">Student ID or Name</label>
          <input className="border rounded p-2 w-full" value={studentId} onChange={e=>setStudentId(e.target.value)} placeholder="e.g., 8f12-... or Jane Doe"/>
          <button className="mt-3 px-4 py-2 bg-blue-600 text-white rounded">Find Bus</button>
        </form>
      ) : <BusMap studentId={studentId} />}
    </div>
  );
}
```

> **PWA polish**: add responsive layout, install prompt, offline shell, and a prominent **ETA** label pinned above the map.

---

## 7) React — Admin (CRUD + Map pickers)

Stack: React + React Router + simple component library (e.g., MUI) + React Hook Form. Key pages:

* **Buses**: list/create/edit.
* **Stops**: map picker to set lat/lon.
* **Students**: list/create/edit.
* **Assignments**: select student, bus, pickup/drop stops.

Each page calls the corresponding REST endpoints.

---

## 8) Distance & ETA on the Backend

* When a telemetry point arrives, fetch the student assignments for that bus (or compute on‑demand when a parent subscribes).
* Use Haversine to compute `distanceMeters` to the student’s **pickup stop** if morning, or **drop stop** if afternoon; pick mode via schedule or a query flag.
* Compute ETA from speed (fallback to historical average speed if current speed null/low). Cache per `busId:stopId` for a few seconds.

---

## 9) Docker Compose (DB + Redis)

```yaml
# docker-compose.yml
version: "3.8"
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: bus
      POSTGRES_USER: bus
      POSTGRES_DB: bus
    ports: ["5432:5432"]
  redis:
    image: redis:7
    ports: ["6379:6379"]
```

Back end: set `SPRING_DATASOURCE_URL=jdbc:postgresql://localhost:5432/bus` and `SPRING_DATA_REDIS_HOST=localhost`.

---

## 10) Security & Privacy (MVP → Prod)

* **MVP**: basic bearer tokens for admin and parent sessions.
* **Prod**: SSO for staff (OAuth2/OIDC), parent identity verification, TLS everywhere.
* **Privacy**: store the minimum necessary PII, encrypt at rest, purge old telemetry.
* **Abuse**: throttle telemetry endpoints, validate GPS deltas/speeds, device attestation for real trackers.

---

## 11) Testing Plan

* **Unit**: Geo math, DTO validation, services.
* **Integration**: Telemetry ingest -> DB/Redis -> SSE emission.
* **E2E**: Cypress for parents’ PWA, Playwright for admin CRUD.
* **Load**: Locust/Gatling to simulate thousands of buses/parents.

---

## 12) Next Steps

1. Bring up Postgres & Redis with Docker.
2. Scaffold Spring Boot project and wire entities/repos/controllers.
3. Run the Python simulator; confirm telemetry ingestion.
4. Launch Parent PWA and subscribe to `/api/live/student/:id`.
5. Add Admin CRUD pages; add JWT auth.
6. Polish UI for clean, readable mobile experience.

---

### Nice‑to‑Have Enhancements

* Geofencing ("Bus is within 200 m of your stop") + push notifications.
* Historical playback and route heatmaps.
* Multi‑kid toggle and favorite stops.
* Driver app with check‑in/out.
* Route scheduling + automatic mode switching (pickup vs drop).
