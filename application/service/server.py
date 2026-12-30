#!/usr/bin/env python3
"""NFSU2 Engineering Local — local telemetry receiver and SQLite store.
Uses only Python's standard library. Binds to loopback only.
"""
from __future__ import annotations
import json, sqlite3, time, math, hashlib, shutil, logging, os, sys, webbrowser, re
from pathlib import Path
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from auth import AuthManager, extension_origin
from analysis_engine import summarize_interactions, segment_interaction_windows
from prediction_engine import predict_effects, summarize_observed_behavior, summarize_episode_qualification, classify_scope_identity
from response_model import summarize_response_profiles

APP_NAME = "NFSU2 Engineering Local"
APP_ROOT = Path(__file__).resolve().parents[1]
APP_VERSION = (APP_ROOT / "VERSION.txt").read_text(encoding="utf-8").strip()
HOST, PORT = "127.0.0.1", 8765
ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "NFSU2Engineering"
DB_PATH = DATA_DIR / "engineering.sqlite3"
BACKUP_DIR = DATA_DIR / "backups"
STATIC_DIR = ROOT / "dashboard"
EXTENSION_ORIGIN = extension_origin(APP_ROOT / "extension" / "manifest.json")
AUTH = AuthManager(DATA_DIR / "bridge-token.dpapi")
SAMPLE_RATE_SECONDS = 0.10
SESSION_GAP_SECONDS = 20.0
EPISODE_GAP_SECONDS = 0.45

DATA_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(filename=DATA_DIR / "service.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS vehicles(
 id INTEGER PRIMARY KEY, vehicle_key TEXT UNIQUE NOT NULL, model TEXT NOT NULL,
 display_name TEXT, drivetrain TEXT, mass REAL, power REAL, first_seen REAL NOT NULL, last_seen REAL NOT NULL);
CREATE TABLE IF NOT EXISTS configs(
 id INTEGER PRIMARY KEY, config_hash TEXT UNIQUE NOT NULL, vehicle_id INTEGER NOT NULL REFERENCES vehicles(id),
 profile TEXT NOT NULL, sliders_json TEXT NOT NULL, dyno_custom INTEGER, info_json TEXT NOT NULL DEFAULT '{}', build_hash TEXT NOT NULL DEFAULT 'legacy-unknown', stance_json TEXT NOT NULL DEFAULT '{}', created_at REAL NOT NULL,
 first_seen REAL NOT NULL, last_seen REAL NOT NULL);
CREATE INDEX IF NOT EXISTS idx_configs_vehicle_profile ON configs(vehicle_id, profile);
CREATE TABLE IF NOT EXISTS sessions(
 id INTEGER PRIMARY KEY, started_at REAL NOT NULL, ended_at REAL, vehicle_id INTEGER NOT NULL REFERENCES vehicles(id),
 start_config_id INTEGER REFERENCES configs(id), last_seen REAL NOT NULL, sample_count INTEGER NOT NULL DEFAULT 0,
 map TEXT, track INTEGER, area TEXT, camera TEXT, race_kind TEXT, status TEXT NOT NULL DEFAULT 'active');
CREATE INDEX IF NOT EXISTS idx_sessions_started ON sessions(started_at DESC);
CREATE TABLE IF NOT EXISTS samples(
 id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES sessions(id), config_id INTEGER NOT NULL REFERENCES configs(id),
 received_at REAL NOT NULL, game_time REAL, frame INTEGER, activity TEXT, input_mode TEXT,
 speed_kmh REAL, rpm REAL, gear INTEGER, throttle REAL, brake REAL, handbrake REAL, clutch REAL,
 steer REAL, steer_angle_deg REAL, slip_angle_deg REAL, yaw_rate_dps REAL, pitch_rate_dps REAL, roll_rate_dps REAL,
 lat_g REAL, lon_g REAL, front_slip_lat REAL, rear_slip_lat REAL, front_slip_long REAL, rear_slip_long REAL,
 front_grip REAL, rear_grip REAL, front_susp REAL, rear_susp REAL, ground_count INTEGER,
 surface TEXT, wheel_surface_json TEXT NOT NULL DEFAULT '[]', wheel_ground_json TEXT NOT NULL DEFAULT '[]', airborne INTEGER NOT NULL DEFAULT 0, wet REAL, rain REAL, cover REAL, map TEXT, track INTEGER, area TEXT, camera TEXT,
 race_kind TEXT, drift_handling TEXT, input_device TEXT, episode_id INTEGER,
 quality_eligible INTEGER NOT NULL DEFAULT 0, quality_reason TEXT NOT NULL DEFAULT 'legacy-no-quality-filter',
 spatial_json TEXT NOT NULL DEFAULT '{}', spatial_keys_json TEXT NOT NULL DEFAULT '[]');
CREATE INDEX IF NOT EXISTS idx_samples_session ON samples(session_id, received_at);
CREATE INDEX IF NOT EXISTS idx_samples_config ON samples(config_id, received_at);
CREATE TABLE IF NOT EXISTS episodes(
 id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES sessions(id), config_id INTEGER NOT NULL REFERENCES configs(id),
 activity TEXT NOT NULL, input_mode TEXT NOT NULL, started_at REAL NOT NULL, ended_at REAL NOT NULL,
 sample_count INTEGER NOT NULL DEFAULT 0, duration_s REAL NOT NULL DEFAULT 0,
 speed_sum REAL NOT NULL DEFAULT 0, speed_min REAL, speed_max REAL,
 yaw_abs_sum REAL NOT NULL DEFAULT 0, slip_abs_sum REAL NOT NULL DEFAULT 0, lat_g_abs_sum REAL NOT NULL DEFAULT 0,
 front_slip_sum REAL NOT NULL DEFAULT 0, rear_slip_sum REAL NOT NULL DEFAULT 0,
 wet REAL, rain REAL, map TEXT, track INTEGER, surface TEXT, area TEXT, camera TEXT, race_kind TEXT, input_device TEXT);
CREATE INDEX IF NOT EXISTS idx_episodes_config ON episodes(config_id, activity, started_at DESC);
CREATE TABLE IF NOT EXISTS config_changes(
 id INTEGER PRIMARY KEY, vehicle_id INTEGER NOT NULL REFERENCES vehicles(id), session_id INTEGER REFERENCES sessions(id),
 old_config_id INTEGER REFERENCES configs(id), new_config_id INTEGER NOT NULL REFERENCES configs(id),
 changed_at REAL NOT NULL, changed_keys_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS routes(
 id INTEGER PRIMARY KEY, track_id TEXT NOT NULL, track_name TEXT, reverse INTEGER, closed INTEGER,
 length_m REAL, sector_fracs_json TEXT, points_json TEXT, first_seen REAL NOT NULL, last_seen REAL NOT NULL,
 UNIQUE(track_id, reverse));
CREATE INDEX IF NOT EXISTS idx_routes_track ON routes(track_id);
CREATE TABLE IF NOT EXISTS drive_runs(
 id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL REFERENCES sessions(id),
 vehicle_id INTEGER NOT NULL REFERENCES vehicles(id), start_config_id INTEGER NOT NULL REFERENCES configs(id),
 map TEXT, track INTEGER, area TEXT, surface TEXT, race_kind TEXT,
 started_at REAL NOT NULL, ended_at REAL, duration_s REAL NOT NULL DEFAULT 0,
 sample_count INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'recording',
 close_reason TEXT);
CREATE INDEX IF NOT EXISTS idx_drive_runs_started ON drive_runs(started_at DESC);
CREATE TABLE IF NOT EXISTS drive_samples(
 id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES drive_runs(id) ON DELETE CASCADE,
 sample_id INTEGER NOT NULL REFERENCES samples(id) ON DELETE CASCADE,
 config_id INTEGER NOT NULL REFERENCES configs(id), recorded_at REAL NOT NULL, game_time REAL,
 speed_kmh REAL, steer_angle_deg REAL, slip_angle_deg REAL, yaw_rate_dps REAL,
 lat_g REAL, quality_eligible INTEGER NOT NULL, quality_reason TEXT, impact INTEGER NOT NULL DEFAULT 0,
 spatial_json TEXT NOT NULL DEFAULT '{}', spatial_keys_json TEXT NOT NULL DEFAULT '[]', feed_probe_json TEXT NOT NULL DEFAULT '[]');
CREATE INDEX IF NOT EXISTS idx_drive_samples_run ON drive_samples(run_id, recorded_at);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tuning_baseline_history(
 id INTEGER PRIMARY KEY,
 vehicle_key TEXT NOT NULL,
 build_hash TEXT NOT NULL,
 profile TEXT NOT NULL,
 sliders_json TEXT NOT NULL,
 stance_json TEXT NOT NULL DEFAULT '{}',
 source_config_id INTEGER,
 captured_at REAL NOT NULL,
 archived_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS tuning_baselines(
 id INTEGER PRIMARY KEY,
 vehicle_key TEXT NOT NULL,
 build_hash TEXT NOT NULL,
 profile TEXT NOT NULL,
 sliders_json TEXT NOT NULL,
 stance_json TEXT NOT NULL DEFAULT '{}',
 source_config_id INTEGER REFERENCES configs(id),
 captured_at REAL NOT NULL,
 UNIQUE(vehicle_key,build_hash,profile));
CREATE TABLE IF NOT EXISTS live_car_info(
 id INTEGER PRIMARY KEY CHECK(id=1), vehicle_key TEXT NOT NULL,
 config_id INTEGER NOT NULL REFERENCES configs(id), received_at REAL NOT NULL,
 info_json TEXT NOT NULL);
"""

class Store:
    def __init__(self):
        self.db = sqlite3.connect(DB_PATH, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.execute("""CREATE TABLE IF NOT EXISTS maps_cache(
            id INTEGER PRIMARY KEY CHECK(id=1), signature TEXT NOT NULL,
            data_json TEXT NOT NULL, updated_at REAL NOT NULL)""")
        self._migrate_schema()
        self.db.commit()
        self.active = {}  # vehicle_key -> {session_id, config_id, episode_id, last_at}
        self.last_backup_day = ""
        self._close_stale()

    def _migrate_schema(self):
        # Additive-only migrations: preserve all existing sessions, samples and configs.
        migrations = {
            "configs": {"info_json": "TEXT NOT NULL DEFAULT '{}'", "build_hash": "TEXT NOT NULL DEFAULT 'legacy-unknown'", "stance_json": "TEXT NOT NULL DEFAULT '{}'"},
            "samples": {"quality_eligible": "INTEGER NOT NULL DEFAULT 0", "quality_reason": "TEXT NOT NULL DEFAULT 'legacy-no-quality-filter'", "spatial_json": "TEXT NOT NULL DEFAULT '{}'", "spatial_keys_json": "TEXT NOT NULL DEFAULT '[]'", "wheel_surface_json": "TEXT NOT NULL DEFAULT '[]'", "wheel_ground_json": "TEXT NOT NULL DEFAULT '[]'", "airborne": "INTEGER NOT NULL DEFAULT 0"},
            "episodes": {"area": "TEXT", "camera": "TEXT", "race_kind": "TEXT", "input_device": "TEXT"},
            "drive_samples": {"feed_probe_json": "TEXT NOT NULL DEFAULT '[]'", "impact": "INTEGER NOT NULL DEFAULT 0"},
        }
        for table, columns in migrations.items():
            present = {row[1] for row in self.db.execute(f"PRAGMA table_info({table})")}
            for name, definition in columns.items():
                if name not in present:
                    self.db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")

    def _close_stale(self):
        now = time.time()
        self.db.execute("UPDATE sessions SET status='interrupted', ended_at=COALESCE(ended_at,last_seen) WHERE status='active' AND last_seen < ?", (now-SESSION_GAP_SECONDS,))
        self.db.commit()

    @staticmethod
    def _num(v, default=None):
        try:
            x=float(v)
            return x if math.isfinite(x) else default
        except (TypeError, ValueError): return default

    @staticmethod
    def _arr(v, i, default=None):
        try: return v[i]
        except (TypeError, IndexError): return default

    @staticmethod
    def _build_hash(info):
        # Keep mechanical package identity separate from cosmetic personalization.
        payload={"drivetrain":info.get("drivetrain"),"upgrades":info.get("upgrades") or {},
                 "gears":info.get("gears"),"gearRatios":info.get("gearRatios"),
                 "mass":Store._num(info.get("mass"))}
        canonical=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=True,default=str)
        return hashlib.sha256(canonical.encode()).hexdigest()[:16]

    @staticmethod
    def _config_hash(vehicle_key, profile, sliders, build_hash, stance, dyno_custom):
        setup={"sliders":sliders or {},"stance":stance or {},"dyno_custom":bool(dyno_custom)}
        canonical=json.dumps(setup,sort_keys=True,separators=(",",":"),ensure_ascii=True,default=str)
        return hashlib.sha256(f"{vehicle_key}|{build_hash}|{profile}|{canonical}".encode()).hexdigest()[:24]

    def _ensure_vehicle(self, info, now):
        key=str(info.get("carKey") or f"{info.get('carModel','unknown')}:unknown")
        model=str(info.get("carModel") or "Unknown")
        row=self.db.execute("SELECT * FROM vehicles WHERE vehicle_key=?",(key,)).fetchone()
        if row:
            self.db.execute("UPDATE vehicles SET model=?,display_name=?,drivetrain=?,mass=?,power=?,last_seen=? WHERE id=?",
                (model,info.get("name"),info.get("drivetrain"),self._num(info.get("mass")),self._num(info.get("power")),now,row["id"]))
            return row["id"],key
        cur=self.db.execute("INSERT INTO vehicles(vehicle_key,model,display_name,drivetrain,mass,power,first_seen,last_seen) VALUES(?,?,?,?,?,?,?,?)",
            (key,model,info.get("name"),info.get("drivetrain"),self._num(info.get("mass")),self._num(info.get("power")),now,now))
        return cur.lastrowid,key

    def _ensure_config(self, vehicle_id, vehicle_key, info, now):
        dyno=info.get("dyno") or {}
        profile=str(dyno.get("setup") or "unknown")
        sliders=dyno.get("sliders") or {}
        stance=info.get("stance") or {}
        build_hash=self._build_hash(info)
        digest=self._config_hash(vehicle_key,profile,sliders,build_hash,stance,dyno.get("custom"))
        row=self.db.execute("SELECT id FROM configs WHERE config_hash=?",(digest,)).fetchone()
        packed=json.dumps(sliders,sort_keys=True,separators=(",",":"))
        if row:
            self.db.execute("UPDATE configs SET last_seen=?,info_json=?,stance_json=? WHERE id=?",(now,json.dumps(info,ensure_ascii=False,separators=(",",":"),default=str),json.dumps(stance,ensure_ascii=False,separators=(",",":"),default=str),row["id"]))
            return row["id"],profile,sliders
        cur=self.db.execute("INSERT INTO configs(config_hash,vehicle_id,profile,sliders_json,dyno_custom,info_json,build_hash,stance_json,created_at,first_seen,last_seen) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (digest,vehicle_id,profile,packed,1 if dyno.get("custom") else 0,json.dumps(info,ensure_ascii=False,separators=(",",":"),default=str),build_hash,json.dumps(stance,ensure_ascii=False,separators=(",",":"),default=str),now,now,now))
        return cur.lastrowid,profile,sliders

    def _activity(self, s, impact=False):
        speed=self._num(s.get("speed"),0)*3.6
        steer=self._num(s.get("steerAngle"),0)
        slip=self._num(s.get("slipAngle"),0)
        yaw=self._num(self._arr(s.get("angVel"),2),0)
        throttle=self._num(s.get("throttle"),0)
        brake=self._num(s.get("brake"),0)
        hb=self._num(s.get("handbrake"),0)
        airborne=bool(s.get("airborne"))
        wheels=s.get("wheels") or {}
        ground=sum(1 for x in (wheels.get("ground") or []) if x)
        if impact: return "impact","impact"
        if airborne or ground<3: return "airborne/contact","none"
        if speed<3: return "stopped","none"
        if hb>.08: return "handbrake","handbrake"
        # A turn remains a turn even when braking or accelerating; input_mode
        # records the pedal condition separately for meaningful comparisons.
        steer_deg=math.degrees(steer)
        yaw_deg=math.degrees(yaw)
        slip_deg=math.degrees(slip)
        is_turn = speed>5 and abs(steer_deg)>2.0 and (abs(yaw_deg)>1.5 or abs(slip_deg)>1.5)
        mode="braking" if brake>.18 else ("accelerating" if throttle>.18 else "coasting")
        # High rotation/slip is a driving behavior, not a quality failure.
        # Keep spins as learnable observations instead of treating them as crashes.
        if speed>10 and abs(yaw_deg)>90 and abs(slip_deg)>15:
            side="left" if yaw>0 else "right"
            return "spin-"+side,mode
        if is_turn:
            side="left" if steer>0 else "right"
            if abs(slip_deg)>8 and abs(yaw_deg)>8: return "turn-drift-"+side,mode
            return "turn-"+side,mode
        if brake>.18: return "braking","braking"
        if throttle>.18: return "acceleration","accelerating"
        if speed>20: return "cruise","none"
        return "coasting","none"

    def _close_episode(self, state, now):
        if state.get("episode_id"):
            self.db.execute("UPDATE episodes SET ended_at=? , duration_s=MAX(0,?-started_at) WHERE id=?",(now,now,state["episode_id"]))
            state["episode_id"]=None

    def ingest(self, batch):
        now=time.time()
        batch_info=batch.get("carInfo") or {}
        route_info=batch.get("routeInfo") or {}
        samples=batch.get("samples") or []
        if isinstance(route_info,dict) and route_info.get("track") is not None:
            self.store_route(route_info, now)
        if not isinstance(samples,list): return 0
        count=0
        with self.db:
            # car-info is an independent live feed: it also changes inside the
            # Dyno, where no in-world sample is accepted. Persist the latest
            # configuration without fabricating a driving sample or episode.
            if isinstance(batch_info,dict) and (batch_info.get("carKey") or batch_info.get("carModel")):
                vehicle_id,vehicle_key=self._ensure_vehicle(batch_info,now)
                live_config_id,_,_=self._ensure_config(vehicle_id,vehicle_key,batch_info,now)
                self.db.execute("""INSERT INTO live_car_info(id,vehicle_key,config_id,received_at,info_json)
                    VALUES(1,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                    vehicle_key=excluded.vehicle_key,config_id=excluded.config_id,
                    received_at=excluded.received_at,info_json=excluded.info_json""",
                    (vehicle_key,live_config_id,now,json.dumps(batch_info,ensure_ascii=False,separators=(",",":"),default=str)))
            for s in samples:
                if not isinstance(s,dict): continue
                if not s.get("car") or not (s.get("state") or {}).get("world") or (s.get("state") or {}).get("menu"): continue
                sample_at=self._num(s.get("_receivedAt"),now)
                info=s.get("_carInfo") or batch_info
                if not isinstance(info,dict):
                    info={}
                sample_key=s.get("carKey")
                sample_model=s.get("carModel")
                # Per-sample identity is fresher than cached car-info. If it
                # disagrees, never attach the previous vehicle's dyno/name to
                # the new vehicle; create a minimal identity until matching
                # car-info arrives.
                if sample_key is not None and str(sample_key):
                    if str(info.get("carKey") or "") != str(sample_key):
                        info={"carKey":str(sample_key),"carModel":str(sample_model or "Unknown")}
                    elif sample_model:
                        info={**info,"carModel":str(sample_model)}
                vehicle_id,vkey=self._ensure_vehicle(info,sample_at)
                config_id,profile,sliders=self._ensure_config(vehicle_id,vkey,info,sample_at)
                state=self.active.get(vkey)
                if not state or sample_at-state["last_at"]>SESSION_GAP_SECONDS:
                    if state:
                        self._close_episode(state,state["last_at"])
                        self._close_drive_run(state,state["last_at"],"session-gap")
                        self.db.execute("UPDATE sessions SET ended_at=?,status='complete' WHERE id=?",(state["last_at"],state["session_id"]))
                    cur=self.db.execute("INSERT INTO sessions(started_at,vehicle_id,start_config_id,last_seen,map,track,area,camera,race_kind) VALUES(?,?,?,?,?,?,?,?,?)",
                        (sample_at,vehicle_id,config_id,sample_at,s.get("map"),s.get("track"),s.get("area"),s.get("camera"),(s.get("race") or {}).get("kind")))
                    state={"session_id":cur.lastrowid,"config_id":config_id,"episode_id":None,"last_at":sample_at,"last_impact_count":int(((s.get("events") or {}).get("impacts",0)) or 0),"impact_until":0.0,"prev_kinematics":None,"run_id":None,"stopped_since":None}
                    self.active[vkey]=state
                elif state["config_id"] != config_id:
                    old=state["config_id"]
                    self._close_episode(state,sample_at)
                    self._close_drive_run(state,sample_at,"config-change")
                    oldrow=self.db.execute("SELECT sliders_json,stance_json,profile,build_hash FROM configs WHERE id=?",(old,)).fetchone()
                    newrow=self.db.execute("SELECT sliders_json,stance_json,profile,build_hash FROM configs WHERE id=?",(config_id,)).fetchone()
                    oldsl=json.loads(oldrow["sliders_json"] or "{}") if oldrow else {}
                    newsl=json.loads(newrow["sliders_json"] or "{}") if newrow else {}
                    keys=sorted(k for k in set(oldsl)|set(newsl) if oldsl.get(k)!=newsl.get(k))
                    if oldrow and oldrow["profile"]!=profile: keys.append("dyno.setup")
                    oldstance=json.loads(oldrow["stance_json"] or "{}") if oldrow else {}
                    newstance=json.loads(newrow["stance_json"] or "{}") if newrow else {}
                    keys.extend("stance."+k for k in sorted(k for k in set(oldstance)|set(newstance) if oldstance.get(k)!=newstance.get(k)))
                    if oldrow and newrow and oldrow["build_hash"]!=newrow["build_hash"]: keys.append("mechanical_package")
                    self.db.execute("INSERT INTO config_changes(vehicle_id,session_id,old_config_id,new_config_id,changed_at,changed_keys_json) VALUES(?,?,?,?,?,?)",
                        (vehicle_id,state["session_id"],old,config_id,sample_at,json.dumps(keys)))
                    state["config_id"]=config_id
                state["last_at"]=sample_at
                events=s.get("events") or {}
                impact_count=int(events.get("impacts",0) or 0)
                impact_event=impact_count > int(state.get("last_impact_count",impact_count))
                impact_dv=self._num(events.get("impactDv"),0) or 0
                state["last_impact_count"]=impact_count
                wheels=s.get("wheels") or {}
                wheel_surfaces=wheels.get("surface") if isinstance(wheels.get("surface"),list) else []
                wheel_ground=wheels.get("ground") if isinstance(wheels.get("ground"),list) else []
                wheel_surfaces=[str(x).strip()[:80] if x is not None else "unknown" for x in wheel_surfaces[:8]]
                wheel_ground=[(x.strip().lower() in ("1","true","yes","on","ground","contact") if isinstance(x,str) else bool(x)) for x in wheel_ground[:8]]
                known_surfaces=[x for x in wheel_surfaces if x and x.lower() not in ("unknown","none","null","-")]
                road_surface=next((x for x in known_surfaces if any(k in x.lower() for k in ("road","asphalt","street"))),None)
                surface_now=road_surface or (known_surfaces[0] if known_surfaces else "unknown")
                wheel_surface_payload=json.dumps(wheel_surfaces,ensure_ascii=False,separators=(",",":"))
                wheel_ground_payload=json.dumps(wheel_ground,separators=(",",":"))
                ground_now=sum(1 for x in wheel_ground if x)
                speed_now=self._num(s.get("speed"),0)*3.6
                ang_now=s.get("angVel") or [0,0,0]
                yaw_now=math.degrees(self._num(self._arr(ang_now,2),0))
                steer_now=math.degrees(self._num(s.get("steerAngle"),0))
                slip_now=math.degrees(self._num(s.get("slipAngle"),0))
                throttle_now=self._num(s.get("throttle"),0) or 0
                brake_now=self._num(s.get("brake"),0) or 0
                hb_now=self._num(s.get("handbrake"),0) or 0
                prev=state.get("prev_kinematics")
                dt=(sample_at-prev["at"]) if prev else 0
                speed_drop=(prev["speed"]-speed_now) if prev and 0<dt<=0.30 else 0
                yaw_jump=abs(yaw_now-prev["yaw"]) if prev and 0<dt<=0.30 else 0
                steer_change=abs(steer_now-prev["steer"]) if prev and 0<dt<=0.30 else 0
                # A sharp rotation alone is NOT a collision: intentional steering,
                # handbrake and drift/spin behavior remain valid. Look for an
                # uncommanded impulse corroborated by deceleration/contact loss.
                abrupt_decel=speed_drop>=22 and brake_now<0.35 and hb_now<0.08
                uncommanded_rotation=(yaw_jump>=150 and steer_change<8 and speed_drop>=8 and brake_now<0.35 and hb_now<0.08)
                impact_confirmed=(impact_event and impact_dv>2 and
                    (speed_drop>=8 or yaw_jump>=100 or ground_now<4))
                inferred_impact=(not impact_event and (abrupt_decel or uncommanded_rotation) and
                    (ground_now<4 or (yaw_jump>=150 and speed_drop>=12)))
                hard_impact=impact_confirmed or inferred_impact
                light_contact=impact_event and not hard_impact
                if hard_impact or light_contact:
                    # Exclude the impact sample and a fixed 500 ms immediately
                    # afterward. Other unusual driving states remain learnable.
                    state["impact_until"]=sample_at+0.50
                state["prev_kinematics"]={"at":sample_at,"speed":speed_now,"yaw":yaw_now,"steer":steer_now}
                activity,input_mode=self._activity(s,hard_impact)
                if hard_impact or light_contact:
                    quality_reason="impact"
                elif sample_at < float(state.get("impact_until",0)):
                    quality_reason="post-impact recovery"
                elif bool(s.get("airborne")):
                    quality_reason="airborne"
                elif ground_now < 3:
                    quality_reason="insufficient wheel contact"
                elif (s.get("state") or {}).get("autopilot"):
                    quality_reason="autopilot"
                elif (s.get("state") or {}).get("replay"):
                    quality_reason="replay"
                else:
                    quality_reason="valid"
                quality_eligible=0 if quality_reason in ("impact","post-impact recovery") else 1
                if state.get("episode_id"):
                    ep=self.db.execute("SELECT activity,input_mode,ended_at,map,track,area,race_kind,surface,camera,input_device FROM episodes WHERE id=?",(state["episode_id"],)).fetchone()
                    area_now=s.get("area") or s.get("district")
                    race_now=(s.get("race") or {}).get("kind")
                    camera_now=s.get("camera")
                    input_device_now=(s.get("input") or {}).get("device")
                    if (not ep or ep["activity"]!=activity or ep["input_mode"]!=input_mode
                        or sample_at-ep["ended_at"]>EPISODE_GAP_SECONDS
                        or ep["map"]!=s.get("map") or ep["track"]!=s.get("track")
                        or ep["area"]!=area_now or ep["race_kind"]!=race_now
                        or ep["surface"]!=surface_now or ep["camera"]!=camera_now
                        or ep["input_device"]!=input_device_now):
                        self._close_episode(state,sample_at)
                if not state.get("episode_id"):
                    cur=self.db.execute("INSERT INTO episodes(session_id,config_id,activity,input_mode,started_at,ended_at,wet,rain,map,track,area,camera,race_kind,input_device) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (state["session_id"],config_id,activity,input_mode,sample_at,sample_at,self._num(s.get("wet")),self._num(s.get("rain")),s.get("map"),s.get("track"),s.get("area") or s.get("district"),s.get("camera"),(s.get("race") or {}).get("kind"),(s.get("input") or {}).get("device")))
                    state["episode_id"]=cur.lastrowid
                ep_id=state["episode_id"]
                lat=self._arr(s.get("accel"),1,0); lon=self._arr(s.get("accel"),0,0)
                lat_g=self._num(lat,0)/9.80665; lon_g=self._num(lon,0)/9.80665
                slat=wheels.get("slipLat") or []; slong=wheels.get("slipLong") or []; grip=wheels.get("grip") or []; susp=wheels.get("susp") or []; ground=wheels.get("ground") or []
                fsl=(self._num(self._arr(slat,0),0)+self._num(self._arr(slat,1),0))/2
                rsl=(self._num(self._arr(slat,2),0)+self._num(self._arr(slat,3),0))/2
                fgr=(self._num(self._arr(grip,0),0)+self._num(self._arr(grip,1),0))/2
                rgr=(self._num(self._arr(grip,2),0)+self._num(self._arr(grip,3),0))/2
                fsu=(self._num(self._arr(susp,0),0)+self._num(self._arr(susp,1),0))/2
                rsu=(self._num(self._arr(susp,2),0)+self._num(self._arr(susp,3),0))/2
                fslo=(self._num(self._arr(slong,0),0)+self._num(self._arr(slong,1),0))/2
                rslo=(self._num(self._arr(slong,2),0)+self._num(self._arr(slong,3),0))/2
                ang=s.get("angVel") or [0,0,0]
                speed=self._num(s.get("speed"),0)*3.6
                yaw_d=math.degrees(self._num(self._arr(ang,2),0))
                steer_deg=math.degrees(self._num(s.get("steerAngle"),0))
                slip_deg=math.degrees(self._num(s.get("slipAngle"),0))
                spatial=s.get("_spatial") if isinstance(s.get("_spatial"),dict) else {}
                spatial_keys=s.get("_spatialKeys") if isinstance(s.get("_spatialKeys"),list) else list(spatial.keys())
                spatial_payload=json.dumps(spatial,ensure_ascii=False,separators=(",",":"),default=str)
                if len(spatial_payload)>16384:
                    spatial_payload="{}"
                    spatial_keys=[]
                spatial_keys_payload=json.dumps([str(key)[:160] for key in spatial_keys[:256]],ensure_ascii=False)
                cur=self.db.execute("""INSERT INTO samples(session_id,config_id,received_at,game_time,frame,activity,input_mode,speed_kmh,rpm,gear,throttle,brake,handbrake,clutch,steer,steer_angle_deg,slip_angle_deg,yaw_rate_dps,pitch_rate_dps,roll_rate_dps,lat_g,lon_g,front_slip_lat,rear_slip_lat,front_slip_long,rear_slip_long,front_grip,rear_grip,front_susp,rear_susp,ground_count,airborne,surface,wheel_surface_json,wheel_ground_json,wet,rain,cover,map,track,area,camera,race_kind,drift_handling,input_device,episode_id,quality_eligible,quality_reason,spatial_json,spatial_keys_json) VALUES("""+",".join(["?"]*50)+")",
                    (state["session_id"],config_id,sample_at,self._num(s.get("time")),s.get("frame"),activity,input_mode,speed,self._num(s.get("rpm")),s.get("gear"),self._num(s.get("throttle")),self._num(s.get("brake")),self._num(s.get("handbrake")),self._num(s.get("clutch")),self._num(s.get("steer")),steer_deg,slip_deg,yaw_d,math.degrees(self._num(self._arr(ang,1),0)),math.degrees(self._num(self._arr(ang,0),0)),lat_g,lon_g,fsl,rsl,fslo,rslo,fgr,rgr,fsu,rsu,sum(1 for x in ground if x),1 if bool(s.get("airborne")) else 0,surface_now,wheel_surface_payload,wheel_ground_payload,self._num(s.get("wet")),self._num(s.get("rain")),self._num(s.get("cover")),s.get("map"),s.get("track"),s.get("area"),s.get("camera"),(s.get("race") or {}).get("kind"),(s.get("drift") or {}).get("handling"),(s.get("input") or {}).get("device"),ep_id,quality_eligible,quality_reason,spatial_payload,spatial_keys_payload))
                sample_id=cur.lastrowid
                # A driving run is a continuous trip. It ends only after the car
                # has remained below 3.5 km/h for 3.5 real seconds.
                if speed >= 3.5:
                    if not state.get("run_id"):
                        run_cur=self.db.execute("""INSERT INTO drive_runs(session_id,vehicle_id,start_config_id,map,track,area,surface,race_kind,started_at,status)
                            VALUES(?,?,?,?,?,?,?,?,?,'recording')""",
                            (state["session_id"],vehicle_id,config_id,s.get("map"),s.get("track"),s.get("area") or s.get("district"),surface_now,(s.get("race") or {}).get("kind"),sample_at))
                        state["run_id"]=run_cur.lastrowid
                    state["stopped_since"]=None
                    self.db.execute("""UPDATE drive_runs SET sample_count=sample_count+1,
                        ended_at=?,duration_s=MAX(0,?-started_at) WHERE id=?""",
                        (sample_at,sample_at,state["run_id"]))
                    feed_probe=s.get("_feedProbe") or []
                    self.db.execute("""INSERT INTO drive_samples(run_id,sample_id,config_id,recorded_at,game_time,
                        speed_kmh,steer_angle_deg,slip_angle_deg,yaw_rate_dps,lat_g,quality_eligible,
                        quality_reason,impact,spatial_json,spatial_keys_json,feed_probe_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (state["run_id"],sample_id,config_id,sample_at,self._num(s.get("time")),speed,steer_deg,
                         slip_deg,yaw_d,lat_g,quality_eligible,quality_reason,int(hard_impact),
                         spatial_payload, spatial_keys_payload,
                         json.dumps(feed_probe,ensure_ascii=False,separators=(",",":"),default=str)))
                elif state.get("run_id"):
                    if state.get("stopped_since") is None:
                        state["stopped_since"]=sample_at
                    elif sample_at-float(state["stopped_since"]) >= 3.5:
                        self._close_drive_run(state,float(state["stopped_since"]),"stationary-3.5s")
                self.db.execute("UPDATE episodes SET ended_at=?,duration_s=MAX(0,?-started_at),sample_count=sample_count+1,speed_sum=speed_sum+?,speed_min=CASE WHEN speed_min IS NULL OR ?<speed_min THEN ? ELSE speed_min END,speed_max=CASE WHEN speed_max IS NULL OR ?>speed_max THEN ? ELSE speed_max END,yaw_abs_sum=yaw_abs_sum+?,slip_abs_sum=slip_abs_sum+?,lat_g_abs_sum=lat_g_abs_sum+?,front_slip_sum=front_slip_sum+?,rear_slip_sum=rear_slip_sum+?,surface=COALESCE(surface,?) WHERE id=?",
                    (sample_at,sample_at,speed,speed,speed,speed,speed,abs(yaw_d),abs(slip_deg),abs(lat_g),fsl,rsl,surface_now,ep_id))
                self.db.execute("UPDATE sessions SET last_seen=?,sample_count=sample_count+1,map=COALESCE(map,?),track=COALESCE(track,?),area=COALESCE(area,?),camera=COALESCE(camera,?),race_kind=COALESCE(race_kind,?) WHERE id=?",
                    (sample_at,s.get("map"),s.get("track"),s.get("area"),s.get("camera"),(s.get("race") or {}).get("kind"),state["session_id"]))
                count+=1
        self._daily_backup()
        return count

    def _daily_backup(self):
        day=datetime.now().strftime("%Y-%m-%d")
        if day==self.last_backup_day: return
        try:
            target=BACKUP_DIR/f"engineering-{day}.sqlite3"
            if not target.exists():
                dst=sqlite3.connect(target)
                self.db.backup(dst)
                dst.close()
            self.last_backup_day=day
            # Keep the 14 newest daily snapshots.
            backups=sorted(BACKUP_DIR.glob("engineering-*.sqlite3"), key=lambda p:p.stat().st_mtime, reverse=True)
            for old in backups[14:]: old.unlink(missing_ok=True)
        except Exception:
            logging.exception("Daily backup failed")

    def close_idle(self):
        now=time.time()
        for key,state in list(self.active.items()):
            if now-state["last_at"]>SESSION_GAP_SECONDS:
                with self.db:
                    self._close_episode(state,state["last_at"])
                    self.db.execute("UPDATE sessions SET ended_at=?,status='complete' WHERE id=?",(state["last_at"],state["session_id"]))
                del self.active[key]

    def summary(self):
        self.close_idle()
        totals=self.db.execute("SELECT COUNT(*) samples,COUNT(DISTINCT session_id) sessions,COUNT(DISTINCT config_id) configs,COUNT(DISTINCT episode_id) episodes,COALESCE(SUM(speed_kmh>0),0) moving FROM samples").fetchone()
        active=self.db.execute("SELECT COUNT(*) FROM sessions WHERE status='active'").fetchone()[0]
        last=self.db.execute("SELECT MAX(received_at) FROM samples").fetchone()[0]
        recent=self.db.execute("SELECT s.*,v.model,v.display_name FROM sessions s JOIN vehicles v ON v.id=s.vehicle_id ORDER BY s.started_at DESC LIMIT 8").fetchall()
        configs=self.db.execute("SELECT c.*,v.model FROM configs c JOIN vehicles v ON v.id=c.vehicle_id ORDER BY c.last_seen DESC LIMIT 10").fetchall()
        return {"totals":dict(totals),"active_sessions":active,"last_sample":last,"recent_sessions":[dict(x) for x in recent],"recent_configs":[self._config_row(x) for x in configs],"db_path":str(DB_PATH),"db_bytes":DB_PATH.stat().st_size if DB_PATH.exists() else 0}

    def save_tuning_baseline(self, config_id, replace_existing=False):
        row=self.db.execute("""SELECT c.*,v.vehicle_key,v.model,v.display_name
            FROM configs c JOIN vehicles v ON v.id=c.vehicle_id WHERE c.id=?""",(int(config_id),)).fetchone()
        if not row:
            raise ValueError("La configuración seleccionada ya no existe.")
        key=(row["vehicle_key"],row["build_hash"],row["profile"])
        existing=self.db.execute("""SELECT * FROM tuning_baselines
            WHERE vehicle_key=? AND build_hash=? AND profile=?""",key).fetchone()
        now=time.time()
        if existing and not replace_existing:
            raise ValueError("Ya existe un Default. Usá «Cambiar Default» si querés reemplazarlo.")
        if existing:
            self.db.execute("""INSERT INTO tuning_baseline_history(
                vehicle_key,build_hash,profile,sliders_json,stance_json,source_config_id,captured_at,archived_at)
                VALUES(?,?,?,?,?,?,?,?)""",
                (existing["vehicle_key"],existing["build_hash"],existing["profile"],
                 existing["sliders_json"],existing["stance_json"],existing["source_config_id"],
                 existing["captured_at"],now))
            self.db.execute("""UPDATE tuning_baselines SET sliders_json=?,stance_json=?,
                source_config_id=?,captured_at=? WHERE vehicle_key=? AND build_hash=? AND profile=?""",
                (row["sliders_json"],row["stance_json"],row["id"],now,*key))
        else:
            self.db.execute("""INSERT INTO tuning_baselines(vehicle_key,build_hash,profile,sliders_json,stance_json,source_config_id,captured_at)
                VALUES(?,?,?,?,?,?,?)""",
                (row["vehicle_key"],row["build_hash"],row["profile"],row["sliders_json"],row["stance_json"],row["id"],now))
        self.db.commit()
        return self.get_tuning_baseline(*key)

    def get_tuning_baseline(self, vehicle_key, build_hash, profile):
        # Prefer a baseline for this exact mechanical package. If the vehicle's
        # build changes, keep the previous reference visible instead of making
        # it disappear from the bench; compatibility is reported separately.
        row=self.db.execute("""SELECT * FROM tuning_baselines
            WHERE vehicle_key=? AND build_hash=? AND profile=?""",
            (vehicle_key,build_hash,profile)).fetchone()
        if not row:
            row=self.db.execute("""SELECT * FROM tuning_baselines
                WHERE vehicle_key=?
                ORDER BY CASE WHEN profile=? THEN 0 ELSE 1 END,captured_at DESC LIMIT 1""",
                (vehicle_key,profile)).fetchone()
        if not row: return None
        d=dict(row)
        d["build_compatible"]=(d.get("build_hash")==build_hash)
        d["profile_compatible"]=(d.get("profile")==profile)
        try: d["sliders"]=json.loads(d.pop("sliders_json") or "{}")
        except Exception: d["sliders"]={}
        try: d["stance"]=json.loads(d.pop("stance_json") or "{}")
        except Exception: d["stance"]={}
        return d

    def _config_row(self,row):
        d=dict(row)
        try: d["sliders"]=json.loads(d.pop("sliders_json","{}"))
        except Exception: d["sliders"]={}
        try: d["stance"]=json.loads(d.pop("stance_json","{}"))
        except Exception: d["stance"]={}
        return d

    def list_sessions(self):
        rows=self.db.execute("SELECT s.*,v.model,v.display_name,c.profile FROM sessions s JOIN vehicles v ON v.id=s.vehicle_id LEFT JOIN configs c ON c.id=s.start_config_id ORDER BY s.started_at DESC LIMIT 100").fetchall()
        return [dict(x) for x in rows]

    def list_configs(self):
        rows=self.db.execute("SELECT c.*,v.model,v.display_name,v.vehicle_key FROM configs c JOIN vehicles v ON v.id=c.vehicle_id ORDER BY c.last_seen DESC LIMIT 200").fetchall()
        return [self._config_row(x) for x in rows]

    def list_episodes(self):
        rows=self.db.execute("SELECT e.*,v.model,c.profile,c.sliders_json,c.stance_json,(SELECT track_name FROM routes r WHERE r.track_id=CAST(e.track AS TEXT) ORDER BY r.last_seen DESC LIMIT 1) track_name FROM episodes e JOIN sessions s ON s.id=e.session_id JOIN vehicles v ON v.id=s.vehicle_id JOIN configs c ON c.id=e.config_id ORDER BY e.started_at DESC LIMIT 200").fetchall()
        out=[]
        for r in rows:
            d=dict(r); d["sliders"]=json.loads(d.pop("sliders_json","{}")); d["stance"]=json.loads(d.pop("stance_json","{}")); n=max(1,d["sample_count"])
            d["avg_speed_kmh"]=d["speed_sum"]/n; d["avg_yaw_abs_dps"]=d["yaw_abs_sum"]/n; d["avg_slip_abs_deg"]=d["slip_abs_sum"]/n; d["avg_lat_g_abs"]=d["lat_g_abs_sum"]/n; d["avg_front_slip"]=d["front_slip_sum"]/n; d["avg_rear_slip"]=d["rear_slip_sum"]/n
            out.append(d)
        return out

    def _close_drive_run(self, state, ended_at, reason):
        run_id=state.get("run_id")
        if not run_id: return
        self.db.execute("""UPDATE drive_runs SET ended_at=?,duration_s=MAX(0,?-started_at),
            status='complete',close_reason=? WHERE id=?""",(ended_at,ended_at,reason,run_id))
        state["run_id"]=None
        state["stopped_since"]=None

    def list_drive_runs(self, filters=None):
        filters=filters or {}
        now=time.time()
        where=[]; params=[now]
        minimum=self._num(filters.get("min_duration"),30.0)
        if minimum is None: minimum=30.0
        duration_expr="CASE WHEN r.ended_at IS NOT NULL THEN r.duration_s ELSE MAX(0,?-r.started_at) END"
        where.append(f"({duration_expr}) >= ?")
        params.append(minimum)
        maximum=self._num(filters.get("max_duration"))
        if maximum is not None:
            where.append(f"({duration_expr}) < ?")
            params.extend([now,maximum])
        query=str(filters.get("q") or "").strip().lower()
        if query:
            where.append("""(LOWER(COALESCE(v.model,'')||' '||COALESCE(v.display_name,'')||' '||
                COALESCE(r.map,'')||' '||COALESCE(r.area,'')||' '||CAST(r.id AS TEXT)||' '||CAST(COALESCE(r.track,'') AS TEXT)) LIKE ?)""")
            params.append("%"+query[:100]+"%")
        start=self._num(filters.get("from_ts"))
        end=self._num(filters.get("to_ts"))
        if start is not None: where.append("r.started_at>=?");params.append(start)
        if end is not None: where.append("r.started_at<?");params.append(end)
        limit=100 if filters else 5
        sql=f"""SELECT r.*,v.model vehicle_model,v.display_name vehicle_name,
            c.config_hash,c.profile,COUNT(DISTINCT ds.config_id) config_count,
            SUM(CASE WHEN ds.spatial_json!='{{}}' THEN 1 ELSE 0 END) spatial_samples
            FROM drive_runs r JOIN vehicles v ON v.id=r.vehicle_id
            JOIN configs c ON c.id=r.start_config_id LEFT JOIN drive_samples ds ON ds.run_id=r.id
            WHERE {' AND '.join(where)}
            GROUP BY r.id ORDER BY r.started_at DESC LIMIT {limit}"""
        rows=self.db.execute(sql,params).fetchall()
        result=[]
        for row in rows:
            item=dict(row)
            if item.get("ended_at") is None: item["duration_s"]=max(0.0,now-float(item["started_at"]))
            result.append(item)
        return result

    def drive_run_detail(self, run_id):
        run=self.db.execute("""SELECT r.*,v.model vehicle_model,v.display_name vehicle_name,
            c.config_hash,c.profile FROM drive_runs r JOIN vehicles v ON v.id=r.vehicle_id
            JOIN configs c ON c.id=r.start_config_id WHERE r.id=?""",(run_id,)).fetchone()
        if not run: return None
        samples=self.db.execute("""SELECT ds.recorded_at,ds.game_time,ds.speed_kmh,
            ds.steer_angle_deg,ds.slip_angle_deg,ds.yaw_rate_dps,ds.lat_g,
            ds.quality_eligible,ds.quality_reason,ds.impact,ds.spatial_json,ds.spatial_keys_json,ds.feed_probe_json,
            c.config_hash,c.profile FROM drive_samples ds JOIN configs c ON c.id=ds.config_id
            WHERE ds.run_id=? AND ds.recorded_at<=COALESCE(?,ds.recorded_at)
            ORDER BY ds.recorded_at ASC""",(run_id,run["ended_at"])).fetchall()
        out=[]
        for row in samples:
            d=dict(row)
            try: d["spatial"]=json.loads(d.pop("spatial_json") or "{}")
            except Exception: d["spatial"]={}
            try: d["spatial_keys"]=json.loads(d.pop("spatial_keys_json") or "[]")
            except Exception: d["spatial_keys"]=[]
            try: d["feed_probe"]=json.loads(d.pop("feed_probe_json") or "[]")
            except Exception: d["feed_probe"]=[]
            # U2ML position_m is world XYZ in metres; Mod Loader documents Z-up,
            # so XY is the ground plane. Keep raw vectors and provenance intact.
            u2ml=d["spatial"].get("u2ml") if isinstance(d["spatial"],dict) else None
            pos=u2ml.get("position_m") if isinstance(u2ml,dict) else None
            vel=u2ml.get("velocity_mps") if isinstance(u2ml,dict) else None
            forward=u2ml.get("forward") if isinstance(u2ml,dict) else None
            def vec3(value):
                return value if isinstance(value,list) and len(value)==3 and all(self._num(v) is not None for v in value) else None
            d["position_m"]=vec3(pos)
            d["velocity_mps"]=vec3(vel)
            d["forward"]=vec3(forward)
            d["spatial_age_ms"]=self._num(u2ml.get("age_ms")) if isinstance(u2ml,dict) else None
            out.append(d)
        # Aggregate feed fields across the whole run so the user never has to inspect thousands of rows.
        summary={}
        for sample in out:
            for item in sample.get("feed_probe") or []:
                path=item.get("path")
                if not path: continue
                entry=summary.setdefault(path,{"path":path,"types":set(),"count":0,"examples":[],"min":None,"max":None})
                entry["types"].add(str(item.get("type","unknown")))
                entry["count"]+=1
                value=item.get("value")
                if len(entry["examples"])<3 and value not in entry["examples"]:
                    entry["examples"].append(value)
                nums=value if isinstance(value,list) else [value]
                nums=[self._num(v) for v in nums]
                nums=[v for v in nums if v is not None]
                if nums:
                    lo,hi=min(nums),max(nums)
                    entry["min"]=lo if entry["min"] is None else min(entry["min"],lo)
                    entry["max"]=hi if entry["max"] is None else max(entry["max"],hi)
        probe_summary=list(summary.values())
        probe_summary.sort(key=lambda x:(0 if re.search(r"position|location|coord|world|transform|matrix|translation|origin|(^|[._])(x|y|z)([._]|$)",x["path"],re.I) else 1,-x["count"],x["path"]))
        for entry in probe_summary:
            entry["types"]=sorted(entry["types"])
        for sample in out:
            sample.pop("feed_probe",None)
        return {"run":dict(run),"samples":out,"feed_probe_summary":probe_summary[:100]}

    def store_route(self, route_info, now=None):
        if not isinstance(route_info,dict) or route_info.get("track") is None: return False
        now=now or time.time(); track_id=str(route_info.get("track")); rev=1 if route_info.get("reverse") else 0
        with self.db:
            self.db.execute("""INSERT INTO routes(track_id,track_name,reverse,closed,length_m,sector_fracs_json,points_json,first_seen,last_seen)
                VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(track_id,reverse) DO UPDATE SET
                track_name=excluded.track_name,closed=excluded.closed,length_m=excluded.length_m,
                sector_fracs_json=excluded.sector_fracs_json,points_json=excluded.points_json,last_seen=excluded.last_seen""",
                (track_id,route_info.get("trackName"),rev,1 if route_info.get("closed") else 0,
                 self._num(route_info.get("lengthM")),json.dumps(route_info.get("sectorFracs") or []),
                 json.dumps(route_info.get("points") or []),now,now))
        return True

    def current_vehicle(self):
        row = self.db.execute("""SELECT sm.received_at,sm.speed_kmh,sm.rpm,sm.gear,sm.throttle,sm.brake,
            sm.map,sm.track,sm.area,sm.camera,sm.race_kind,sm.input_device,
            (SELECT track_name FROM routes r WHERE r.track_id=CAST(sm.track AS TEXT) ORDER BY r.last_seen DESC LIMIT 1) track_name,
            (SELECT length_m FROM routes r WHERE r.track_id=CAST(sm.track AS TEXT) ORDER BY r.last_seen DESC LIMIT 1) route_length_m,
            v.vehicle_key,v.model,v.display_name,v.drivetrain,v.mass,v.power,
            c.id config_id,c.profile,c.sliders_json,c.info_json,c.dyno_custom
            FROM samples sm JOIN configs c ON c.id=sm.config_id
            JOIN vehicles v ON v.id=c.vehicle_id ORDER BY sm.received_at DESC LIMIT 1""").fetchone()
        live = self.db.execute("""SELECT l.received_at,v.vehicle_key,v.model,v.display_name,v.drivetrain,v.mass,v.power,
            c.id config_id,c.profile,c.sliders_json,c.info_json,c.dyno_custom,c.build_hash,l.info_json live_info_json
            FROM live_car_info l JOIN configs c ON c.id=l.config_id
            JOIN vehicles v ON v.id=c.vehicle_id WHERE l.id=1""").fetchone()
        # Prefer fresh car-info over the last road sample. This is what makes
        # Dyno slider changes visible without inventing a sample/session.
        if live and (not row or float(live["received_at"]) >= float(row["received_at"])):
            d=dict(live)
            d["sliders"]=json.loads(d.pop("sliders_json") or "{}")
            d["car_info"]=json.loads(d.pop("live_info_json") or d.pop("info_json") or "{}")
            d.pop("info_json",None)
            d["detected"]=True
            d["source"]="car-info"
            if row and row["vehicle_key"] == d["vehicle_key"]:
                d["speed_kmh"]=row["speed_kmh"]; d["rpm"]=row["rpm"]; d["gear"]=row["gear"]
                d["throttle"]=row["throttle"]; d["brake"]=row["brake"]
            else:
                d["speed_kmh"]=None; d["rpm"]=None; d["gear"]=None
            d["build_hash"]=live["build_hash"]
            d["baseline"]=self.get_tuning_baseline(d["vehicle_key"],d["build_hash"],d["profile"])
            return d
        if not row: return {"detected": False}
        d=dict(row)
        d["sliders"] = json.loads(d.pop("sliders_json") or "{}")
        d["car_info"] = json.loads(d.pop("info_json") or "{}")
        d["detected"] = True
        d["source"]="sample"
        d["build_hash"] = self.db.execute("SELECT build_hash FROM configs WHERE id=?",(d["config_id"],)).fetchone()[0]
        d["baseline"] = self.get_tuning_baseline(d["vehicle_key"],d["build_hash"],d["profile"])
        return d

    def list_maps(self):
        # Some isolated test stores construct Store without running __init__.
        # Keep the derived cache table available there as well.
        self.db.execute("""CREATE TABLE IF NOT EXISTS maps_cache(
            id INTEGER PRIMARY KEY CHECK(id=1), signature TEXT NOT NULL,
            data_json TEXT NOT NULL, updated_at REAL NOT NULL)""")
        signature_row=self.db.execute("""SELECT
            (SELECT COALESCE(MAX(id),0) FROM episodes),
            (SELECT COALESCE(MAX(id),0) FROM drive_runs),
            (SELECT COALESCE(MAX(sample_id),0) FROM drive_samples),
            (SELECT COALESCE(MAX(id),0) FROM routes),
            (SELECT COALESCE(MAX(last_seen),0) FROM routes)""").fetchone()
        signature=json.dumps(list(signature_row),separators=(",",":"))
        cached=self.db.execute("SELECT signature,data_json FROM maps_cache WHERE id=1").fetchone()
        if cached and cached["signature"]==signature:
            try: return json.loads(cached["data_json"])
            except (TypeError,ValueError): pass
        # Map cards combine race metadata with actual world traces collected
        # during every drive run, including free-roam runs without a race route.
        rows=self.db.execute("""WITH latest_routes AS (
              SELECT r.* FROM routes r
              WHERE r.last_seen=(SELECT MAX(r2.last_seen) FROM routes r2 WHERE r2.track_id=r.track_id)
            )
            SELECT COALESCE(e.map,'(mapa no identificado)') map,
              COALESCE(CAST(e.track AS TEXT),'—') track,
              GROUP_CONCAT(DISTINCT NULLIF(e.area,'')) areas,
              r.track_name,r.length_m route_length_m,r.reverse route_reverse,r.closed route_closed,
              r.points_json,r.sector_fracs_json,
              GROUP_CONCAT(DISTINCT e.race_kind) race_kinds,
              COUNT(DISTINCT e.id) episodes,COUNT(DISTINCT e.session_id) sessions,
              MAX(e.started_at) last_seen,
              (SELECT COUNT(*) FROM samples sm WHERE sm.map IS e.map AND CAST(sm.track AS TEXT)=CAST(e.track AS TEXT)
                AND sm.spatial_json LIKE '%"u2ml"%') spatial_samples
            FROM episodes e
            LEFT JOIN latest_routes r ON r.track_id=CAST(e.track AS TEXT)
            GROUP BY e.map,e.track,r.track_name,r.length_m,r.reverse,r.closed,r.points_json,r.sector_fracs_json
            UNION ALL
            SELECT '(mapa no identificado)' map,r.track_id track,'—' areas,r.track_name,r.length_m route_length_m,
              r.reverse route_reverse,r.closed route_closed,r.points_json,r.sector_fracs_json,'' race_kinds,
              0 episodes,0 sessions,r.last_seen,0 spatial_samples
            FROM latest_routes r
            WHERE NOT EXISTS(SELECT 1 FROM episodes e WHERE CAST(e.track AS TEXT)=r.track_id)
            ORDER BY last_seen DESC LIMIT 200""").fetchall()
        out=[]
        by_key={}
        for row in rows:
            d=dict(row)
            d["area_list"]=sorted({part.strip() for part in str(d.pop("areas") or "").split(",") if part.strip()})
            try: d["route_points"]=json.loads(d.pop("points_json") or "[]")
            except Exception: d["route_points"]=[]
            try: d["sector_fractions"]=json.loads(d.pop("sector_fracs_json") or "[]")
            except Exception: d["sector_fractions"]=[]
            d["observed_points"]=[]
            d["observed_trace_samples"]=0
            by_key[(str(d["map"]),str(d["track"]))]=d
            out.append(d)

        # Include drive-run groups even when no episode or race route exists.
        run_groups=self.db.execute("""SELECT COALESCE(r.map,'(mapa no identificado)') map,
              COALESCE(CAST(r.track AS TEXT),'—') track,
              GROUP_CONCAT(DISTINCT NULLIF(r.area,'')) areas,
              MAX(r.started_at) last_seen,COUNT(DISTINCT r.id) run_count,
              COUNT(DISTINCT r.session_id) sessions,COUNT(ds.sample_id) run_samples,
              SUM(CASE WHEN ds.spatial_json!='{}' THEN 1 ELSE 0 END) spatial_samples
            FROM drive_runs r LEFT JOIN drive_samples ds ON ds.run_id=r.id
            GROUP BY r.map,r.track ORDER BY last_seen DESC LIMIT 200""").fetchall()
        for group in run_groups:
            key=(str(group["map"]),str(group["track"]))
            d=by_key.get(key)
            if d is None:
                d={"map":group["map"],"track":group["track"],"area_list":[],
                   "track_name":None,"route_length_m":None,"route_reverse":0,"route_closed":0,
                   "race_kinds":"","episodes":0,"sessions":0,"last_seen":group["last_seen"],
                   "spatial_samples":0,"route_points":[],"sector_fractions":[],
                   "observed_points":[],"observed_trace_samples":0}
                by_key[key]=d
                out.append(d)
            d["area_list"]=sorted(set(d.get("area_list",[])) |
                {part.strip() for part in str(group["areas"] or "").split(",") if part.strip()})
            d["sessions"]=max(int(d.get("sessions") or 0),int(group["sessions"] or 0))
            d["last_seen"]=max(float(d.get("last_seen") or 0),float(group["last_seen"] or 0))
            d["spatial_samples"]=max(int(d.get("spatial_samples") or 0),int(group["spatial_samples"] or 0))

            # Read only persisted U2ML world positions. Keep a bounded preview
            # for the dashboard; full-resolution samples remain in drive_samples.
            raw=self.db.execute("""SELECT ds.spatial_json,ds.recorded_at,sm.wheel_surface_json,sm.wheel_ground_json,sm.airborne,sm.activity
                FROM drive_samples ds JOIN drive_runs r ON r.id=ds.run_id
                LEFT JOIN samples sm ON sm.id=ds.sample_id
                WHERE COALESCE(r.map,'(mapa no identificado)')=?
                  AND COALESCE(CAST(r.track AS TEXT),'—')=? AND ds.spatial_json!='{}'
                ORDER BY ds.recorded_at ASC""",key).fetchall()
            points=[]; terrain={}
            for item in raw:
                try:
                    spatial=json.loads(item["spatial_json"] or "{}")
                    u2ml=spatial.get("u2ml") if isinstance(spatial,dict) else None
                    pos=u2ml.get("position_m") if isinstance(u2ml,dict) else None
                    if not (isinstance(pos,list) and len(pos)==3): continue
                    x=self._num(pos[0]); y=self._num(pos[1]); z=self._num(pos[2])
                    if x is None or y is None: continue
                    points.append([x,y])
                    # Explicit airborne telemetry takes precedence over wheel readings.
                    if bool(item["airborne"]) or item["activity"]=="airborne/contact": continue
                    try: surfaces=json.loads(item["wheel_surface_json"] or "[]")
                    except (TypeError,ValueError): surfaces=[]
                    try: contacts=json.loads(item["wheel_ground_json"] or "[]")
                    except (TypeError,ValueError): contacts=[]
                    if not isinstance(surfaces,list) or not surfaces or not isinstance(contacts,list): continue
                    # Only wheels explicitly reporting ground contact contribute.
                    # Unknown/missing contact is not treated as grounded.
                    grounded_surfaces=[]
                    for index,value in enumerate(surfaces[:8]):
                        if index>=len(contacts) or not bool(contacts[index]): continue
                        surface=str(value or "unknown").strip()[:80]
                        if surface.lower() in ("","unknown","none","null","-"): continue
                        grounded_surfaces.append(surface)
                    if not grounded_surfaces: continue
                    # Do not invent wheel contact coordinates before validating physical offsets.
                    cx=math.floor(x/2.0); cy=math.floor(y/2.0)
                    cell=terrain.setdefault((cx,cy),{"x":(cx+.5)*2.0,"y":(cy+.5)*2.0,"surface_counts":{},"wheel_observations":0,"sample_count":0,"elevation_sum":0.0,"elevation_count":0,"first_seen":item["recorded_at"],"last_seen":item["recorded_at"]})
                    for surface in grounded_surfaces:
                        cell["surface_counts"][surface]=cell["surface_counts"].get(surface,0)+1
                        cell["wheel_observations"]+=1
                    cell["sample_count"]+=1; cell["last_seen"]=item["recorded_at"]
                    if z is not None: cell["elevation_sum"]+=z; cell["elevation_count"]+=1
                except (TypeError,ValueError,json.JSONDecodeError): continue
            d["observed_trace_samples"]=len(points)
            cells=list(terrain.values())
            heights=[c["elevation_sum"]/c["elevation_count"] for c in cells if c["elevation_count"]]
            zlo=min(heights) if heights else None; zhi=max(heights) if heights else None
            for cell in cells:
                counts=cell["surface_counts"]
                road=next((name for name in counts if any(k in name.lower() for k in ("road","asphalt","street"))),None)
                primary=road or (max(counts,key=counts.get) if counts else "unknown")
                low=primary.lower()
                if any(k in low for k in ("road","asphalt","street")): kind="road"
                elif "grass" in low: kind="grass"
                elif "dirt" in low or "mud" in low: kind="dirt"
                elif "sand" in low: kind="sand"
                elif "water" in low: kind="water"
                elif "concrete" in low: kind="concrete"
                else: kind="other"
                cell["surface"]=kind; cell["surface_detail"]=primary
                cell["elevation_m"]=cell["elevation_sum"]/cell["elevation_count"] if cell["elevation_count"] else None
                if cell["elevation_m"] is not None and zlo is not None and zhi is not None and zhi-zlo>.05:
                    cell["elevation_alpha"]=round(.28+.62*((cell["elevation_m"]-zlo)/(zhi-zlo)),3)
                else: cell["elevation_alpha"]=.72
                cell.pop("elevation_sum",None); cell.pop("elevation_count",None)
            d["terrain_cells"]=cells[:5000]; d["terrain_cell_count"]=len(cells)
            d["terrain_wheel_observations"]=sum(c["wheel_observations"] for c in cells)
            d["terrain_surface_legend"]={}
            for cell in cells:
                for surface_name,count in cell["surface_counts"].items():
                    d["terrain_surface_legend"][surface_name]=d["terrain_surface_legend"].get(surface_name,0)+count
            if len(points)>600:
                stride=(len(points)-1)/599
                points=[points[round(i*stride)] for i in range(600)]
            if len(points)>=2:
                d["observed_points"]=points
                d["route_points"]=points
                d["trace_source"]="U2 Mod Loader · posiciones mundiales observadas"
            elif d.get("route_points"):
                d["trace_source"]="Trazado de pista declarado por el juego"
            else:
                d["trace_source"]="Sin trayectoria espacial suficiente"
        out.sort(key=lambda item:float(item.get("last_seen") or 0),reverse=True)
        result=out[:200]
        with self.db:
            self.db.execute("""INSERT INTO maps_cache(id,signature,data_json,updated_at)
                VALUES(1,?,?,?) ON CONFLICT(id) DO UPDATE SET
                signature=excluded.signature,data_json=excluded.data_json,updated_at=excluded.updated_at""",
                (signature,json.dumps(result,ensure_ascii=False,separators=(",",":")),time.time()))
        return result

    def learning_report(self):
        # One qualified episode is one observation. Short fragments are excluded
        # so a single frame or a brief transition cannot masquerade as a test.
        min_samples = 8
        min_span_s = 0.60
        rows=self.db.execute("""
        WITH ep AS (
          SELECT s.episode_id, s.config_id,
            AVG(s.speed_kmh) avg_speed,
            AVG(ABS(s.steer_angle_deg)) avg_steer,
            AVG(ABS(s.yaw_rate_dps)) avg_yaw,
            AVG(ABS(s.yaw_rate_dps)/MAX(ABS(s.steer_angle_deg),2.0)) avg_yaw_per_steer,
            AVG(ABS(s.slip_angle_deg)) avg_slip,
            AVG(ABS(s.lat_g)) avg_lat_g,
            AVG(s.front_slip_lat) front_slip, AVG(s.rear_slip_lat) rear_slip,
            AVG(s.front_grip) front_grip, AVG(s.rear_grip) rear_grip,
            AVG(s.front_susp) front_susp, AVG(s.rear_susp) rear_susp,
            AVG(s.wet) wet, COUNT(*) sample_count,
            MIN(s.received_at) first_sample, MAX(s.received_at) last_sample
          FROM samples s
          WHERE s.quality_eligible=1 AND s.episode_id IS NOT NULL
            AND s.activity NOT IN ('impact','airborne/contact','stopped')
          GROUP BY s.episode_id, s.config_id
          HAVING COUNT(*) >= ? AND MAX(s.received_at)-MIN(s.received_at) >= ?
        ), contextual AS (
          SELECT ep.*, e.activity, e.input_mode, e.started_at,
            COALESCE(e.surface,'unknown') surface,
            COALESCE(e.map,'unknown') map,
            COALESCE(CAST(e.track AS TEXT),'unknown') track,
            COALESCE(e.area,'unknown') area,
            COALESCE(e.race_kind,'free-roam') race_kind,
            COALESCE(e.input_device,'unknown') input_device,
            CASE WHEN ep.wet IS NULL THEN 'unknown' WHEN ep.wet < 0.15 THEN 'dry' WHEN ep.wet < 0.55 THEN 'damp' ELSE 'wet' END wet_band,
            CASE WHEN ep.avg_speed < 80 THEN 'low' WHEN ep.avg_speed < 140 THEN 'medium' ELSE 'high' END speed_band,
            CASE WHEN ep.avg_steer < 3 THEN 'low' WHEN ep.avg_steer < 8 THEN 'medium' ELSE 'high' END steer_band
          FROM ep JOIN episodes e ON e.id=ep.episode_id
        )
        SELECT v.vehicle_key,v.model,v.display_name,c.id config_id,c.config_hash,c.build_hash,c.profile,c.sliders_json,c.stance_json,
          x.activity,x.input_mode,x.surface,x.map,x.track,x.area,x.race_kind,x.input_device,
          x.wet_band,x.speed_band,x.steer_band,
          COUNT(*) episode_count,SUM(x.sample_count) sample_count,
          AVG(x.avg_speed) avg_speed_kmh,AVG(x.avg_steer) avg_steer_deg,
          AVG(x.avg_yaw) avg_yaw_dps,AVG(x.avg_yaw_per_steer) avg_yaw_per_steer,
          AVG(x.avg_slip) avg_slip_deg,AVG(x.avg_lat_g) avg_lat_g,
          AVG(x.front_slip) front_slip,AVG(x.rear_slip) rear_slip,
          AVG(x.front_grip) front_grip,AVG(x.rear_grip) rear_grip,
          AVG(x.front_susp) front_susp,AVG(x.rear_susp) rear_susp,
          MAX(x.started_at) last_seen
        FROM contextual x JOIN configs c ON c.id=x.config_id JOIN vehicles v ON v.id=c.vehicle_id
        GROUP BY v.vehicle_key,c.id,x.activity,x.input_mode,x.surface,x.map,x.track,x.area,x.race_kind,x.input_device,
          x.wet_band,x.speed_band,x.steer_band
        ORDER BY v.model,c.profile,x.activity,x.speed_band,x.surface,c.last_seen DESC
        LIMIT 2000
        """, (min_samples,min_span_s)).fetchall()
        profiles=[dict(r) for r in rows]
        for p in profiles:
            try: p["sliders"]=json.loads(p.pop("sliders_json") or "{}")
            except Exception: p["sliders"]={}
            try: p["stance"]=json.loads(p.pop("stance_json") or "{}")
            except Exception: p["stance"]={}
        groups={}
        for p in profiles:
            key=(p["vehicle_key"],p["build_hash"],p["profile"],p["activity"],p["input_mode"],
                 p["surface"],p["map"],p["track"],p["area"],p["race_kind"],p["input_device"],
                 p["wet_band"],p["speed_band"],p["steer_band"])
            groups.setdefault(key,[]).append(p)
        comparisons=[]
        for key,items in groups.items():
            if len(items)<2: continue
            ordered=sorted(items,key=lambda z:(z["episode_count"],z["last_seen"]),reverse=True)
            base=ordered[0]
            for other in ordered[1:]:
                comparisons.append({"vehicle":base["model"],"profile":base["profile"],"activity":base["activity"],
                    "input_mode":base["input_mode"],"surface":base["surface"],"map":base["map"],"track":base["track"],
                    "area":base["area"],"race_kind":base["race_kind"],"input_device":base["input_device"],
                    "wet_band":base["wet_band"],"speed_band":base["speed_band"],"steer_band":base["steer_band"],
                    "baseline_config":base["config_hash"][:8],"other_config":other["config_hash"][:8],
                    "baseline_episodes":base["episode_count"],"other_episodes":other["episode_count"],
                    "delta_yaw_dps":(other["avg_yaw_dps"] or 0)-(base["avg_yaw_dps"] or 0),
                    "delta_yaw_per_steer":(other["avg_yaw_per_steer"] or 0)-(base["avg_yaw_per_steer"] or 0),
                    "changed_keys":sorted([k for k in set(base["sliders"])|set(other["sliders"]) if base["sliders"].get(k)!=other["sliders"].get(k)] + ["stance."+k for k in set(base.get("stance",{}))|set(other.get("stance",{})) if base.get("stance",{}).get(k)!=other.get("stance",{}).get(k)]),
                    "delta_slip_deg":(other["avg_slip_deg"] or 0)-(base["avg_slip_deg"] or 0),
                    "delta_lat_g":(other["avg_lat_g"] or 0)-(base["avg_lat_g"] or 0),
                    "confidence":"repeated" if min(base["episode_count"],other["episode_count"])>=5 else "preliminary"})
        eligible=self.db.execute("SELECT COUNT(*) FROM samples WHERE quality_eligible=1").fetchone()[0]
        excluded=self.db.execute("SELECT COUNT(*) FROM samples WHERE quality_eligible=0").fetchone()[0]
        light_contacts=self.db.execute("SELECT COUNT(*) FROM samples WHERE quality_reason='light-contact sample'").fetchone()[0]
        hard_impacts=self.db.execute("SELECT COUNT(*) FROM samples WHERE quality_reason='hard-impact'").fetchone()[0]
        recovery_samples=self.db.execute("SELECT COUNT(*) FROM samples WHERE quality_reason='post-impact recovery'").fetchone()[0]
        reason_rows=self.db.execute("SELECT quality_reason,COUNT(*) n FROM samples GROUP BY quality_reason").fetchall()
        quality_breakdown={str(r["quality_reason"] or "unknown"):int(r["n"]) for r in reason_rows}
        total_samples=eligible+excluded
        excluded_pct=(100.0*excluded/total_samples) if total_samples else 0.0
        total_episodes=self.db.execute("SELECT COUNT(DISTINCT episode_id) FROM samples WHERE quality_eligible=1 AND episode_id IS NOT NULL").fetchone()[0]
        qualified_episodes=sum(int(p["episode_count"]) for p in profiles)
        return {"eligible_samples":eligible,"excluded_samples":excluded,"excluded_percent":round(excluded_pct,1),
                "quality_breakdown":quality_breakdown,
                "light_contact_samples":light_contacts,"hard_impact_samples":hard_impacts,
                "impact_recovery_samples":recovery_samples,
                "profiles":profiles,"comparisons":comparisons,
                "qualified_episodes":qualified_episodes,"candidate_episodes":total_episodes,
                "short_episodes_excluded":max(0,total_episodes-qualified_episodes),
                "minimum_samples_per_episode":min_samples,"minimum_episode_span_seconds":min_span_s,
                "method":"one observation per qualified episode; matched by vehicle, mechanical package, Dyno profile, activity, input mode, input device, surface, map, track, area, race type, wetness, speed and steering bands",
                "warning":"Las diferencias son asociaciones observadas, no causalidad demostrada. Solo se comparan episodios con al menos 8 muestras válidas durante 0,6 s; en mundo abierto las condiciones se emparejan por zona y contexto disponible, no por geometría exacta de la curva."}


    def learning_coverage(self, vehicle_key=None, build_hash=None, profile=None):
        """Return compact per-slider coverage from configurations with qualified episodes.

        Coverage is a descriptive 25-bin scan of the normalized slider range
        [-1, 1]. It is not prediction confidence and does not imply every
        possible in-game value has been tested.
        """
        current=self.current_vehicle()
        if not vehicle_key and current.get("detected"):
            vehicle_key=current.get("vehicle_key")
        if not build_hash and current.get("detected") and current.get("vehicle_key")==vehicle_key:
            build_hash=current.get("build_hash")
        if not profile and current.get("detected") and current.get("vehicle_key")==vehicle_key:
            profile=current.get("profile")

        where=[]; args=[]
        if vehicle_key:
            where.append("v.vehicle_key=?"); args.append(vehicle_key)
        if build_hash:
            where.append("c.build_hash=?"); args.append(build_hash)
        if profile:
            where.append("c.profile=?"); args.append(profile)
        where_sql=(" AND "+" AND ".join(where)) if where else ""
        rows=self.db.execute("""
          WITH qualified AS (
            SELECT s.episode_id,s.config_id,COUNT(*) sample_count,
                   MIN(s.received_at) first_sample,MAX(s.received_at) last_sample
            FROM samples s
            WHERE s.quality_eligible=1 AND s.episode_id IS NOT NULL
              AND s.activity NOT IN ('impact','airborne/contact','stopped')
            GROUP BY s.episode_id,s.config_id
            HAVING COUNT(*)>=8 AND MAX(s.received_at)-MIN(s.received_at)>=0.60
          )
          SELECT v.vehicle_key,v.model,v.display_name,c.id config_id,c.build_hash,c.profile,
                 c.sliders_json,COUNT(DISTINCT q.episode_id) episode_count,
                 MAX(q.last_sample) last_seen
          FROM qualified q JOIN configs c ON c.id=q.config_id
          JOIN vehicles v ON v.id=c.vehicle_id
          WHERE 1=1 """+where_sql+"""
          GROUP BY c.id
          ORDER BY last_seen DESC
          LIMIT 2000
        """,args).fetchall()

        scope_fallback=False
        if not rows and vehicle_key and (build_hash or profile):
            # A new game build or Dyno profile must not make the learning page
            # appear empty when this same vehicle already has qualified history.
            # Keep vehicle identity strict; never mix data from other cars.
            rows=self.db.execute("""
              WITH qualified AS (
                SELECT s.episode_id,s.config_id,COUNT(*) sample_count,
                       MIN(s.received_at) first_sample,MAX(s.received_at) last_sample
                FROM samples s
                WHERE s.quality_eligible=1 AND s.episode_id IS NOT NULL
                  AND s.activity NOT IN ('impact','airborne/contact','stopped')
                GROUP BY s.episode_id,s.config_id
                HAVING COUNT(*)>=8 AND MAX(s.received_at)-MIN(s.received_at)>=0.60
              )
              SELECT v.vehicle_key,v.model,v.display_name,c.id config_id,c.build_hash,c.profile,
                     c.sliders_json,COUNT(DISTINCT q.episode_id) episode_count,
                     MAX(q.last_sample) last_seen
              FROM qualified q JOIN configs c ON c.id=q.config_id
              JOIN vehicles v ON v.id=c.vehicle_id
              WHERE v.vehicle_key=?
              GROUP BY c.id ORDER BY last_seen DESC LIMIT 2000
            """,(vehicle_key,)).fetchall()
            scope_fallback=bool(rows)
        if not rows:
            diagnostic_args=[]; diagnostic_where=""
            if vehicle_key:
                diagnostic_where=" AND v.vehicle_key=?";diagnostic_args=[vehicle_key]
            diagnostic=self.db.execute("""
              SELECT COUNT(*) eligible_samples,
                     COUNT(DISTINCT s.episode_id) candidate_episodes
              FROM samples s JOIN configs c ON c.id=s.config_id
              JOIN vehicles v ON v.id=c.vehicle_id
              WHERE s.quality_eligible=1 AND s.episode_id IS NOT NULL
            """+diagnostic_where,diagnostic_args).fetchone()
            qualified_count=self.db.execute("""
              SELECT COUNT(*) FROM (
                SELECT s.episode_id,s.config_id
                FROM samples s JOIN configs c ON c.id=s.config_id
                JOIN vehicles v ON v.id=c.vehicle_id
                WHERE s.quality_eligible=1 AND s.episode_id IS NOT NULL
                  AND s.activity NOT IN ('impact','airborne/contact','stopped')
            """+diagnostic_where+"""
                GROUP BY s.episode_id,s.config_id
                HAVING COUNT(*)>=8 AND MAX(s.received_at)-MIN(s.received_at)>=0.60
              )
            """,diagnostic_args).fetchone()[0]
            return {"available":False,"reason":"No hay episodios aptos en el historial de este vehículo. El diagnóstico indica si faltan muestras elegibles o si los episodios no alcanzan el mínimo de duración/muestras.",
                    "vehicle_key":vehicle_key,"build_hash":build_hash,"profile":profile,"parameters":[],
                    "eligible_samples":int(diagnostic["eligible_samples"] or 0),
                    "candidate_episodes":int(diagnostic["candidate_episodes"] or 0),
                    "qualified_episodes":int(qualified_count or 0),
                    "qualification_rule":"Al menos 8 muestras elegibles durante 0,60 segundos por episodio y configuración."}
        selected=rows[0]
        selected_key=(selected["vehicle_key"],selected["build_hash"],selected["profile"])
        parameters={}
        total_episodes=0
        config_count=0
        for row in rows:
            if (row["vehicle_key"],row["build_hash"],row["profile"])!=selected_key:
                continue
            config_count+=1
            total_episodes+=int(row["episode_count"] or 0)
            try: sliders=json.loads(row["sliders_json"] or "{}")
            except (TypeError,ValueError): sliders={}
            if not isinstance(sliders,dict): continue
            for key,value in sliders.items():
                values=value if isinstance(value,list) else [value]
                for index,item in enumerate(values):
                    number=self._num(item)
                    if number is None or number < -1.0001 or number > 1.0001: continue
                    param_key=f"{key}.{index}" if isinstance(value,list) else str(key)
                    entry=parameters.setdefault(param_key,{"key":param_key,"bins":set(),"values":set(),
                        "episode_count":0,"config_ids":set()})
                    bin_index=min(24,max(0,int(math.floor((number+1.0)/2.0*25))))
                    entry["bins"].add(bin_index)
                    entry["values"].add(round(number,3))
                    entry["config_ids"].add(int(row["config_id"]))
                    entry["episode_count"]+=int(row["episode_count"] or 0)

        output=[]
        for key,entry in parameters.items():
            observed=sorted(entry["bins"])
            missing=[i for i in range(25) if i not in entry["bins"]]
            output.append({
                "key":key,"observed_bins":len(observed),"total_bins":25,
                "coverage_percent":round(len(observed)/25*100,1),
                "observed_values":sorted(entry["values"]),
                "pending_values":[round(-1.0+(i+.5)*2.0/25,2) for i in missing],
                "episode_count":entry["episode_count"],
                "configuration_count":len(entry["config_ids"]),
                "confidence_percent":None,
                "confidence_status":"unvalidated"
            })
        output.sort(key=lambda item:(item["key"]))
        return {"available":bool(output),"vehicle_key":selected["vehicle_key"],
                "vehicle":selected["display_name"] or selected["model"],
                "build_hash":selected["build_hash"],"profile":selected["profile"],
                "qualified_episodes":total_episodes,"configurations":config_count,
                "parameters":output,
                "coverage_method":"25 reference bins across normalized slider range [-1, 1], based only on configurations with at least one qualified episode",
                "scope_fallback":scope_fallback,
                "scope_note":"Se amplió el historial al mismo vehículo porque el paquete mecánico o el perfil actual no tenía episodios aptos." if scope_fallback else None,
                "confidence_note":"No calibrated parameter-specific prediction model is available yet; confidence is intentionally not represented as a percentage."}

    def learning_diagnostics(self):
        eligible=int(self.db.execute("SELECT COUNT(*) FROM samples WHERE quality_eligible=1").fetchone()[0])
        excluded=int(self.db.execute("SELECT COUNT(*) FROM samples WHERE quality_eligible=0").fetchone()[0])
        light=int(self.db.execute("SELECT COUNT(*) FROM samples WHERE quality_reason='light-contact sample'").fetchone()[0])
        hard=int(self.db.execute("SELECT COUNT(*) FROM samples WHERE quality_reason='hard-impact'").fetchone()[0])
        recovery=int(self.db.execute("SELECT COUNT(*) FROM samples WHERE quality_reason='post-impact recovery'").fetchone()[0])
        candidate=int(self.db.execute("SELECT COUNT(DISTINCT episode_id) FROM samples WHERE quality_eligible=1 AND episode_id IS NOT NULL").fetchone()[0])
        qualified=int(self.db.execute("""
          SELECT COUNT(*) FROM (
            SELECT s.episode_id,s.config_id
            FROM samples s
            WHERE s.quality_eligible=1 AND s.episode_id IS NOT NULL
              AND s.activity NOT IN ('impact','airborne/contact','stopped')
            GROUP BY s.episode_id,s.config_id
            HAVING COUNT(*)>=8 AND MAX(s.received_at)-MIN(s.received_at)>=0.60
          )
        """).fetchone()[0])
        return {"eligible_samples":eligible,"excluded_samples":excluded,
                "excluded_percent":round(100*excluded/max(1,eligible+excluded),1),
                "light_contact_samples":light,"hard_impact_samples":hard,
                "impact_recovery_samples":recovery,"qualified_episodes":qualified,
                "short_episodes_excluded":max(0,candidate-qualified)}

    def interaction_report(self, vehicle_key=None, sample_limit=25000):
        """Analyze every historical vehicle, defaulting to the most recently used.

        The vehicle list comes from stored identities. Build/profile contexts are
        kept separate internally; no manually maintained profile selector exists.
        """
        vehicle_rows = self.db.execute("""
            SELECT v.vehicle_key, v.model, COALESCE(v.display_name,v.model) AS display_name,
                   MAX(s.received_at) AS last_seen, COUNT(s.id) AS sample_count
            FROM vehicles v JOIN configs c ON c.vehicle_id=v.id
            JOIN samples s ON s.config_id=c.id
            GROUP BY v.id ORDER BY last_seen DESC
        """).fetchall()
        vehicles = [dict(row) for row in vehicle_rows]
        if not vehicles:
            return {"available": False, "reason": "Todavía no hay vehículos con muestras guardadas.",
                    "vehicles": [], "selected_vehicle_key": None}
        current = self.current_vehicle()
        selected_key = vehicle_key or (current.get("vehicle_key") if current.get("detected") else None)
        selected_key = selected_key or vehicles[0]["vehicle_key"]
        selected = next((item for item in vehicles if item["vehicle_key"] == selected_key), None)
        if selected is None:
            return {"available": False, "reason": "Ese vehículo ya no aparece en los registros disponibles.",
                    "vehicles": vehicles, "selected_vehicle_key": None}
        vehicle_id = self.db.execute(
            "SELECT id FROM vehicles WHERE vehicle_key=?", (selected_key,)
        ).fetchone()["id"]
        scope_rows = self.db.execute("""
            SELECT c.build_hash, c.profile, MAX(s.speed_kmh) AS max_speed, COUNT(s.id) AS stored_count
            FROM samples s JOIN configs c ON c.id=s.config_id WHERE c.vehicle_id=?
            GROUP BY c.build_hash,c.profile ORDER BY MAX(s.received_at) DESC
        """, (vehicle_id,)).fetchall()
        sample_rows = self.db.execute("""
            SELECT * FROM (
                SELECT s.id, s.episode_id, s.received_at, s.speed_kmh,
                       s.steer, s.throttle, s.brake, s.handbrake, s.clutch,
                       s.steer_angle_deg, s.slip_angle_deg, s.yaw_rate_dps,
                       s.lat_g, s.front_slip_lat, s.rear_slip_lat,
                       s.surface, s.input_device, s.quality_eligible, s.quality_reason,
                       c.config_hash, c.build_hash, c.profile
                FROM samples s JOIN configs c ON c.id=s.config_id
                WHERE c.vehicle_id=? ORDER BY s.received_at DESC LIMIT ?
            ) ORDER BY received_at ASC
        """, (vehicle_id, int(sample_limit))).fetchall()
        samples = [dict(row) for row in sample_rows]
        by_scope = {}
        for sample in samples:
            key = (sample.get("build_hash") or "legacy-unknown", sample.get("profile") or "unknown")
            by_scope.setdefault(key, []).append(sample)
        all_groups, all_windows, scopes = [], [], []
        quality = {}
        for sample in samples:
            reason = sample.get("quality_reason") or "unknown"
            quality[reason] = quality.get(reason, 0) + 1
        analyzed_count = missing_speed_count = 0
        for scope_row in scope_rows:
            build_hash = scope_row["build_hash"] or "legacy-unknown"
            profile = scope_row["profile"] or "unknown"
            scope_samples = by_scope.get((build_hash, profile), [])
            reference_speed = self._num(scope_row["max_speed"])
            scope_info = {
                "build_hash": build_hash, "profile": profile,
                "reference_speed_kmh": reference_speed,
                "reference_source": "maximum_observed_in_database",
                "stored_sample_count": int(scope_row["stored_count"] or 0),
                "analyzed_sample_count": len(scope_samples),
                "truncated": int(scope_row["stored_count"] or 0) > len(scope_samples),
            }
            if reference_speed is None or reference_speed <= 0 or not scope_samples:
                scopes.append(scope_info)
                continue
            summary = summarize_interactions(scope_samples, reference_speed, micro_fraction=1/20)
            windows = segment_interaction_windows(scope_samples, reference_speed, micro_fraction=1/20)
            for group in summary["groups"]:
                group["build_hash"], group["profile"] = build_hash, profile
                all_groups.append(group)
            for window in windows:
                window["build_hash"], window["profile"] = build_hash, profile
                all_windows.append(window)
            analyzed_count += summary["analyzed_sample_count"]
            missing_speed_count += summary["missing_speed_sample_count"]
            scope_info["group_count"], scope_info["window_count"] = summary["group_count"], len(windows)
            scopes.append(scope_info)
        all_groups.sort(key=lambda group: group["sample_count"], reverse=True)
        all_windows.sort(key=lambda window: window["start_at"] if window["start_at"] is not None else float("-inf"))
        episode_count = len({row["episode_id"] for row in samples if row.get("episode_id") is not None})
        stored_count = int(selected["sample_count"] or 0)
        return {
            "available": bool(all_groups),
            "reason": None if all_groups else "Este vehículo todavía no tiene muestras con velocidad válida.",
            "vehicles": vehicles, "selected_vehicle_key": selected_key,
            "vehicle": selected["display_name"], "vehicle_model": selected["model"],
            "vehicle_key": selected_key, "scope_key": selected_key,
            "scope_count": len(scopes), "scopes": scopes,
            "reference_speed_kmh": scopes[0]["reference_speed_kmh"] if len(scopes) == 1 else None,
            "reference_source": "maximum_observed_in_database_per_build_and_profile",
            "stored_scope_sample_count": stored_count, "analyzed_sample_count": len(samples),
            "truncated": stored_count > len(samples), "episode_count": episode_count,
            "window_count": len(all_windows), "displayed_window_count": min(250, len(all_windows)),
            "analysis_layers": {
                "instantaneous": sum(1 for window in all_windows if window.get("analysis_layer") == "instantaneous"),
                "prolonged": sum(1 for window in all_windows if window.get("analysis_layer") == "prolonged"),
                "fragments_retained": sum(1 for window in all_windows if window.get("is_fragment")),
                "boundary_seconds": 10.0
            },
            "quality_breakdown": quality,
            "summary": {
                "method": "observed control combinations grouped by vehicle build/profile, relative speed, surface and input device",
                "captured_sample_count": len(samples), "analyzed_sample_count": analyzed_count,
                "missing_speed_sample_count": missing_speed_count,
                "group_count": len(all_groups), "groups": all_groups,
                "limitations": [
                    "These are observational summaries, not causal effects of a tuning parameter.",
                    "Frames are not independent tests; episode IDs count as distinct evidence units.",
                    "Build/profile scopes and configurations remain separate.",
                    "Speed bands and control changes are tracked inside temporal windows, not used to split a maneuver automatically.",
                    "High slip and yaw are retained and described, not rejected as unstable.",
                    "Prediction confidence is intentionally not calculated by this module.",
                ],
            },
            "windows": all_windows[-250:],
            "warning": "La referencia de velocidad es el máximo observado en cada paquete/perfil de este vehículo; no es su velocidad máxima física verificada. Los grupos son observacionales, no predicciones ni pruebas causales.",
        }

    def backup_now(self):
        stamp=datetime.now().strftime("%Y%m%d-%H%M%S")
        target=BACKUP_DIR/f"manual-{stamp}.sqlite3"
        dst=sqlite3.connect(target); self.db.backup(dst); dst.close()
        return str(target)

STORE=Store()
_BENCH_DATA_CACHE = {}

class Handler(BaseHTTPRequestHandler):
    server_version=f"NFSU2Engineering/{APP_VERSION}"
    def log_message(self, fmt, *args): logging.info("%s - %s", self.address_string(), fmt%args)
    def _trusted_host(self):
        return self.headers.get("Host", "").lower() == f"{HOST}:{self.server.server_port}"
    def _trusted_extension(self):
        return self.headers.get("Origin") == EXTENSION_ORIGIN
    def _trusted_local_page(self):
        local_origin = f"http://{HOST}:{self.server.server_port}"
        origin = self.headers.get("Origin")
        if origin is not None:
            return origin == local_origin
        if self.headers.get("Sec-Fetch-Site") != "same-origin":
            return False
        referer = urlparse(self.headers.get("Referer", ""))
        return (
            referer.scheme == "http"
            and referer.netloc.lower() == f"{HOST}:{self.server.server_port}".lower()
        )
    def _json(self, code, obj):
        raw=json.dumps(obj,ensure_ascii=False,default=str).encode("utf-8")
        self.send_response(code); self.send_header("Content-Type","application/json; charset=utf-8"); self.send_header("Content-Length",str(len(raw))); self.send_header("Cache-Control","no-store")
        if self.headers.get("Origin") == EXTENSION_ORIGIN:
            self.send_header("Access-Control-Allow-Origin", EXTENSION_ORIGIN); self.send_header("Vary", "Origin")
        try:
            self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # A browser tab, fetch request, or local client may close while a
            # response is being sent. This is not a service failure.
            return
        except OSError as exc:
            # Windows reports an aborted/reset client socket with these
            # WinError values. Suppress only expected disconnects.
            if getattr(exc, "winerror", None) in (10053, 10054, 10038):
                return
            raise
    def do_GET(self):
        path=urlparse(self.path).path
        # Exact Host validation blocks requests addressed through a rebinding domain.
        if not self._trusted_host():
            return self._json(403,{"error":"trusted local host required"})
        if path=="/api/pairing":
            if not self._trusted_local_page(): return self._json(403,{"error":"local dashboard required"})
            return self._json(200,{"code":AUTH.current_code(),"expires_in":AUTH.expires_in})
        if path=="/api/health":
            # The extension popup needs this minimal status endpoint.
            if not (self._trusted_local_page() or self._trusted_extension()):
                return self._json(403,{"error":"trusted local origin required"})
            return self._json(200,{"ok":True,"app":APP_NAME,"version":APP_VERSION,"paired":AUTH.tokens.paired,"time":time.time()})
        # Default-deny all other API GETs unless they come from the dashboard.
        if path.startswith("/api/") and not self._trusted_local_page():
            return self._json(403,{"error":"local dashboard required"})
        if path=="/api/summary": return self._json(200,STORE.summary())
        if path=="/api/sessions": return self._json(200,STORE.list_sessions())
        if path=="/api/configs": return self._json(200,STORE.list_configs())
        if path=="/api/episodes": return self._json(200,STORE.list_episodes())
        if path=="/api/current": return self._json(200,STORE.current_vehicle())
        if path=="/api/maps": return self._json(200,STORE.list_maps())
        if path=="/api/runs":
            query=parse_qs(urlparse(self.path).query)
            filters={}
            if "q" in query: filters["q"]=query["q"][0]
            if "min_duration" in query: filters["min_duration"]=query["min_duration"][0]
            if "max_duration" in query: filters["max_duration"]=query["max_duration"][0]
            if "from" in query: filters["from_ts"]=query["from"][0]
            if "to" in query: filters["to_ts"]=query["to"][0]
            return self._json(200,STORE.list_drive_runs(filters))
        if path=="/api/run":
            try: run_id=int((parse_qs(urlparse(self.path).query).get("id") or ["0"])[0])
            except Exception: run_id=0
            detail=STORE.drive_run_detail(run_id)
            return self._json(200,detail) if detail else self._json(404,{"error":"run not found"})
        if path=="/api/learning/profiles":
            query=parse_qs(urlparse(self.path).query)
            current=STORE.current_vehicle()
            vehicle_key=(query.get("vehicle_key") or [current.get("vehicle_key")])[0]
            if not vehicle_key:
                return self._json(200,{"available":False,"reason":"Esperando un vehículo detectado."})
            build_hash=(query.get("build_hash") or [current.get("build_hash") if current.get("vehicle_key")==vehicle_key else None])[0]
            profile=(query.get("profile") or [current.get("profile") if current.get("vehicle_key")==vehicle_key else None])[0]
            if not build_hash or not profile:
                return self._json(200,{"available":False,"reason":"Se necesita un paquete mecánico y perfil Dyno identificados."})
            configs=STORE.db.execute("""SELECT c.id,c.config_hash,c.build_hash,c.profile,c.sliders_json,
                       v.mass FROM configs c JOIN vehicles v ON v.id=c.vehicle_id
                WHERE v.vehicle_key=? AND c.build_hash=? AND c.profile=?
                ORDER BY c.last_seen DESC LIMIT 2000""",
                (vehicle_key,build_hash,profile)).fetchall()
            samples=STORE.db.execute("""SELECT * FROM (
                    SELECT s.config_id,s.episode_id,s.received_at,s.quality_eligible,s.quality_reason,
                           s.activity,s.speed_kmh,s.throttle,s.brake,s.handbrake,s.steer_angle_deg,
                           s.slip_angle_deg,s.yaw_rate_dps,s.lat_g,s.lon_g,s.front_slip_lat,
                           s.rear_slip_lat,s.front_slip_long,s.rear_slip_long,
                           s.front_grip,s.rear_grip,s.front_susp,s.rear_susp,
                           s.roll_rate_dps,s.pitch_rate_dps,s.airborne,s.ground_count
                    FROM samples s JOIN configs c ON c.id=s.config_id
                    JOIN vehicles v ON v.id=c.vehicle_id
                    WHERE v.vehicle_key=? AND c.build_hash=? AND c.profile=?
                    ORDER BY s.received_at DESC LIMIT 200000
                ) ORDER BY received_at ASC""",(vehicle_key,build_hash,profile)).fetchall()
            total=STORE.db.execute("""SELECT COUNT(*) FROM samples s
                JOIN configs c ON c.id=s.config_id JOIN vehicles v ON v.id=c.vehicle_id
                WHERE v.vehicle_key=? AND c.build_hash=? AND c.profile=?""",
                (vehicle_key,build_hash,profile)).fetchone()[0]
            mass=current.get("mass") if current.get("vehicle_key")==vehicle_key else (configs[0]["mass"] if configs else None)
            result=summarize_response_profiles([dict(row) for row in configs],
                [dict(row) for row in samples],mass)
            result.update({"vehicle_key":vehicle_key,"build_hash":build_hash,"profile":profile,
                           "raw_samples":int(total or 0),"samples_loaded":len(samples),
                           "truncated":int(total or 0)>len(samples),
                           "vehicle_model":current.get("model") if current.get("vehicle_key")==vehicle_key else None})
            return self._json(200,result)
        if path=="/api/learning/coverage":
            query=parse_qs(urlparse(self.path).query)
            return self._json(200,STORE.learning_coverage(
                vehicle_key=(query.get("vehicle_key") or [None])[0],
                build_hash=(query.get("build_hash") or [None])[0],
                profile=(query.get("profile") or [None])[0]))
        if path=="/api/learning/diagnostics":
            return self._json(200,STORE.learning_diagnostics())
        if path=="/api/learning": return self._json(200,STORE.learning_report())
        if path=="/api/interactions":
            vehicle_key=(parse_qs(urlparse(self.path).query).get("vehicle_key") or [None])[0]
            return self._json(200,STORE.interaction_report(vehicle_key=vehicle_key))
        if path=="/api/changes":
            rows=STORE.db.execute("SELECT ch.*,v.model,old.profile old_profile,new.profile new_profile FROM config_changes ch JOIN vehicles v ON v.id=ch.vehicle_id LEFT JOIN configs old ON old.id=ch.old_config_id JOIN configs new ON new.id=ch.new_config_id ORDER BY changed_at DESC LIMIT 100").fetchall()
            out=[]
            for r in rows:
                d=dict(r); d["changed_keys"]=json.loads(d.pop("changed_keys_json","[]")); out.append(d)
            return self._json(200,out)
        if path=="/" or path=="/index.html":
            f=STATIC_DIR/"index.html"
            if not f.exists(): return self._json(503,{"error":"Dashboard not installed"})
            data=f.read_bytes(); self.send_response(200); self.send_header("Content-Type","text/html; charset=utf-8"); self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data); return
        if path.startswith("/assets/"):
            name=Path(path).name; f=STATIC_DIR/name
            if f.exists() and f.is_file():
                data=f.read_bytes(); self.send_response(200); self.send_header("Content-Type", "text/javascript; charset=utf-8" if f.suffix==".js" else "image/svg+xml; charset=utf-8" if f.suffix==".svg" else "text/css; charset=utf-8"); self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data); return
        return self._json(404,{"error":"not found"})
    def do_POST(self):
        path=urlparse(self.path).path
        if path=="/api/bench/predict":
            if not self._trusted_host() or not self._trusted_local_page():
                return self._json(403,{"error":"local dashboard required"})
            try:
                length=int(self.headers.get("Content-Length","0"))
                if length<=0 or length>32768: return self._json(413,{"error":"invalid payload size"})
                body=json.loads(self.rfile.read(length))
                if not isinstance(body,dict) or not isinstance(body.get("proposed"),dict):
                    return self._json(400,{"error":"proposed slider object required"})
                current=STORE.current_vehicle()
                if not current.get("detected") or not current.get("baseline"):
                    return self._json(409,{"error":"Se necesita un vehículo detectado y un Default confirmado."})

                # Load this vehicle's history independently of the current package/profile.
                # Descriptive telemetry can survive package/profile changes; causal
                # comparisons remain strictly scoped to the exact current package/profile.
                cache_key=("vehicle-history",current["vehicle_key"])
                cached=_BENCH_DATA_CACHE.get(cache_key)
                if cached and time.time()-cached["loaded_at"]<5:
                    config_rows,sample_rows,history_counts=cached["configs"],cached["samples"],cached["counts"]
                else:
                    config_rows=STORE.db.execute("""SELECT c.id,c.config_hash,c.build_hash,c.profile,
                               c.sliders_json,c.last_seen
                        FROM configs c JOIN vehicles v ON v.id=c.vehicle_id
                        WHERE v.vehicle_key=?
                        ORDER BY c.last_seen DESC LIMIT 2000""",
                        (current["vehicle_key"],)).fetchall()
                    sample_rows=STORE.db.execute("""SELECT * FROM (
                        SELECT s.config_id,s.episode_id,s.received_at,s.activity,s.speed_kmh,
                               s.throttle,s.brake,s.steer_angle_deg,s.slip_angle_deg,s.yaw_rate_dps,
                               s.pitch_rate_dps,s.roll_rate_dps,s.lat_g,s.lon_g,
                               s.front_slip_lat,s.rear_slip_lat,s.front_slip_long,s.rear_slip_long,
                               s.front_grip,s.rear_grip,s.front_susp,s.rear_susp,s.ground_count,
                               s.surface,s.input_device,s.map,s.quality_eligible,s.quality_reason,
                               c.config_hash,c.build_hash,c.profile
                        FROM samples s JOIN configs c ON c.id=s.config_id
                        JOIN vehicles v ON v.id=c.vehicle_id
                        WHERE v.vehicle_key=? AND s.quality_eligible=1
                          AND s.episode_id IS NOT NULL
                          AND s.activity NOT IN ('impact','airborne/contact','stopped')
                        ORDER BY s.received_at DESC LIMIT 200000
                    ) ORDER BY received_at ASC""",(current["vehicle_key"],)).fetchall()
                    config_rows=[dict(row) for row in config_rows]
                    sample_rows=[dict(row) for row in sample_rows]
                    counts_row=STORE.db.execute("""SELECT COUNT(*) raw_samples,
                        SUM(CASE WHEN s.quality_eligible=1 THEN 1 ELSE 0 END) eligible_samples,
                        SUM(CASE WHEN s.quality_eligible=1 AND s.episode_id IS NOT NULL
                            AND s.activity NOT IN ('impact','airborne/contact','stopped') THEN 1 ELSE 0 END) training_samples,
                        COUNT(DISTINCT s.config_id) configurations
                        FROM samples s JOIN configs c ON c.id=s.config_id
                        JOIN vehicles v ON v.id=c.vehicle_id
                        WHERE v.vehicle_key=?""",(current["vehicle_key"],)).fetchone()
                    history_counts={key:int(counts_row[key] or 0) for key in
                                    ("raw_samples","eligible_samples","training_samples","configurations")}
                    quality_rows=STORE.db.execute("""SELECT COALESCE(NULLIF(s.quality_reason,''),'sin motivo') reason,
                               COUNT(*) total,
                               SUM(CASE WHEN s.quality_eligible=1 THEN 1 ELSE 0 END) eligible
                        FROM samples s JOIN configs c ON c.id=s.config_id
                        JOIN vehicles v ON v.id=c.vehicle_id
                        WHERE v.vehicle_key=? GROUP BY COALESCE(NULLIF(s.quality_reason,''),'sin motivo')
                        ORDER BY total DESC""",(current["vehicle_key"],)).fetchall()
                    quality_breakdown=[{"reason":row["reason"],"total":int(row["total"] or 0),
                                        "eligible":int(row["eligible"] or 0)} for row in quality_rows]
                    _BENCH_DATA_CACHE.clear()
                    _BENCH_DATA_CACHE[cache_key]={"loaded_at":time.time(),"configs":config_rows,
                                                  "samples":sample_rows,"counts":history_counts,
                                                  "quality":quality_breakdown}
                quality_breakdown=cached["quality"] if cached and time.time()-cached["loaded_at"]<5 else quality_breakdown

                current_configs=[row for row in config_rows
                    if row.get("build_hash")==current.get("build_hash")
                    and row.get("profile")==current.get("profile")]
                current_ids={int(row["id"]) for row in current_configs}
                current_samples=[row for row in sample_rows
                    if int(row.get("config_id") or -1) in current_ids]
                scope_where="""v.vehicle_key=? AND c.build_hash=? AND c.profile=?"""
                scope_args=(current["vehicle_key"],current.get("build_hash"),current.get("profile"))
                scope_counts=STORE.db.execute("""SELECT COUNT(*) raw_samples,
                        SUM(CASE WHEN s.quality_eligible=1 THEN 1 ELSE 0 END) eligible_samples,
                        SUM(CASE WHEN s.quality_eligible=1 AND s.episode_id IS NOT NULL
                            AND s.activity NOT IN ('impact','airborne/contact','stopped') THEN 1 ELSE 0 END) training_samples,
                        COUNT(DISTINCT s.config_id) configurations
                    FROM samples s JOIN configs c ON c.id=s.config_id
                    JOIN vehicles v ON v.id=c.vehicle_id WHERE """+scope_where,scope_args).fetchone()
                scope_quality_rows=STORE.db.execute("""SELECT COALESCE(NULLIF(s.quality_reason,''),'sin motivo') reason,
                        COUNT(*) total,
                        SUM(CASE WHEN s.quality_eligible=1 THEN 1 ELSE 0 END) eligible
                    FROM samples s JOIN configs c ON c.id=s.config_id
                    JOIN vehicles v ON v.id=c.vehicle_id WHERE """+scope_where+"""
                    GROUP BY COALESCE(NULLIF(s.quality_reason,''),'sin motivo')
                    ORDER BY total DESC""",scope_args).fetchall()
                scope_quality=[{"reason":row["reason"],"total":int(row["total"] or 0),
                                "eligible":int(row["eligible"] or 0)} for row in scope_quality_rows]
                scope_episode_groups=STORE.db.execute("""SELECT s.config_id,s.episode_id,s.activity,
                        COALESCE(s.surface,'unknown') surface,COALESCE(s.input_device,'unknown') input_device,
                        COALESCE(s.map,'unknown') map,COUNT(*) sample_count,
                        MIN(s.received_at) first_at,MAX(s.received_at) last_at
                    FROM samples s JOIN configs c ON c.id=s.config_id
                    JOIN vehicles v ON v.id=c.vehicle_id WHERE """+scope_where+"""
                      AND s.quality_eligible=1 AND s.episode_id IS NOT NULL
                      AND s.activity NOT IN ('impact','airborne/contact','stopped')
                    GROUP BY s.config_id,s.episode_id,s.activity,surface,input_device,map""",
                    scope_args).fetchall()
                episode_diagnostics=summarize_episode_qualification([dict(row) for row in scope_episode_groups])
                # Expose the exact identity used for this query and every recorded
                # package/profile scope for this vehicle. This is diagnostic only:
                # it never broadens the causal comparison scope.
                scope_identity_rows=STORE.db.execute("""SELECT c.build_hash,c.profile,
                        COUNT(DISTINCT c.id) configurations,COUNT(s.id) raw_samples,
                        SUM(CASE WHEN s.quality_eligible=1 THEN 1 ELSE 0 END) eligible_samples,
                        SUM(CASE WHEN s.quality_eligible=1 AND s.episode_id IS NOT NULL
                            AND s.activity NOT IN ('impact','airborne/contact','stopped') THEN 1 ELSE 0 END) training_samples,
                        MAX(s.received_at) latest_sample_at,MAX(c.last_seen) latest_config_at
                    FROM configs c JOIN vehicles v ON v.id=c.vehicle_id
                    LEFT JOIN samples s ON s.config_id=c.id
                    WHERE v.vehicle_key=?
                    GROUP BY c.build_hash,c.profile
                    ORDER BY latest_sample_at DESC,latest_config_at DESC""",
                    (current["vehicle_key"],)).fetchall()
                scope_identity=[]
                for row in scope_identity_rows:
                    scope_identity.append({
                        "build_hash":row["build_hash"],"profile":row["profile"],
                        "match":classify_scope_identity(current.get("build_hash"),current.get("profile"),
                                                        row["build_hash"],row["profile"]),
                        "configurations":int(row["configurations"] or 0),
                        "raw_samples":int(row["raw_samples"] or 0),
                        "eligible_samples":int(row["eligible_samples"] or 0),
                        "training_samples":int(row["training_samples"] or 0),
                        "latest_sample_at":row["latest_sample_at"],
                        "latest_config_at":row["latest_config_at"]})
                car_info=current.get("car_info") or {}
                upgrades=car_info.get("upgrades") or {}
                gears=car_info.get("gears")
                gear_ratios=car_info.get("gearRatios")
                baseline=current["baseline"]
                # Evaluate the proposal from the settings detected on the car now.
                # The saved Default is a separate historical reference for the UI;
                # it must not contaminate Actual -> Proposed or block learning merely
                # because that reference belongs to an older mechanical package.
                compatible=(baseline.get("build_compatible") is not False
                            and baseline.get("profile_compatible") is not False)
                result=predict_effects(
                    current_configs,current_samples,
                    current.get("sliders") or {},body["proposed"])
                result["capture_identity"]={
                    "vehicle_key":current.get("vehicle_key"),
                    "config_id":current.get("config_id"),
                    "source":current.get("source"),
                    "build_hash":current.get("build_hash"),
                    "profile":current.get("profile"),
                    "components":{
                        "drivetrain_present":bool(car_info.get("drivetrain")),
                        "upgrades_count":len(upgrades) if isinstance(upgrades,(dict,list)) else 0,
                        "gears_count":len(gears) if isinstance(gears,(dict,list)) else (1 if gears is not None else 0),
                        "gear_ratios_count":len(gear_ratios) if isinstance(gear_ratios,(dict,list)) else (1 if gear_ratios is not None else 0),
                        "mass_present":car_info.get("mass") is not None
                    },
                    "scopes":scope_identity
                }
                observed=summarize_observed_behavior(
                    config_rows,sample_rows,current.get("build_hash"),current.get("profile"))
                result["observed_behavior"]=observed
                result["scope"]={"vehicle_key":current["vehicle_key"],"build_hash":current["build_hash"],
                                 "profile":current["profile"],"baseline_id":baseline.get("id"),
                                 "baseline_compatible":compatible}
                result["sample_rows_used"]=len(current_samples)
                result["raw_samples_total"]=history_counts["raw_samples"]
                result["eligible_samples_total"]=history_counts["eligible_samples"]
                result["configurations_available"]=history_counts["configurations"]
                result["configurations_loaded"]=len(config_rows)
                result["current_scope_samples"]=int(scope_counts["raw_samples"] or 0)
                result["current_scope_eligible_samples"]=int(scope_counts["eligible_samples"] or 0)
                result["current_scope_training_samples"]=int(scope_counts["training_samples"] or 0)
                result["current_scope_configurations"]=int(scope_counts["configurations"] or 0)
                result["history_samples_loaded"]=len(sample_rows)
                result["quality_diagnostics"]={"vehicle":quality_breakdown,"current_scope":scope_quality,
                    "episode_qualification":episode_diagnostics,
                    "minimum_episode_samples":8,"minimum_episode_seconds":0.60,
                    "current_scope_raw_samples":int(scope_counts["raw_samples"] or 0),
                    "current_scope_eligible_samples":int(scope_counts["eligible_samples"] or 0),
                    "current_scope_training_samples":int(scope_counts["training_samples"] or 0)}
                result["training_cache_seconds"]=5
                result["truncated"]=history_counts["training_samples"]>len(sample_rows)
                result["configs_truncated"]=history_counts["configurations"]>len(config_rows)
                if not compatible:
                    mismatch=("otro perfil Dyno" if baseline.get("profile_compatible") is False
                              else "otro paquete mecánico")
                    result["note"]="El Default pertenece a "+mismatch+". No se estiman efectos entre paquetes/perfiles incompatibles. Se muestra por separado el comportamiento histórico observado del vehículo."
                elif not current_samples and sample_rows:
                    result["note"]="No hay muestras en el paquete y perfil actuales. El historial de otras configuraciones se conserva en comportamiento observado, pero no se usa para atribuir efectos a estos reglajes."
                elif not history_counts["raw_samples"]:
                    result["note"]="No hay muestras guardadas para este vehículo en esta base de datos."
                elif history_counts["raw_samples"] and not history_counts["eligible_samples"]:
                    result["note"]="Hay muestras guardadas para este vehículo, pero ninguna está marcada como elegible. Se debe revisar la clasificación de calidad y la generación de episodios."
                return self._json(200,result)
            except Exception as exc:
                logging.exception("Bench prediction failed")
                return self._json(400,{"error":str(exc)[:200]})
        if path=="/api/tuning-baseline":
            if not self._trusted_host() or not self._trusted_local_page():
                return self._json(403,{"error":"local dashboard required"})
            try:
                length=int(self.headers.get("Content-Length","0"))
                if length<=0 or length>4096: return self._json(413,{"error":"invalid payload size"})
                body=json.loads(self.rfile.read(length))
                if not isinstance(body,dict) or body.get("confirm")!="I_CONFIRM_FACTORY_DEFAULT":
                    return self._json(400,{"error":"explicit factory-default confirmation required"})
                if body.get("source_timestamp") is not None:
                    latest=STORE.db.execute("""SELECT config_id,received_at FROM (
                        SELECT config_id,received_at FROM samples
                        UNION ALL SELECT config_id,received_at FROM live_car_info WHERE id=1
                    ) ORDER BY received_at DESC LIMIT 1""").fetchone()
                    if (not latest or int(latest["config_id"])!=int(body.get("config_id") or -1)
                        or abs(float(latest["received_at"])-float(body["source_timestamp"]))>2
                        or time.time()-float(latest["received_at"])>30):
                        return self._json(409,{"error":"La lectura ya no es la configuración activa. Salí del Dyno, volvé al mundo y esperá una muestra reciente antes de cambiar el Default."})
                baseline=STORE.save_tuning_baseline(body.get("config_id"),replace_existing=body.get("replace") is True)
                return self._json(200,{"ok":True,"baseline":baseline})
            except ValueError as exc:
                return self._json(409,{"error":str(exc)})
            except Exception as exc:
                logging.exception("Tuning baseline save failed")
                return self._json(400,{"error":str(exc)[:200]})
        if path=="/api/backup":
            if not self._trusted_host() or not self._trusted_local_page():
                return self._json(403,{"error":"local dashboard required"})
            target=STORE.backup_now()
            return self._json(200,{"ok":True,"path":target})
        if path=="/api/pairing/regenerate":
            if not self._trusted_host() or self.headers.get("Origin") != f"http://{HOST}:{self.server.server_port}":
                return self._json(403,{"error":"local dashboard required"})
            code=AUTH.regenerate_code()
            return self._json(200,{"code":code,"expires_in":AUTH.expires_in})
        if path=="/api/pair":
            if not self._trusted_host() or not self._trusted_extension():
                return self._json(403,{"error":"extension origin required"})
            try:
                length=int(self.headers.get("Content-Length","0"))
                if length<=0 or length>4096: return self._json(413,{"error":"invalid payload size"})
                body=json.loads(self.rfile.read(length))
                if not isinstance(body,dict): return self._json(400,{"error":"invalid pairing request"})
                token=AUTH.pair(body.get("code"))
                return self._json(200,{"ok":True,"token":token}) if token else self._json(403,{"error":"invalid, expired, or used pairing code"})
            except Exception:
                logging.exception("Extension pairing failed")
                return self._json(400,{"error":"invalid pairing request"})
        if path not in ("/api/ingest","/api/route"): return self._json(404,{"error":"not found"})
        if not self._trusted_host() or not self._trusted_extension():
            return self._json(403,{"error":"extension origin required"})
        if not AUTH.tokens.accepts(self.headers.get("X-Bridge-Token")):
            return self._json(403,{"error":"invalid local bridge token"})
        try:
            length=int(self.headers.get("Content-Length","0"))
            if length<=0 or length>2_000_000: return self._json(413,{"error":"invalid payload size"})
            body=json.loads(self.rfile.read(length))
            if path=="/api/route":
                saved=STORE.store_route(body)
                return self._json(200,{"ok":True,"stored":saved})
            n=STORE.ingest(body)
            return self._json(200,{"ok":True,"stored":n,"received":len(body.get("samples") or [])})
        except Exception as exc:
            logging.exception("Ingest failed")
            return self._json(400,{"error":str(exc)[:300]})
    def do_OPTIONS(self):
        path=urlparse(self.path).path
        # The popup performs a cross-origin GET to the minimal health endpoint.
        # Chromium may preflight it when enforcing Private Network Access.
        if (
            path == "/api/health"
            and self._trusted_host()
            and self._trusted_extension()
            and self.headers.get("Access-Control-Request-Method") == "GET"
        ):
            requested_headers = {
                name.strip().lower()
                for name in self.headers.get("Access-Control-Request-Headers", "").split(",")
                if name.strip()
            }
            if requested_headers:
                return self._json(403,{"error":"request headers not allowed"})
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", EXTENSION_ORIGIN)
            self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
            self.send_header("Access-Control-Max-Age", "300")
            if self.headers.get("Access-Control-Request-Private-Network") == "true":
                self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Vary", "Origin")
            self.end_headers()
            return
        if (
            path not in ("/api/pair", "/api/ingest", "/api/route")
            or not self._trusted_host()
            or not self._trusted_extension()
            or self.headers.get("Access-Control-Request-Method") != "POST"
        ):
            return self._json(403,{"error":"extension origin required"})
        requested_headers={
            name.strip().lower()
            for name in self.headers.get("Access-Control-Request-Headers","").split(",")
            if name.strip()
        }
        if not requested_headers.issubset({"content-type","x-bridge-token"}):
            return self._json(403,{"error":"request headers not allowed"})
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin",EXTENSION_ORIGIN)
        self.send_header("Access-Control-Allow-Methods","POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers","Content-Type, X-Bridge-Token")
        self.send_header("Access-Control-Max-Age","300")
        if self.headers.get("Access-Control-Request-Private-Network") == "true":
            self.send_header("Access-Control-Allow-Private-Network","true")
        self.send_header("Vary","Origin")
        self.end_headers()

if __name__=="__main__":
    try:
        httpd=ThreadingHTTPServer((HOST,PORT),Handler)
        logging.info("Starting %s on http://%s:%s",APP_NAME,HOST,PORT)
        print(f"{APP_NAME} {APP_VERSION}")
        print(f"Base de datos: {DB_PATH}")
        print(f"Panel: http://{HOST}:{PORT}")
        print("Dejá esta ventana abierta mientras jugás. Ctrl+C para detener.")
        if "--no-browser" not in sys.argv:
            try: webbrowser.open(f"http://{HOST}:{PORT}")
            except Exception: pass
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt: pass
    except OSError as e:
        print(f"No se pudo iniciar el servicio: {e}")
        logging.exception("Server startup failed")
        input("Presioná Enter para cerrar...")
    finally:
        try: STORE.db.close()
        except Exception: pass
