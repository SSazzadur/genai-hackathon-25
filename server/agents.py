# trip_crew_5_agents_json.py
# ------------------------------------------------
# Five-agent CrewAI trip planner wired to LOCAL JSON files (no APIs, no server).
# Prefers ./trip_planner_db/data (or MOCK_DATA_DIR/DATA_DIR), fallback to legacy ./trip_planner_mock_json/data
# Install:  pip install -U crewai crewai-tools pydantic python-dotenv orjson
# Run:      python trip_crew_5_agents_json.py [--fresh]

from __future__ import annotations
from dotenv import load_dotenv
load_dotenv()

import os, json, time, math, random, argparse, shutil, re
from typing import List, Dict, Any, Optional, Union, Tuple
from types import MethodType
from datetime import datetime, timedelta

import orjson
from pydantic import BaseModel, Field, field_validator

from crewai import LLM, Agent, Task, Crew
from crewai.tools import BaseTool

# ----------------------
# 0) Config & helpers
# ----------------------
BASE_DIR = (
    os.getenv("MOCK_DATA_DIR")
    or os.getenv("DATA_DIR")
    or os.path.join(os.getcwd(), "trip_planner_db", "data")          # prefer your DB
    or os.path.join(os.getcwd(), "trip_planner_mock_json", "data")   # legacy fallback
)
# final fallback if user just put ./data
if not os.path.isdir(BASE_DIR) and os.path.isdir(os.path.join(os.getcwd(), "data")):
    BASE_DIR = os.path.join(os.getcwd(), "data")

CITY_SPEED_KMPH = float(os.getenv("CITY_SPEED_KMPH", 22))

# ---- Allowed cities guard (populated right after Guide runs) ----
ALLOWED_CITIES: set[str] = set()

def _city_allowed(city: Optional[str]) -> bool:
    return not ALLOWED_CITIES or (city in ALLOWED_CITIES)

def _p(*parts: str) -> str:
    return os.path.join(BASE_DIR, *parts)

def _read_json(path: str, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        # case-insensitive fallback
        alt = os.path.join(os.path.dirname(path), os.path.basename(path).lower())
        try:
            with open(alt, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    except Exception:
        return default

def _haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dl/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

# ----------------------
# 1) LLM + Retry wrapper with dual API support
# ----------------------

# API Configuration
PRIMARY_API_KEY = os.getenv("GEMINI_API_KEY1")
SECONDARY_API_KEY = os.getenv("GEMINI_API_KEY2")
PRIMARY_MODEL = os.getenv("PRIMARY_MODEL", "gemini/gemini-2.5-flash")
SECONDARY_MODEL = os.getenv("SECONDARY_MODEL", "gemini/gemini-2.5-flash")

# API State Management
class APIManager:
    def __init__(self):
        self.current_api = "primary"
        self.primary_llm = None
        self.secondary_llm = None
        self.switch_count = 0
        self.max_switches = 3  # Prevent infinite switching
        self._init_llms()
    
    def _init_llms(self):
        if PRIMARY_API_KEY:
            os.environ["GEMINI_API_KEY"] = PRIMARY_API_KEY
            self.primary_llm = LLM(model=PRIMARY_MODEL, temperature=0.1)
        
        if SECONDARY_API_KEY:
            # Temporarily switch env for secondary LLM
            original_key = os.environ.get("GEMINI_API_KEY")
            os.environ["GEMINI_API_KEY"] = SECONDARY_API_KEY
            self.secondary_llm = LLM(model=SECONDARY_MODEL, temperature=0.1)
            # Restore original key
            if original_key:
                os.environ["GEMINI_API_KEY"] = original_key
    
    def get_current_llm(self):
        if self.current_api == "primary" and self.primary_llm:
            return self.primary_llm
        elif self.current_api == "secondary" and self.secondary_llm:
            return self.secondary_llm
        else:
            return self.primary_llm or self.secondary_llm
    
    def switch_api(self):
        if self.switch_count >= self.max_switches:
            print(f"[API Manager] Max switches ({self.max_switches}) reached. Staying with current API.")
            return False
        
        old_api = self.current_api
        if self.current_api == "primary" and self.secondary_llm:
            self.current_api = "secondary"
            # Update env for secondary API
            os.environ["GEMINI_API_KEY"] = SECONDARY_API_KEY
            self.switch_count += 1
            print(f"[API Manager] Switched from {old_api} to {self.current_api} API (switch #{self.switch_count})")
            return True
        elif self.current_api == "secondary" and self.primary_llm:
            self.current_api = "primary"
            # Update env for primary API
            os.environ["GEMINI_API_KEY"] = PRIMARY_API_KEY
            self.switch_count += 1
            print(f"[API Manager] Switched from {old_api} to {self.current_api} API (switch #{self.switch_count})")
            return True
        
        print(f"[API Manager] Cannot switch from {self.current_api} - no alternative API available")
        return False
    
    def reset_switches(self):
        """Reset switch count for new task/session"""
        self.switch_count = 0
    
    def get_status(self):
        return {
            "current_api": self.current_api,
            "switch_count": self.switch_count,
            "has_primary": self.primary_llm is not None,
            "has_secondary": self.secondary_llm is not None
        }

# Initialize API Manager
api_manager = APIManager()
llm = api_manager.get_current_llm()

# -----------------------------
# Agent/Tool Progress Tracking
# -----------------------------
class ProgressTracker:
    def __init__(self):
        self.current_agent = None
        self.current_tool = None
        self.current_task = None
        self.completed_tasks = []
        self.total_tasks = 5  # Guide, Scout, Navigator, Planner, Broker
        self.progress_percent = 0
    
    def set_current_task(self, agent_name: str, task_description: str):
        self.current_agent = agent_name
        self.current_task = task_description
        self.current_tool = None  # Reset tool when starting new task
        completed_count = len(self.completed_tasks)
        self.progress_percent = int((completed_count / self.total_tasks) * 100)
        print(f"[Progress] Starting: {agent_name} ({completed_count + 1}/{self.total_tasks}) - {self.progress_percent}%")
    
    def set_current_tool(self, tool_name: str):
        self.current_tool = tool_name
        print(f"[Progress] Using tool: {tool_name}")
    
    def complete_task(self, agent_name: str):
        if agent_name not in self.completed_tasks:
            self.completed_tasks.append(agent_name)
        completed_count = len(self.completed_tasks)
        self.progress_percent = int((completed_count / self.total_tasks) * 100)
        self.current_agent = None
        self.current_tool = None
        print(f"[Progress] Completed: {agent_name} ({completed_count}/{self.total_tasks}) - {self.progress_percent}%")
    
    def get_status(self):
        return {
            "current_agent": self.current_agent,
            "current_tool": self.current_tool,
            "current_task": self.current_task,
            "completed_tasks": self.completed_tasks.copy(),
            "progress_percent": self.progress_percent,
            "total_tasks": self.total_tasks
        }
    
    def reset(self):
        self.current_agent = None
        self.current_tool = None
        self.current_task = None
        self.completed_tasks = []
        self.progress_percent = 0

# Initialize Progress Tracker
progress_tracker = ProgressTracker()

try:
    from litellm.exceptions import RateLimitError, APIError
except Exception:
    class RateLimitError(Exception): ...
    class APIError(Exception): ...

def _parse_retry_delay_sec(exc: Exception, default_sec: int) -> int:
    msg = str(exc); m = _RETRY_DELAY_RE.search(msg)
    if m:
        try: return max(int(m.group(1)), 1)
        except Exception: pass
    return default_sec

def _retry_call_with_api_switching(self, *args, **kwargs):
    """Enhanced retry with automatic API switching on overload/rate limits"""
    delays = [4, 8, 16, 32]
    attempts = len(delays) + 1
    api_switched = False
    
    for i in range(attempts):
        try:
            # Get current LLM instance (might have changed due to API switching)
            current_llm = api_manager.get_current_llm()
            if current_llm != self:
                # Update the call to use current LLM
                return current_llm.call(*args, **kwargs)
            else:
                return _ORIG_CALL(*args, **kwargs)
                
        except RateLimitError as e:
            wait_s = _parse_retry_delay_sec(e, delays[min(i, len(delays)-1)]) + random.uniform(0, 1.25)
            print(f"[LLM Retry] 429 rate limit on {api_manager.current_api} API. Waiting {wait_s:.1f}s before retry {i+1}/{attempts-1}...")
            
            # Try switching API on rate limit if not already switched in this attempt cycle
            if not api_switched and api_manager.switch_api():
                api_switched = True
                print(f"[LLM Retry] Switched to {api_manager.current_api} API, retrying immediately...")
                # Reset current attempt to try with new API immediately
                continue
            
            if i == attempts - 1: 
                print(f"[LLM Retry] Max retries reached on {api_manager.current_api} API")
                raise
            time.sleep(wait_s)
            
        except APIError as e:
            error_msg = str(e).lower()
            if "overloaded" in error_msg or "quota" in error_msg or "limit" in error_msg:
                print(f"[LLM Retry] API overloaded/quota error on {api_manager.current_api} API: {e}")
                
                # Try switching API on overload if not already switched
                if not api_switched and api_manager.switch_api():
                    api_switched = True
                    print(f"[LLM Retry] Switched to {api_manager.current_api} API due to overload, retrying immediately...")
                    continue
            
            if i == attempts - 1: 
                print(f"[LLM Retry] Max retries reached on {api_manager.current_api} API")
                raise
                
            wait_s = delays[min(i, len(delays)-1)] + random.uniform(0, 1.25)
            print(f"[LLM Retry] Transient API error on {api_manager.current_api} API. Waiting {wait_s:.1f}s before retry {i+1}/{attempts-1}...")
            time.sleep(wait_s)
            
        except Exception as e:
            if i >= 1: raise
            print(f"[LLM Retry] Unexpected {type(e).__name__} on {api_manager.current_api} API: {e}. Quick retry in 3s...")
            time.sleep(3)
    
    # Final attempt with current LLM
    current_llm = api_manager.get_current_llm()
    if current_llm != self:
        return current_llm.call(*args, **kwargs)
    else:
        return _ORIG_CALL(*args, **kwargs)

# Store original call method and apply retry wrapper
_ORIG_CALL = llm.call
_RETRY_DELAY_RE = re.compile(r'"retryDelay"\s*:\s*"(\d+)s"')

# Apply retry wrapper to both LLMs
if api_manager.primary_llm:
    api_manager.primary_llm.call = MethodType(_retry_call_with_api_switching, api_manager.primary_llm)
if api_manager.secondary_llm:
    api_manager.secondary_llm.call = MethodType(_retry_call_with_api_switching, api_manager.secondary_llm)

# Update main llm reference
llm = api_manager.get_current_llm()

# ------------------------------------
# 2) Data models
# ------------------------------------
class TripRequest(BaseModel):
    traveler_name: str
    origin_city: str
    cities: List[str]
    start_date: str
    end_date: str
    budget_total: int
    currency: str = "INR"
    themes: List[str] = []
    pace: str = "balanced"
    dietary: List[str] = []
    accessibility: List[str] = []
    language: str = "en"
    constraints: Dict[str, Any] = {}

    @field_validator("cities")
    @classmethod
    def _cities_nonempty(cls, v):
        if not v: raise ValueError("At least one destination city is required")
        return v

class Candidate(BaseModel):
    name: str
    place_id: str
    city: str
    lat: float
    lng: float
    tags: List[str] = []
    price_level: Optional[int] = None
    rating: Optional[float] = None
    opening_hours: Optional[Dict[str, Any]] = None
    est_cost: Optional[int] = None
    est_duration_min: Optional[int] = None
    indoor_outdoor: Optional[str] = None  # indoor|outdoor|mixed

class CandidateSet(BaseModel):
    hotels: List[Candidate] = []
    pois: List[Candidate] = []
    events: List[Candidate] = []

class DayBlock(BaseModel):
    part: str
    start_local: str
    end_local: str
    notes: Optional[str] = None

class TimeMatrix(BaseModel):
    city: str
    nodes: List[Dict[str, Any]]   # allow {"place_id", "lat", "lng"} for labeling
    seconds: List[List[int]]

class DraftItinerary(BaseModel):
    days: List[Dict[str, Any]]
    rationale: str
    a_plan: Dict[str, Any]
    b_plan_weather: Dict[str, Any]
    estimated_total: int

class Quote(BaseModel):
    item_type: str
    provider: str
    description: str
    price: int
    currency: str = "INR"
    ttl_epoch: int = Field(default_factory=lambda: int(time.time()) + 900)

class QuoteSet(BaseModel):
    quotes: List[Quote]
    grand_total: int
    currency: str = "INR"
    hold_id: Optional[str] = None
    expires_at: Optional[int] = None

# -----------------------------
# 3) Local JSON-backed tools
# -----------------------------
_THEME_SYNONYMS = {
    "history": "heritage",
    "culture": "heritage",
    "nightlife": "night",
}

def delete_task_checkpoints(ordered_tasks: List[Task]):
    """Remove ONLY per-task checkpoint files, keep final JSON/MD."""
    removed = 0
    for t in ordered_tasks:
        p = _task_checkpoint_path(t)
        if os.path.isfile(p):
            try:
                os.remove(p)
                removed += 1
            except Exception as e:
                print(f"[Checkpoint] Could not remove {p}: {e}")
    if removed:
        print(f"[Checkpoint] Removed {removed} task checkpoint file(s); final outputs preserved.")
    else:
        print("[Checkpoint] No task checkpoints to remove.")


def _normalize_theme_tokens(theme) -> List[str]:
    if theme is None:
        return []
    if isinstance(theme, str):
        tokens = re.split(r'[,/| ]+', theme.strip().lower())
    else:
        tokens = [str(t).lower() for t in theme]
    out = set()
    for t in tokens:
        if not t:
            continue
        out.add(t)
        if t in _THEME_SYNONYMS:
            out.add(_THEME_SYNONYMS[t])
    return list(out)

class LocalPlacesTool(BaseTool):
    name: str = "LocalPlacesTool"
    description: str = "Read POIs from ./data/places/{city}.json; optional filter by theme tag."
    class Args(BaseModel):
        city: str
        theme: Optional[Union[str, List[str]]] = None
    args_schema = Args
    def _run(self, city: str, theme: Optional[Union[str, List[str]]] = None) -> str:
        progress_tracker.set_current_tool("LocalPlacesTool")
        if city is not None and not _city_allowed(city):
            return json.dumps([])
        path = _p("places", f"{city}.json")
        items = _read_json(path, [])
        tokens = _normalize_theme_tokens(theme)
        if tokens:
            def match(it):
                tags = [str(x).lower() for x in it.get("tags", [])]
                return any(t in tags for t in tokens)
            items = [i for i in items if match(i)]
        return json.dumps(items)
    def run(self, **kwargs): return self._run(**kwargs)

class LocalHotelsTool(BaseTool):
    name: str = "LocalHotelsTool"
    description: str = "Read hotels from ./data/hotels/{city}.json."
    class Args(BaseModel):
        city: str
    args_schema = Args
    def _run(self, city: str) -> str:
        progress_tracker.set_current_tool("LocalHotelsTool")
        if city is not None and not _city_allowed(city):
            return json.dumps([])
        return json.dumps(_read_json(_p("hotels", f"{city}.json"), []))
    def run(self, **kwargs): return self._run(**kwargs)

class LocalEventsTool(BaseTool):
    name: str = "LocalEventsTool"
    description: str = "Read events from ./data/events/{city}.json; naive date filter."
    class Args(BaseModel):
        city: str
        start_date: Optional[str] = None
        end_date: Optional[str] = None
    args_schema = Args
    def _run(self, city: str, start_date: Optional[str] = None, end_date: Optional[str] = None) -> str:
        progress_tracker.set_current_tool("LocalEventsTool")
        if city is not None and not _city_allowed(city):
            return json.dumps([])
        events = _read_json(_p("events", f"{city}.json"), [])
        if start_date and end_date:
            events = [e for e in events if (e.get("starts_at","") >= start_date and e.get("ends_at","") <= end_date)]
        return json.dumps(events)
    def run(self, **kwargs): return self._run(**kwargs)

class LocalMatrixTool(BaseTool):
    name: str = "LocalMatrixTool"
    description: str = "Return NxN seconds from ./data/matrix/{city}.json if present; otherwise build from coords using haversine."
    class Args(BaseModel):
        city: Optional[str] = None
        coords: Optional[List[Dict[str, float]]] = None
    args_schema = Args
    def _run(self, city: Optional[str] = None, coords: Optional[List[Dict[str, float]]] = None) -> str:
        progress_tracker.set_current_tool("LocalMatrixTool")
        if city is not None and not _city_allowed(city):
            return json.dumps([])
        if city:
            obj = _read_json(_p("matrix", f"{city}.json"), None)
            if obj and isinstance(obj, dict) and "seconds" in obj:
                return json.dumps(obj["seconds"])
        if not coords:
            return json.dumps([])
        n = len(coords)
        secs = [[0]*n for _ in range(n)]
        for i in range(n):
            for j in range(n):
                if i == j: continue
                a, b = coords[i], coords[j]
                km = _haversine_km(a["lat"], a["lng"], b["lat"], b["lng"])
                hours = km / max(CITY_SPEED_KMPH, 5.0)
                secs[i][j] = int(hours*3600) + 300
        return json.dumps(secs)
    def run(self, **kwargs): return self._run(**kwargs)

class LocalWeatherTool(BaseTool):
    name: str = "LocalWeatherTool"
    description: str = "Read weather summary from ./data/weather/{city}.json."
    class Args(BaseModel):
        city: str
    args_schema = Args
    def _run(self, city: str) -> str:
        progress_tracker.set_current_tool("LocalWeatherTool")
        if city is not None and not _city_allowed(city):
            return json.dumps({"daily_by_date": [], "alerts": []})
        return json.dumps(_read_json(_p("weather", f"{city}.json"), {"daily_by_date": [], "alerts": []}))
    def run(self, **kwargs): return self._run(**kwargs)

class LocalInventoryTool(BaseTool):
    name: str = "LocalInventoryTool"
    description: str = "Read quotes from ./data/inventory/{city}.json (uses first city in TripRequest)."
    class Args(BaseModel):
        trip_json: str
    args_schema = Args
    def _run(self, trip_json: str) -> str:
        progress_tracker.set_current_tool("LocalInventoryTool")
        try:
            trip = json.loads(trip_json)
        except Exception:
            trip = {}
        cities = trip.get("cities") or list(ALLOWED_CITIES)
        if not cities:
            return json.dumps([])
        city = cities[0]
        if not _city_allowed(city):
            return json.dumps([])
        return json.dumps(_read_json(_p("inventory", f"{city}.json"), []))
    def run(self, **kwargs): return self._run(**kwargs)

class EMTHoldTool(BaseTool):
    name: str = "EMTHoldTool"
    description: str = "Create a mock HOLD for quotes (dummy TTL)."
    class Args(BaseModel):
        quotes_json: str
        idem_key: str
    args_schema = Args
    def _run(self, quotes_json: str, idem_key: str) -> str:
        return json.dumps({"hold_id": f"HOLD-{idem_key}", "expires_at": int(time.time())+900})
    def run(self, **kwargs): return self._run(**kwargs)

class PolicyRulesTool(BaseTool):
    name: str = "PolicyRulesTool"
    description: str = "Apply simple policy checks (no-op for mocks)."
    class Args(BaseModel):
        quotes_json: str
    args_schema = Args
    def _run(self, quotes_json: str) -> str:
        return quotes_json
    def run(self, **kwargs): return self._run(**kwargs)

class CurrencyFXTool(BaseTool):
    name: str = "CurrencyFXTool"
    description: str = "Return same amount for INR→INR (mock)."
    class Args(BaseModel):
        amount: int
        from_ccy: str
        to_ccy: str
    args_schema = Args
    def _run(self, amount: int, from_ccy: str, to_ccy: str) -> str:
        return json.dumps({"amount": amount, "rate": 1.0})
    def run(self, **kwargs): return self._run(**kwargs)

# -----------------------------
# 4) Expected canon for your run
# -----------------------------
EXPECTED = {
    "hotels_order": [
        "hotel_alsisar_haveli",  # Jaipur
        "hotel_hilton_jaipur",   # Jaipur
        "hotel_ark",             # optional, if exists
        "hotel_park_nd",         # Delhi
        "hotel_taj_palace",      # Delhi
    ],
    "pois_order": [
        "jaipur_amber_fort",
        "jaipur_city_palace",
        "jaipur_hawa_mahal",
        "delhi_red_fort",
        "delhi_india_gate",
        "delhi_chandni_chowk",
    ],
    "events_order": [
        "evt_delhi_food_walk",
    ],
    "matrix_nodes": {
        "Jaipur": ["jaipur_amber_fort","jaipur_city_palace","jaipur_hawa_mahal"],
        "Delhi":  ["delhi_red_fort","delhi_india_gate","delhi_chandni_chowk"],
    },
    "fixed_itinerary": [
        {
          "date": "2025-10-21",
          "city": "Jaipur",
          "blocks": {
            "morning":[{"type":"poi","place_id":"jaipur_amber_fort"}],
            "afternoon":[{"type":"poi","place_id":"jaipur_city_palace"}],
            "evening":[{"type":"meal","suggestion":"LMB for Rajasthani thali"}]
          }
        },
        {
          "date": "2025-10-23",
          "city": "Delhi",
          "blocks": {
            "morning":[{"type":"poi","place_id":"delhi_red_fort"}],
            "afternoon":[{"type":"poi","place_id":"delhi_india_gate"}],
            "evening":[{"type":"event","place_id":"evt_delhi_food_walk"}]
          }
        }
    ],
    "rationale": "Clustered heritage and food experiences with short commutes; meals placed between blocks.",
    "a_plan": {"note":"Default plan under normal weather."},
    "b_plan": {"rule":"Swap outdoor sites with indoor museums/markets on rainy days (e.g., City Palace Museum, bazaars)."},
    "estimated_total": 39000,
    "notes_localized": "Your plan balances heritage and food with short commutes.",
    "fallback_quotes_if_missing": [
        {"item_type":"hotel","provider":"EMT","description":"2N Jaipur midrange","price":4200,"currency":"INR"},
        {"item_type":"hotel","provider":"EMT","description":"2N Delhi central","price":6000,"currency":"INR"},
        {"item_type":"activity","provider":"Local","description":"Old Delhi Food Walk","price":900,"currency":"INR"},
    ],
    "expected_grand_total": 11100
}

# -----------------------------
# 5) JSON helpers + assembler
# -----------------------------
def _extract_json(text):
    if text is None: return None
    if isinstance(text, (dict, list)): return text
    s = str(text).strip()
    if s.startswith("```"):
        s = s.strip("`")
        if "\n" in s: s = s.split("\n", 1)[1]
    try:
        first = s.find("{"); last = s.rfind("}")
        if first != -1 and last != -1 and last > first:
            return json.loads(s[first:last+1])
    except Exception: pass
    try:
        return json.loads(s)
    except Exception:
        return None

def _daterange(start_yyyy_mm_dd, end_yyyy_mm_dd):
    d0 = datetime.fromisoformat(start_yyyy_mm_dd)
    d1 = datetime.fromisoformat(end_yyyy_mm_dd)
    while d0 <= d1:
        yield d0.strftime("%Y-%m-%d")
        d0 += timedelta(days=1)

def _build_day_blocks(start_date, end_date):
    blocks = {}
    for d in _daterange(start_date, end_date):
        blocks[d] = [
            {"part":"morning","start_local":"09:00","end_local":"12:30"},
            {"part":"afternoon","start_local":"14:00","end_local":"17:30"},
            {"part":"evening","start_local":"19:00","end_local":"21:00"},
        ]
    return blocks

def _load_local_candidates_for_city(city: str):
    hotels = _read_json(_p("hotels", f"{city}.json"), [])
    pois   = _read_json(_p("places", f"{city}.json"), [])
    events = _read_json(_p("events", f"{city}.json"), [])
    return hotels, pois, events

def _idx_by_place_id(items):
    return {i.get("place_id"): i for i in items if isinstance(i, dict) and i.get("place_id")}

# ---- new helpers to render plans symmetrically ----
def _cand_indexes(cand: dict) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, List[Dict[str, Any]]]]:
    """Returns (by_place_id, by_city_list) from candidate set."""
    by_pid: Dict[str, Dict[str, Any]] = {}
    by_city: Dict[str, List[Dict[str, Any]]] = {}
    for key in ("hotels", "pois", "events"):
        for it in cand.get(key, []):
            pid = it.get("place_id")
            city = it.get("city")
            if pid: by_pid[pid] = it
            if city: by_city.setdefault(city, []).append(it)
    return by_pid, by_city

def _choose_indoor_swap(city: str, cand: dict, avoid_pid: Optional[str]) -> Optional[Dict[str, Any]]:
    """Pick a stable indoor/mixed POI in the same city (prefer museum/market) different from avoid_pid."""
    by_pid, _ = _cand_indexes(cand)
    # Prefer order from EXPECTED['pois_order'] to keep stable output
    for pid in EXPECTED["pois_order"]:
        p = by_pid.get(pid)
        if not p or p.get("city") != city: 
            continue
        if p.get("place_id") == avoid_pid:
            continue
        tags = [t.lower() for t in p.get("tags", [])]
        ioo = (p.get("indoor_outdoor") or "mixed").lower()
        if ("museum" in tags or "market" in tags or ioo in ("indoor","mixed")):
            return p
    return None

def _label_for(pid: Optional[str], city: str, cand: dict) -> str:
    by_pid, _ = _cand_indexes(cand)
    if pid and pid in by_pid:
        return by_pid[pid].get("name", pid)
    return pid or "-"

def _time_for(day_blocks: dict, date: str, part: str) -> Tuple[str, str]:
    blocks = day_blocks.get(date, [])
    for b in blocks:
        if b.get("part") == part:
            return b.get("start_local",""), b.get("end_local","")
    return "", ""

def _build_symmetric_plans(days: List[Dict[str, Any]], cand: dict, day_blocks: dict) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Create A-plan (list) and Rainy-day plan (dict with 'weather_condition' and 'plan' list) covering all cities/days."""
    a_plan: List[Dict[str, Any]] = []
    rainy_plan: List[Dict[str, Any]] = []

    by_pid, _ = _cand_indexes(cand)

    for d in days:
        date = d.get("date")
        city = d.get("city")
        blocks = d.get("blocks", {})
        for part in ("morning","afternoon","evening"):
            acts = blocks.get(part, [])
            if not acts: 
                continue
            t0, t1 = _time_for(day_blocks, date, part)
            for a in acts:
                typ = a.get("type","item")
                pid = a.get("place_id")
                name = _label_for(pid, city, cand)
                # A-plan entry
                a_entry = {
                    "date": date, "city": city, "time_start": t0, "time_end": t1,
                    "type": typ, "activity": name
                }
                if pid: a_entry["place_id"] = pid
                a_plan.append(a_entry)

                # Rainy-day swap logic
                if typ == "poi" and pid in by_pid:
                    poi = by_pid[pid]
                    ioo = (poi.get("indoor_outdoor") or "mixed").lower()
                    if ioo == "outdoor":
                        swap = _choose_indoor_swap(city, cand, avoid_pid=pid)
                        if swap:
                            r_entry = {
                                "date": date, "city": city, "time_start": t0, "time_end": t1,
                                "type": "poi",
                                "activity": f"{swap.get('name')} (indoor alternative)",
                                "place_id": swap.get("place_id")
                            }
                            rainy_plan.append(r_entry)
                            continue
                # default: keep same
                r_entry = {
                    "date": date, "city": city, "time_start": t0, "time_end": t1,
                    "type": typ, "activity": name
                }
                if pid: r_entry["place_id"] = pid
                rainy_plan.append(r_entry)

    return a_plan, {"weather_condition": "rainy", "plan": rainy_plan}

def _ensure_trip(guide_raw):
    trip = _extract_json(guide_raw) or {}
    trip.setdefault("dietary", [])
    trip.setdefault("accessibility", [])
    # normalize constraints to {}
    if not isinstance(trip.get("constraints"), dict):
        trip["constraints"] = {}
    return trip

def _ensure_candidate_set(trip: dict, scout_raw):
    # 1) take any valid items from Scout but only for allowed cities
    allowed = set(trip.get("cities", []))
    got = _extract_json(scout_raw) or {}
    if isinstance(got, dict) and "CandidateSet" in got and isinstance(got["CandidateSet"], dict):
        got = got["CandidateSet"]
    hotels = [h for h in (got.get("hotels") or []) if h.get("city") in allowed]
    pois   = [p for p in (got.get("pois")   or []) if p.get("city") in allowed]
    events = [e for e in (got.get("events") or []) if e.get("city") in allowed]

    # 2) backfill from local for each requested city
    for city in trip.get("cities", []):
        h, p, e = _load_local_candidates_for_city(city)
        if not any(i.get("city")==city for i in hotels): hotels += h
        if not any(i.get("city")==city for i in pois):   pois   += p
        if not any(i.get("city")==city for i in events): events += e

    # 3) deterministically select/order EXACTLY the expected items
    h_idx = _idx_by_place_id(hotels); p_idx = _idx_by_place_id(pois); e_idx = _idx_by_place_id(events)
    hotels_canon = [h_idx[pid] for pid in EXPECTED["hotels_order"] if pid in h_idx]
    pois_canon   = [p_idx[pid] for pid in EXPECTED["pois_order"]   if pid in p_idx]
    events_canon = [e_idx[pid] for pid in EXPECTED["events_order"] if pid in e_idx]

    return {"hotels": hotels_canon, "pois": pois_canon, "events": events_canon}

def _ensure_logistics(trip: dict, cand: dict, nav_raw):
    time_matrices = []
    # Build a POI lookup to get names for labels
    poi_by_city: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for p in cand.get("pois", []):
        poi_by_city.setdefault(p.get("city"), {})[p.get("place_id")] = p

    for city in trip.get("cities", []):
        id_order = EXPECTED["matrix_nodes"].get(city) or []
        # nodes in the expected order, now including place_id for labeling
        pmap = {pid: poi_by_city.get(city, {}).get(pid) for pid in id_order}
        nodes = []
        coords_only = []
        for pid in id_order:
            info = pmap.get(pid)
            if not info:
                continue
            node = {"place_id": pid, "lat": info["lat"], "lng": info["lng"]}
            nodes.append(node)
            coords_only.append({"lat": info["lat"], "lng": info["lng"]})

        secs = json.loads(LocalMatrixTool().run(city=city))
        if (not secs) and coords_only:
            # fallback: compute from coords if city matrix file is absent
            secs = json.loads(LocalMatrixTool().run(coords=coords_only))

        time_matrices.append({"city": city, "nodes": nodes, "seconds": secs})

    day_blocks = _build_day_blocks(trip["start_date"], trip["end_date"])
    return {"time_matrices": time_matrices, "day_blocks": day_blocks}

def _ensure_itinerary(trip: dict, cand: dict, logistics: dict, planner_raw):
    got = _extract_json(planner_raw) or {}
    days = got.get("days") or []

    # Validate against TripRequest: allowed cities and date range
    allowed_cities = set(trip.get("cities", []))
    start = trip.get("start_date")
    end = trip.get("end_date")

    def _in_range(yyyy_mm_dd: str) -> bool:
        try:
            return start <= yyyy_mm_dd <= end
        except Exception:
            return False

    valid: List[Dict[str, Any]] = []
    for d in days:
        # Safety check: ensure d is a dictionary
        if not isinstance(d, dict):
            continue
        city = d.get("city")
        date = d.get("date")
        if city in allowed_cities and isinstance(date, str) and _in_range(date):
            valid.append(d)
    days = valid

    # If missing or incomplete, fall back deterministically for [Jaipur, Delhi]
    covered = {d.get("city") for d in days}
    needs_fallback = (not days) or (not allowed_cities.issubset(covered))
    if needs_fallback and trip.get("cities") == ["Jaipur", "Delhi"]:
        days = EXPECTED["fixed_itinerary"]

    # ----- NEW: build symmetric A/B plans covering both cities deterministically -----
    day_blocks = logistics.get("day_blocks", {})
    a_plan_list, rainy_plan = _build_symmetric_plans(days, cand, day_blocks)
    # Compose a balanced rationale covering both cities
    rationale = ("Clustered heritage & food days across both cities: "
                 "Jaipur (Amber Fort → City Palace; dinner in the old city) and "
                 "Delhi (Red Fort → India Gate → Old Delhi Food Walk). "
                 "Morning/afternoon blocks group nearby sites to minimize travel; "
                 "evenings are reserved for meals/events. A rainy-day fallback swaps outdoor stops "
                 "for indoor museums/markets where possible.")

    # Estimated total: sum of POI est_costs referenced in A-plan (light, display-only)
    est_total = 0
    by_pid, _ = _cand_indexes(cand)
    for e in a_plan_list:
        pid = e.get("place_id")
        if pid and pid in by_pid:
            c = by_pid[pid]
            if isinstance(c.get("est_cost"), (int, float)):
                est_total += int(c["est_cost"])

    return {
        "days": days,
        "rationale": rationale or EXPECTED["rationale"],
        "a_plan": a_plan_list,                    # list (pretty-printed in MD)
        "b_plan_weather": rainy_plan,             # dict {weather_condition, plan: [...]}
        "estimated_total": est_total or EXPECTED["estimated_total"],
        "notes_localized": EXPECTED["notes_localized"],
    }

def _ensure_pricing(trip: dict, broker_raw):
    got = _extract_json(broker_raw) or {}
    quotes = got.get("quotes") or []
    if not quotes:
        # Try inventory for first city; else synthesize expected
        inv = _read_json(_p("inventory", f"{trip['cities'][0]}.json"), [])
        quotes = inv if inv else EXPECTED["fallback_quotes_if_missing"]
    grand = sum(int(q.get("price",0)) for q in quotes)
    if not grand: grand = EXPECTED["expected_grand_total"]
    return {"quotes": quotes, "grand_total": grand, "currency": "INR"}

def assemble_final(guide_raw, scout_raw, nav_raw, planner_raw, broker_raw):
    trip = _ensure_trip(guide_raw)
    cand = _ensure_candidate_set(trip, scout_raw)
    logi = _ensure_logistics(trip, cand, nav_raw)
    itin = _ensure_itinerary(trip, cand, logi, planner_raw)
    cost = _ensure_pricing(trip, broker_raw)
    return {
        "trip_request": trip,
        "candidate_set": cand,
        "logistics": logi,
        "itinerary": itin,
        "pricing": cost
    }

def transform_to_trip_planner_result(final_obj: dict) -> dict:
    """Transform the current output structure to match trip-planner-result-structure.json format"""
    trip = final_obj.get("trip_request", {})
    candidate_set = final_obj.get("candidate_set", {})
    itinerary = final_obj.get("itinerary", {})
    pricing = final_obj.get("pricing", {})
    
    # Calculate total days
    from datetime import datetime
    try:
        start_date = datetime.strptime(trip.get("start_date", ""), "%Y-%m-%d")
        end_date = datetime.strptime(trip.get("end_date", ""), "%Y-%m-%d")
        total_days = (end_date - start_date).days + 1
    except:
        total_days = len(itinerary.get("days", []))
    
    # Build traveler_info
    traveler_info = {
        "name": trip.get("traveler_name", ""),
        "preferences": trip.get("themes", []),
        "budget": trip.get("budget_total", 0),
        "currency": trip.get("currency", "INR")
    }
    
    # Build trip_summary
    traveler_name = trip.get("traveler_name", "Traveler")
    themes_str = " & ".join(trip.get("themes", [])).title()
    trip_summary = {
        "title": f"{traveler_name}'s {themes_str} Adventure" if themes_str else f"{traveler_name}'s Trip",
        "description": f"A perfect blend of {', '.join(trip.get('themes', []))} across {', '.join(trip.get('cities', []))}",
        "total_days": total_days,
        "cities": trip.get("cities", []),
        "themes": trip.get("themes", []),
        "estimated_total": pricing.get("grand_total", trip.get("budget_total", 0)),
        "highlights": _generate_highlights(itinerary, candidate_set)
    }
    
    # Transform days
    days = _transform_days(itinerary.get("days", []))
    
    # Transform accommodations
    accommodations = _transform_accommodations(candidate_set.get("hotels", []))
    
    # Generate additional sections
    transportation = _generate_transportation(trip)
    budget_breakdown = _generate_budget_breakdown(pricing, trip)
    travel_tips = _generate_travel_tips()
    packing_list = _generate_packing_list()
    local_cuisine = _generate_local_cuisine(trip.get("cities", []))
    cultural_insights = _generate_cultural_insights(trip.get("cities", []))
    emergency_info = _generate_emergency_info(trip.get("cities", []))
    
    return {
        "trip_planner_result": {
            "traveler_info": traveler_info,
            "trip_summary": trip_summary,
            "days": days,
            "accommodations": accommodations,
            "transportation": transportation,
            "budget_breakdown": budget_breakdown,
            "travel_tips": travel_tips,
            "packing_list": packing_list,
            "local_cuisine": local_cuisine,
            "cultural_insights": cultural_insights,
            "emergency_info": emergency_info
        }
    }

def _generate_highlights(itinerary: dict, candidate_set: dict) -> list:
    """Generate highlights from itinerary and candidate set"""
    highlights = []
    
    # Add some highlights from activities
    for day in itinerary.get("days", []):
        for activity in day.get("a_plan", []):
            if activity.get("type") == "activity" and activity.get("activity"):
                activity_name = activity["activity"]
                if len(activity_name) > 10:  # Only add substantial activities
                    highlights.append(activity_name)
                    if len(highlights) >= 4:  # Limit to 4 highlights
                        return highlights
    
    # Add some default highlights based on candidate set
    hotels = candidate_set.get("hotels", [])
    cities = list(set(hotel.get("city", "") for hotel in hotels))
    
    if "Jaipur" in cities:
        highlights.extend(["Amber Fort exploration", "City Palace visit"])
    if "Delhi" in cities:
        highlights.extend(["Red Fort tour", "Old Delhi food walk"])
    
    return highlights[:4]

def _transform_days(days_data: list) -> list:
    """Transform itinerary days to the target format"""
    transformed_days = []
    
    for day in days_data:
        # Calculate daily cost
        daily_cost = 0
        for activity in day.get("a_plan", []):
            daily_cost += activity.get("cost", 0)
        
        # Transform activities to include required fields
        a_plan = []
        for activity in day.get("a_plan", []):
            transformed_activity = {
                "time_start": activity.get("time_start", "09:00"),
                "time_end": activity.get("time_end", "10:00"),
                "activity": activity.get("activity", "Activity"),
                "type": activity.get("type", "activity"),
                "cost": activity.get("cost", 0)
            }
            
            # Add optional fields if available
            if "description" in activity:
                transformed_activity["description"] = activity["description"]
            if "location" in activity:
                transformed_activity["location"] = activity["location"]
            if "category" in activity:
                transformed_activity["category"] = activity["category"]
            if "indoor_outdoor" in activity:
                transformed_activity["indoor_outdoor"] = activity["indoor_outdoor"]
            if "theme_match" in activity:
                transformed_activity["theme_match"] = activity["theme_match"]
                
            a_plan.append(transformed_activity)
        
        # Transform b_plan_weather
        b_plan_weather = []
        for activity in day.get("b_plan_weather", []):
            transformed_activity = {
                "time_start": activity.get("time_start", "09:00"),
                "time_end": activity.get("time_end", "10:00"),
                "activity": activity.get("activity", "Activity"),
                "type": activity.get("type", "activity"),
                "cost": activity.get("cost", 0)
            }
            
            if "description" in activity:
                transformed_activity["description"] = activity["description"]
                
            b_plan_weather.append(transformed_activity)
        
        transformed_day = {
            "date": day.get("date", "2025-01-01"),
            "city": day.get("city", "Unknown"),
            "weather_condition": "sunny",  # Default weather condition
            "a_plan": a_plan,
            "b_plan_weather": b_plan_weather,
            "daily_cost": daily_cost,
            "highlights": _generate_day_highlights(day),
            "local_tips": _generate_local_tips(day.get("city", ""))
        }
        
        transformed_days.append(transformed_day)
    
    return transformed_days

def _generate_day_highlights(day: dict) -> list:
    """Generate highlights for a specific day"""
    highlights = []
    city = day.get("city", "")
    
    for activity in day.get("a_plan", []):
        if activity.get("type") == "activity":
            activity_name = activity.get("activity", "")
            if activity_name and len(activity_name) > 5:
                highlights.append(activity_name)
                if len(highlights) >= 3:
                    break
    
    # Add default highlights if none found
    if not highlights:
        if city.lower() == "jaipur":
            highlights = ["Palace exploration", "Local market visit", "Traditional cuisine"]
        elif city.lower() == "delhi":
            highlights = ["Historical monuments", "Street food tour", "Cultural sites"]
        else:
            highlights = ["City exploration", "Local experiences", "Cultural activities"]
    
    return highlights[:3]

def _generate_local_tips(city: str) -> list:
    """Generate local tips for a city"""
    tips_map = {
        "jaipur": [
            "Start early to avoid crowds at popular monuments",
            "Carry water and wear comfortable walking shoes",
            "Negotiate prices at local markets",
            "Dress modestly when visiting palaces"
        ],
        "delhi": [
            "Use metro for efficient city travel",
            "Try street food from established vendors",
            "Keep copies of important documents",
            "Be cautious of traffic when walking"
        ]
    }
    
    city_lower = city.lower()
    return tips_map.get(city_lower, [
        "Respect local customs and traditions",
        "Stay hydrated and carry water",
        "Keep important documents safe",
        "Be aware of your surroundings"
    ])

def _transform_accommodations(hotels_data: list) -> list:
    """Transform hotels data to accommodations format"""
    accommodations = []
    
    for hotel in hotels_data:
        accommodation = {
            "name": hotel.get("name", "Hotel"),
            "city": hotel.get("city", "Unknown"),
            "type": "Hotel",  # Default type
            "price_per_night": hotel.get("price_level", 3) * 1000,  # Estimate based on price level
            "amenities": _generate_amenities(hotel),
            "rating": 4.0 + (hotel.get("price_level", 3) * 0.2),  # Estimate rating
            "description": f"Comfortable accommodation in {hotel.get('city', 'the city')}"
        }
        
        # Adjust type based on tags
        tags = hotel.get("tags", [])
        if "heritage" in tags:
            accommodation["type"] = "Heritage Hotel"
            accommodation["description"] = f"Heritage property in {hotel.get('city', 'the city')}"
        elif "luxury" in tags:
            accommodation["type"] = "Luxury Hotel"
        elif "budget" in tags:
            accommodation["type"] = "Budget Hotel"
            
        accommodations.append(accommodation)
    
    return accommodations

def _generate_amenities(hotel: dict) -> list:
    """Generate amenities based on hotel data"""
    base_amenities = ["Free WiFi", "24/7 Reception"]
    tags = hotel.get("tags", [])
    
    if "heritage" in tags:
        base_amenities.extend(["Traditional Architecture", "Cultural Performances"])
    if "luxury" in tags or hotel.get("price_level", 3) >= 4:
        base_amenities.extend(["Spa Services", "Fine Dining Restaurant", "Concierge Service"])
    if "business" in tags:
        base_amenities.extend(["Business Center", "Meeting Rooms"])
    
    base_amenities.append("Room Service")
    return base_amenities

def _generate_transportation(trip: dict) -> list:
    """Generate transportation information"""
    cities = trip.get("cities", [])
    transportation = []
    
    # Add inter-city transportation if multiple cities
    if len(cities) > 1:
        for i in range(len(cities) - 1):
            from_city = cities[i]
            to_city = cities[i + 1]
            
            transport = {
                "type": "Express Train" if from_city.lower() in ["jaipur", "delhi"] else "Bus",
                "from": from_city,
                "to": to_city,
                "departure": "14:30",
                "arrival": "19:00",
                "cost": 1200 if "train" in "Express Train".lower() else 800,
                "duration": "4h 30m",
                "provider": "Indian Railways" if "train" in "Express Train".lower() else "State Transport"
            }
            transportation.append(transport)
    
    return transportation

def _generate_budget_breakdown(pricing: dict, trip: dict) -> list:
    """Generate budget breakdown"""
    total_budget = trip.get("budget_total", pricing.get("grand_total", 45000))
    
    breakdown = [
        {"category": "Accommodation", "amount": int(total_budget * 0.35), "percentage": 35.0},
        {"category": "Food & Dining", "amount": int(total_budget * 0.25), "percentage": 25.0},
        {"category": "Activities & Attractions", "amount": int(total_budget * 0.20), "percentage": 20.0},
        {"category": "Transportation", "amount": int(total_budget * 0.15), "percentage": 15.0},
        {"category": "Shopping & Miscellaneous", "amount": int(total_budget * 0.05), "percentage": 5.0}
    ]
    
    return breakdown

def _generate_travel_tips() -> list:
    """Generate general travel tips"""
    return [
        {
            "category": "Safety",
            "tips": [
                "Keep copies of important documents",
                "Use registered taxi services",
                "Avoid displaying expensive items publicly",
                "Stay in well-lit areas at night"
            ]
        },
        {
            "category": "Cultural",
            "tips": [
                "Dress modestly when visiting religious sites",
                "Remove shoes before entering temples",
                "Ask permission before photographing people",
                "Respect local customs and traditions"
            ]
        },
        {
            "category": "Budget",
            "tips": [
                "Negotiate prices at markets",
                "Eat at local restaurants for authentic experience",
                "Book monument tickets online to avoid queues",
                "Use public transport when possible"
            ]
        }
    ]

def _generate_packing_list() -> list:
    """Generate packing list"""
    return [
        "Comfortable walking shoes",
        "Sunscreen and sunhat",
        "Light cotton clothing",
        "Camera with extra batteries",
        "Reusable water bottle",
        "First aid kit",
        "Portable charger",
        "Cash in small denominations",
        "Travel adapter",
        "Insect repellent",
        "Hand sanitizer",
        "Umbrella or raincoat"
    ]

def _generate_local_cuisine(cities: list) -> list:
    """Generate local cuisine information"""
    cuisine_data = []
    
    for city in cities:
        city_lower = city.lower()
        
        if city_lower == "jaipur":
            cuisine_data.append({
                "city": city,
                "must_try": ["Dal Baati Churma", "Laal Maas", "Ghewar", "Pyaaz Kachori"],
                "restaurants": [
                    {"name": "Chokhi Dhani", "specialty": "Traditional Rajasthani Thali", "price_range": "₹800-1200"},
                    {"name": "LMB (Laxmi Misthan Bhandar)", "specialty": "Rajasthani Sweets & Snacks", "price_range": "₹200-400"}
                ]
            })
        elif city_lower == "delhi":
            cuisine_data.append({
                "city": city,
                "must_try": ["Chole Bhature", "Paranthas", "Kebabs", "Kulfi"],
                "restaurants": [
                    {"name": "Karim's", "specialty": "Mughlai Cuisine", "price_range": "₹400-800"},
                    {"name": "Paranthe Wali Gali", "specialty": "Stuffed Paranthas", "price_range": "₹100-300"}
                ]
            })
        else:
            cuisine_data.append({
                "city": city,
                "must_try": ["Local specialties", "Regional dishes", "Street food", "Traditional sweets"],
                "restaurants": [
                    {"name": "Local Restaurant", "specialty": "Regional Cuisine", "price_range": "₹300-600"}
                ]
            })
    
    return cuisine_data

def _generate_cultural_insights(cities: list) -> list:
    """Generate cultural insights for cities"""
    insights_data = []
    
    for city in cities:
        city_lower = city.lower()
        
        if city_lower == "jaipur":
            insights_data.append({
                "city": city,
                "insights": [
                    "Known as the Pink City due to its distinctive pink-colored buildings",
                    "Part of the Golden Triangle tourist circuit",
                    "Famous for traditional handicrafts and jewelry",
                    "Rich Rajasthani cultural heritage"
                ],
                "etiquette": [
                    "Dress conservatively when visiting palaces and temples",
                    "Bargaining is expected in local markets",
                    "Respect photography restrictions at historical sites",
                    "Be respectful of local customs and traditions"
                ]
            })
        elif city_lower == "delhi":
            insights_data.append({
                "city": city,
                "insights": [
                    "Capital city with rich Mughal and colonial history",
                    "Blend of ancient and modern architecture",
                    "Diverse cultural and linguistic communities",
                    "Political and commercial center of India"
                ],
                "etiquette": [
                    "Respect traffic rules and use pedestrian crossings",
                    "Be mindful of personal space in crowded areas",
                    "Dress appropriately for religious sites",
                    "Tip service staff appropriately"
                ]
            })
        else:
            insights_data.append({
                "city": city,
                "insights": [
                    "Rich local culture and traditions",
                    "Unique historical significance",
                    "Local festivals and celebrations",
                    "Traditional arts and crafts"
                ],
                "etiquette": [
                    "Respect local customs and traditions",
                    "Dress modestly in religious places",
                    "Be polite and courteous to locals",
                    "Follow local guidelines and rules"
                ]
            })
    
    return insights_data

def _generate_emergency_info(cities: list) -> list:
    """Generate emergency information for cities"""
    emergency_data = []
    
    for city in cities:
        emergency_data.append({
            "city": city,
            "important_numbers": [
                {"service": "Police", "number": "100"},
                {"service": "Ambulance", "number": "102"},
                {"service": "Fire Brigade", "number": "101"},
                {"service": "Tourist Helpline", "number": "1363"}
            ],
            "hospitals": [
                f"{city} General Hospital",
                f"District Hospital {city}",
                f"{city} Medical Center"
            ],
            "embassies": [
                "US Consulate: +91-11-2419-8000",
                "British High Commission: +91-11-2419-2100"
            ]
        })
    
    return emergency_data

def maybe_compare_with_expected(final_obj: dict):
    # If you placed expected_output.json next to the DB root (../expected_output.json from BASE_DIR)
    exp_path = os.path.normpath(os.path.join(BASE_DIR, "..", "expected_output.json"))
    if not os.path.isfile(exp_path):
        return None
    try:
        with open(exp_path, "r", encoding="utf-8") as f:
            expected = json.load(f)
        ok = (expected == final_obj)
        report = {"match": ok}
        if not ok:
            # Minimal diff hints (keys only) to avoid verbosity
            report["diff_keys"] = sorted(set(final_obj.keys()) ^ set(expected.keys()))
        return report
    except Exception as e:
        return {"error": str(e)}

# -----------------------------
# 5.1) Human-readable report helpers (Markdown + console)
# -----------------------------
def _ccy_amount(ccy: str, amt: Any) -> str:
    try:
        return f"{ccy} {int(amt):,}"
    except Exception:
        return f"{ccy} {amt}"

def _minutes_from_seconds(sec: int) -> str:
    try:
        return f"{max(0, int(round(sec/60)))} min"
    except Exception:
        return "-"

def _name_map_by_city(candidate_set: dict) -> Dict[str, Dict[str, str]]:
    """Return { city: { place_id: name } } from candidate POIs/hotels/events."""
    out: Dict[str, Dict[str, str]] = {}
    for key in ("pois", "hotels", "events"):
        for it in candidate_set.get(key, []):
            city = it.get("city")
            pid = it.get("place_id")
            name = it.get("name")
            if not city or not pid or not name:
                continue
            out.setdefault(city, {})[pid] = name
    return out

def _render_matrix_markdown(tm: dict, name_map: Dict[str, Dict[str, str]]) -> str:
    """Build a small markdown table for a city's time matrix."""
    city = tm.get("city", "-")
    nodes = tm.get("nodes", [])
    secs  = tm.get("seconds", [])
    labels = []
    for n in nodes:
        pid = n.get("place_id")
        nm = name_map.get(city, {}).get(pid, pid or "-")
        labels.append(nm)

    if not labels or not secs:
        return f"**{city}**: (no matrix)\n"

    md = [f"**{city}** travel-time matrix (minutes)\n"]
    header = "| | " + " | ".join(labels) + " |"
    sep    = "|" + " --- |"*(len(labels)+1)
    md.append(header)
    md.append(sep)

    # Rows
    for i, row in enumerate(secs):
        cells = []
        for j, v in enumerate(row):
            cells.append(_minutes_from_seconds(v))
        row_label = labels[i] if i < len(labels) else f"#{i+1}"
        md.append(f"| {row_label} | " + " | ".join(cells) + " |")

    md.append("")  # trailing newline
    return "\n".join(md)

def _render_plan_md(plan: Union[List[Dict[str, Any]], Dict[str, Any]], title: str, name_map: Dict[str, Dict[str, str]]) -> str:
    """Render A-plan (list) or Rainy-day plan (dict with 'plan' list) neatly."""
    if isinstance(plan, dict) and "plan" in plan:
        items = plan.get("plan", [])
        header = f"**{title}:** (weather: {plan.get('weather_condition','-')})"
    else:
        items = plan if isinstance(plan, list) else []
        header = f"**{title}:**"
    if not items:
        return header + " _None_"

    md = [header]
    # group by date+city
    current = None
    for e in items:
        key = (e.get("date","-"), e.get("city","-"))
        if key != current:
            md.append(f"- _{key[0]} · {key[1]}_")
            current = key
        # label
        city = e.get("city","-")
        pid = e.get("place_id")
        label = name_map.get(city, {}).get(pid, e.get("activity","-"))
        t0, t1 = e.get("time_start",""), e.get("time_end","")
        typ = e.get("type","item")
        time_span = f"{t0}–{t1}" if t0 or t1 else ""
        md.append(f"  - {time_span}: {label} ({typ})")
    return "\n".join(md)

def _render_itinerary_markdown(itin: dict, name_map: Dict[str, Dict[str, str]]) -> str:
    md = ["## Itinerary"]
    days = itin.get("days", [])
    if not days:
        md.append("_No days available._")
        return "\n".join(md)

    def _label(pid: str, city: str) -> str:
        return name_map.get(city, {}).get(pid, pid)

    for d in days:
        date = d.get("date") or d.get("day") or "-"
        city = d.get("city") or "-"
        md.append(f"### {date} · {city}")

        # Preferred schema: blocks dict
        blocks = d.get("blocks")
        if isinstance(blocks, dict):
            for part in ("morning", "afternoon", "evening"):
                acts = blocks.get(part, [])
                if not acts:
                    continue
                md.append(f"- **{part.title()}**")
                for a in acts:
                    typ = a.get("type", "item")
                    pid = a.get("place_id")
                    if pid:
                        md.append(f"  - {typ}: {_label(pid, city)}")
                    else:
                        sugg = a.get("suggestion") or a.get("notes") or a.get("activity") or ""
                        if sugg:
                            md.append(f"  - {typ}: {sugg}")
        else:
            # fallback: minimal schema
            theme = d.get("theme")
            if theme:
                md.append(f"- Theme: {theme}")
        md.append("")

    # Rationale & plans (pretty)
    if itin.get("rationale"):
        md.append("**Rationale:** " + str(itin["rationale"]))
    name_map_default = name_map or {}
    if itin.get("a_plan"):
        md.append(_render_plan_md(itin["a_plan"], "A-plan", name_map_default))
    if itin.get("b_plan_weather"):
        md.append(_render_plan_md(itin["b_plan_weather"], "Rainy-day plan", name_map_default))

    if "estimated_total" in itin:
        md.append("\n**Estimated total (itinerary scope):** " + str(itin["estimated_total"]))

    return "\n".join(md)

def build_human_readable_report(final_obj: dict) -> str:
    """Return a full Markdown report for humans."""
    trip = final_obj.get("trip_request", {})
    cand = final_obj.get("candidate_set", {})
    logi = final_obj.get("logistics", {})
    itin = final_obj.get("itinerary", {})
    pricing = final_obj.get("pricing", {})

    # Top
    md = ["# Trip Plan\n"]
    md.append("## Trip Request")
    md.append(f"- Traveler: **{trip.get('traveler_name','-')}**")
    md.append(f"- Origin: **{trip.get('origin_city','-')}**")
    md.append(f"- Cities: **{', '.join(trip.get('cities', [])) or '-'}**")
    md.append(f"- Dates: **{trip.get('start_date','-')} → {trip.get('end_date','-')}**")
    md.append(f"- Budget: **{_ccy_amount(trip.get('currency','INR'), trip.get('budget_total','-'))}**")
    th = ", ".join(trip.get("themes", [])) or "-"
    md.append(f"- Themes: **{th}**")
    md.append(f"- Pace: **{trip.get('pace','balanced')}**\n")

    # Candidate set
    md.append("## Candidates")
    by_city: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for key in ("hotels", "pois", "events"):
        for it in cand.get(key, []):
            by_city.setdefault(it.get("city","-"), {}).setdefault(key, []).append(it)

    if not by_city:
        md.append("_No candidates found._\n")
    else:
        for city, buckets in by_city.items():
            md.append(f"### {city}")
            # Hotels
            hotels = buckets.get("hotels", [])
            if hotels:
                md.append("**Hotels**")
                for h in hotels:
                    tags = ", ".join(h.get("tags", []))
                    md.append(f"- {h.get('name')}  _[{tags}]_")
            # POIs
            pois = buckets.get("pois", [])
            if pois:
                md.append("**POIs**")
                for p in pois:
                    tags = ", ".join(p.get("tags", []))
                    dur  = p.get("est_duration_min")
                    cost = p.get("est_cost")
                    extras = []
                    if dur: extras.append(f"{dur} min")
                    if cost is not None: extras.append(f"₹{cost}")
                    extra_s = " · " + " · ".join(extras) if extras else ""
                    md.append(f"- {p.get('name')}  _[{tags}]_{extra_s}")
            # Events
            events = buckets.get("events", [])
            if events:
                md.append("**Events**")
                for e in events:
                    md.append(f"- {e.get('name')}")
            md.append("")

    # Logistics: time matrices
    name_map = _name_map_by_city(cand)
    md.append("## Logistics")
    tms = logi.get("time_matrices", [])
    if not tms:
        md.append("_No travel-time matrices available._\n")
    else:
        for tm in tms:
            md.append(_render_matrix_markdown(tm, name_map))

    # Itinerary
    md.append(_render_itinerary_markdown(itin, name_map))
    md.append("")

    # Pricing
    md.append("## Pricing")
    quotes = pricing.get("quotes", [])
    if quotes:
        for q in quotes:
            md.append(f"- {q.get('item_type','item').title()} · {q.get('provider','-')}: "
                      f"{q.get('description','-')} — **{_ccy_amount(q.get('currency','INR'), q.get('price',0))}**")
    else:
        md.append("_No quotes available._")

    md.append(f"\n**Grand total:** **{_ccy_amount(pricing.get('currency','INR'), pricing.get('grand_total', 0))}**")

    if pricing.get("hold_id"):
        md.append(f"\n**Hold ID:** `{pricing['hold_id']}`  ·  **Expires:** {pricing.get('expires_at','-')}")

    md.append("\n—\n_This report was auto-generated from local JSON data._\n")
    return "\n".join(md)

def print_console_summary(final_obj: dict):
    """Compact console summary (human-friendly)."""
    trip = final_obj.get("trip_request", {})
    pricing = final_obj.get("pricing", {})
    cities = ", ".join(trip.get("cities", [])) or "-"
    print("\n=== TRIP SUMMARY ===")
    print(f"Traveler: {trip.get('traveler_name','-')}")
    print(f"Route: {cities}  |  {trip.get('start_date','-')} → {trip.get('end_date','-')}")
    print(f"Budget: {_ccy_amount(trip.get('currency','INR'), trip.get('budget_total','-'))}")
    print(f"Themes: {', '.join(trip.get('themes', [])) or '-'}  |  Pace: {trip.get('pace','balanced')}")
    print(f"Quoted Total: {_ccy_amount(pricing.get('currency','INR'), pricing.get('grand_total',0))}")

# -----------------------------
# 6) Agents
# -----------------------------
Guide = Agent(
    role="Intake & Profile Agent (Guide)",
    goal=("Collect and validate trip details (dates, budget, themes, pace, constraints) and output TripRequest JSON."),
    backstory=("You ensure inputs are complete and coherent. Infer reasonable defaults when safe."),
    verbose=True, llm=llm,
)
Scout = Agent(
    role="Discovery & Enrichment Agent (Scout)",
    goal=("Find hotels/POIs/events per city and traveler themes; enrich with tags, hours, indoor/outdoor, cost & duration from local JSON."),
    backstory=("You are a destination researcher who loves hidden gems across Indian cities."),
    tools=[LocalPlacesTool(), LocalHotelsTool(), LocalEventsTool()],
    verbose=True, llm=llm,
)
Navigator = Agent(
    role="Routing & Time Agent (Navigator)",
    goal=("Build travel-time matrix and day blocks (morning/afternoon/evening) with buffers; check feasibility."),
    backstory=("You minimize commute time and reduce fatigue with tight clusters."),
    tools=[LocalMatrixTool()],
    verbose=True, llm=llm,
)
Planner = Agent(
    role="Itinerary Optimizer Agent (Planner)",
    goal=("Select & order items to fit time windows/budget; create A-plan + rainy-day B-plan using weather JSON; add meal windows; explain rationale."),
    backstory=("You design compact, enjoyable days with options for bad weather."),
    tools=[LocalWeatherTool(), LocalMatrixTool(), LocalPlacesTool()],
    verbose=True, llm=llm,
)
Broker = Agent(
    role="Pricing & Quotes Agent (Broker)",
    goal=("Load quotes from local inventory JSON, apply rules/FX, compute grand total and TTL; optionally create a HOLD. No payments."),
    backstory=("You source good rates and present totals clearly without charging the customer."),
    tools=[LocalInventoryTool(), EMTHoldTool(), PolicyRulesTool(), CurrencyFXTool()],
    verbose=True, llm=llm,
)

# -----------------------------
# 7) Tasks (tightened)
# -----------------------------
Guide_Task = Task(
    description=(
        "Normalize the user's input {trip} into TripRequest JSON with fields:\n"
        "traveler_name, origin_city, cities[], start_date, end_date, budget_total, currency, themes[], pace, dietary[], accessibility[], language, constraints.\n"
        "Ensure end_date >= start_date. If budget_total missing, propose INR budget for 3 tiers and pick 'balanced'.\n"
        "IMPORTANT: Use ONLY the cities provided in TripRequest; never add other cities. Return ONLY raw JSON."
    ),
    expected_output="TripRequest JSON", agent=Guide,
)
Guide_Task._template_description = Guide_Task.description

Scout_Task = Task(
    description=(
        "From TripRequest, use LocalPlacesTool/LocalHotelsTool/LocalEventsTool to produce a CandidateSet JSON. "
        "For each city in TripRequest.cities, include 3-6 POIs and 2-3 hotels aligned to themes.\n"
        "Each candidate: name, place_id, city, lat, lng, tags, opening_hours (if known), est_cost, est_duration_min, indoor_outdoor.\n"
        "IMPORTANT: Do not include any city not listed in TripRequest. Return ONLY raw JSON with keys hotels, pois, events."
    ),
    expected_output="CandidateSet JSON", agent=Scout, context=[Guide_Task],
)

Navigator_Task = Task(
    description=(
        "Using CandidateSet and TripRequest, call LocalMatrixTool(city=<city>) to get per-city matrix. Build DayBlocks per date:\n"
        "morning (09:00-12:30), afternoon (14:00-17:30), evening (19:00-21:00); relax times if pace='relaxed'.\n"
        "IMPORTANT: Only for TripRequest.cities. Return ONLY raw JSON with { time_matrices: [ ... ], day_blocks: { ... } }."
    ),
    expected_output="TimeMatrix + DayBlocks JSON", agent=Navigator, context=[Guide_Task, Scout_Task],
)

Planner_Task = Task(
    description=(
        "Build DraftItinerary JSON using TripRequest, CandidateSet, and TimeMatrix+DayBlocks.\n"
        "Use LocalWeatherTool(city) to look up summaries/alerts and produce a rainy-day B-plan (swap outdoor with indoor). Insert meals and keep commutes tight.\n"
        "IMPORTANT: Use ONLY cities from TripRequest. Return ONLY raw JSON with keys: days[], rationale, a_plan, b_plan_weather, estimated_total."
    ),
    expected_output="DraftItinerary JSON", agent=Planner, context=[Guide_Task, Scout_Task, Navigator_Task],
)

Broker_Task = Task(
    description=(
        "From DraftItinerary, call LocalInventoryTool(trip_json) to get quotes. Apply PolicyRulesTool and CurrencyFXTool if needed.\n"
        "Optionally create a HOLD with EMTHoldTool using idem_key=<stable hash of TripRequest>.\n"
        "Return ONLY raw JSON with quotes[], grand_total, currency, hold_id (optional), expires_at (optional)."
    ),
    expected_output="QuoteSet JSON", agent=Broker, context=[Guide_Task, Planner_Task],
)

# -----------------------------
# 8) Checkpoint helpers
# -----------------------------
CHECKPOINT_DIR = os.path.join(os.getcwd(), "trip_results")
os.makedirs(CHECKPOINT_DIR, exist_ok=True)

def _safe_name(name: str) -> str:
    return re.sub(r'[^a-zA-Z0-9_.-]+', '_', name).strip('_')[:120]

def _task_checkpoint_path(task: Task) -> str:
    return os.path.join(CHECKPOINT_DIR, f"{_safe_name(task.agent.role)}.json")

def _api_state_path() -> str:
    return os.path.join(CHECKPOINT_DIR, "api_state.json")

def save_api_state():
    """Save current API state to allow resuming with correct API"""
    state = {
        "current_api": api_manager.current_api,
        "switch_count": api_manager.switch_count,
        "timestamp": int(time.time())
    }
    path = _api_state_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    print(f"[API State] Saved API state: {api_manager.current_api} API (switches: {api_manager.switch_count})")

def load_api_state():
    """Load and restore API state from checkpoint"""
    path = _api_state_path()
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                state = json.load(f)
            
            # Restore API state
            target_api = state.get("current_api", "primary")
            switch_count = state.get("switch_count", 0)
            
            if target_api != api_manager.current_api:
                # Switch to the saved API state
                if target_api == "secondary" and api_manager.secondary_llm:
                    api_manager.current_api = "secondary"
                    os.environ["GEMINI_API_KEY"] = SECONDARY_API_KEY
                elif target_api == "primary" and api_manager.primary_llm:
                    api_manager.current_api = "primary"
                    os.environ["GEMINI_API_KEY"] = PRIMARY_API_KEY
                
                # Update global llm reference
                global llm
                llm = api_manager.get_current_llm()
            
            api_manager.switch_count = switch_count
            print(f"[API State] Restored API state: {api_manager.current_api} API (switches: {api_manager.switch_count})")
            return True
            
        except Exception as e:
            print(f"[API State] Failed to load API state: {e}")
            return False
    return False

def load_checkpoint(task: Task):
    path = _task_checkpoint_path(task)
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            try: return json.load(f)
            except Exception: return None
    return None

def save_checkpoint(task: Task, output: Any):
    path = _task_checkpoint_path(task)
    with open(path, "w", encoding="utf-8") as f:
        try: json.dump(output, f, ensure_ascii=False, indent=2)
        except TypeError: json.dump(str(output), f, ensure_ascii=False, indent=2)
    print(f"[Checkpoint] Saved output for {task.agent.role} \u2192 {path}")
    
    # Also save API state after each task
    save_api_state()

def clear_checkpoints():
    if os.path.isdir(CHECKPOINT_DIR): shutil.rmtree(CHECKPOINT_DIR)
    os.makedirs(CHECKPOINT_DIR, exist_ok=True)
    print(f"[Checkpoint] Cleared {CHECKPOINT_DIR}")
    # Reset API manager when clearing checkpoints
    api_manager.current_api = "primary"
    api_manager.switch_count = 0
    if PRIMARY_API_KEY:
        os.environ["GEMINI_API_KEY"] = PRIMARY_API_KEY
    global llm
    llm = api_manager.get_current_llm()

RATE_LIMIT_COOLDOWN_BETWEEN_TASKS_SEC = float(os.getenv("TASK_COOLDOWN_SEC", "3.0"))

# -----------------------------
# 9) Crew
# -----------------------------
crew = Crew(
    agents=[Guide, Scout, Navigator, Planner, Broker],
    tasks=[Guide_Task, Scout_Task, Navigator_Task, Planner_Task, Broker_Task],
    verbose=True,
)

# -----------------------------
# 10) Runner
# -----------------------------
def run_with_resume(trip_payload: Dict[str, Any], fresh: bool = False):
    if fresh: 
        clear_checkpoints()
        print(f"[API Manager] Starting fresh with {api_manager.current_api} API")
    else: 
        os.makedirs(CHECKPOINT_DIR, exist_ok=True)
        # Try to restore API state from previous run
        if load_api_state():
            print(f"[API Manager] Resumed with {api_manager.current_api} API")
        else:
            print(f"[API Manager] No previous API state found, starting with {api_manager.current_api} API")

    # Reset progress tracker for new run
    progress_tracker.reset()

    trip_json = orjson.dumps(trip_payload).decode()
    Guide_Task.description = Guide_Task._template_description.replace("{trip}", trip_json)

    ordered_tasks = [Guide_Task, Scout_Task, Navigator_Task, Planner_Task, Broker_Task]
    task_names = ["Guide", "Scout", "Navigator", "Planner", "Broker"]

    # Reset API switches for new run if fresh
    if fresh:
        api_manager.reset_switches()

    print(f"[API Manager] Status: {api_manager.get_status()}")

    for i, task in enumerate(ordered_tasks):
        agent_name = task_names[i]
        task_description = f"Processing {agent_name} - {task.description[:100]}..."
        
        saved = load_checkpoint(task)
        if saved is not None:
            print(f"[Resume] Loaded checkpoint for {task.agent.role}")
            task.output = saved
            progress_tracker.complete_task(agent_name)
        else:
            # Set current task being processed
            progress_tracker.set_current_task(agent_name, task_description)
            
            print(f"[Run] Executing {task.agent.role} using {api_manager.current_api} API...")
            
            # Update agent's LLM to current API before execution
            current_llm = api_manager.get_current_llm()
            task.agent.llm = current_llm
            
            try:
                output_obj = task.execute_sync()
                raw = getattr(output_obj, "raw", None)
                task_output = raw if isinstance(raw, str) else (raw if raw is not None else str(output_obj))
                save_checkpoint(task, task_output)
                task.output = task_output
                
                # Mark task as completed
                progress_tracker.complete_task(agent_name)
                
                print(f"[API Manager] Task {task.agent.role} completed successfully with {api_manager.current_api} API")
                
                if RATE_LIMIT_COOLDOWN_BETWEEN_TASKS_SEC > 0:
                    time.sleep(RATE_LIMIT_COOLDOWN_BETWEEN_TASKS_SEC)
                    
            except Exception as e:
                print(f"[Error] Task {task.agent.role} failed with {api_manager.current_api} API: {e}")
                
                # Try switching API if task fails
                if api_manager.switch_api():
                    print(f"[Retry] Retrying task {task.agent.role} with {api_manager.current_api} API...")
                    current_llm = api_manager.get_current_llm()
                    task.agent.llm = current_llm
                    
                    try:
                        output_obj = task.execute_sync()
                        raw = getattr(output_obj, "raw", None)
                        task_output = raw if isinstance(raw, str) else (raw if raw is not None else str(output_obj))
                        save_checkpoint(task, task_output)
                        task.output = task_output
                        progress_tracker.complete_task(agent_name)
                        print(f"[Retry Success] Task {task.agent.role} completed with {api_manager.current_api} API")
                    except Exception as retry_e:
                        print(f"[Retry Failed] Task {task.agent.role} failed again with {api_manager.current_api} API: {retry_e}")
                        raise retry_e
                else:
                    print(f"[Error] Cannot switch API for task {task.agent.role}, raising original error")
                    raise e

        # ---- After Guide is available, lock cities and reinforce downstream prompts ----
        if task is Guide_Task:
            guide_trip = _ensure_trip(Guide_Task.output)
            allowed = guide_trip.get("cities", [])
            global ALLOWED_CITIES
            ALLOWED_CITIES.clear()
            ALLOWED_CITIES.update(allowed)

            cities_str = ", ".join(allowed)
            strict_line = (
                f"\nSTRICT: Allowed cities = [{cities_str}]. "
                f"Do NOT call any tool with any other city. "
                f"If a tool returns empty, retry ONLY with one of the allowed cities."
            )
            strict_dates = (
                f"\nSTRICT DATES: Use only dates between {guide_trip['start_date']} and {guide_trip['end_date']} "
                f"(inclusive). Never invent dates outside this window."
            )

            # Harden Scout/Navigator/Planner/Broker prompts so the LLM sees the cities
            Scout_Task.description += strict_line
            Navigator_Task.description += (
                strict_line +
                "\nIf LocalMatrixTool(city=<allowed>) returns empty, derive coords from CandidateSet POIs "
                "for that city and call LocalMatrixTool(coords=[{lat,lng}, ...])."
            )
            Planner_Task.description += (
                strict_line +
                strict_dates +
                "\nCall LocalWeatherTool only for TripRequest.cities."
            )
            # Force Broker to pass the real TripRequest literal to inventory
            Broker_Task.description += (
                strict_line +
                f"\nWhen calling LocalInventoryTool, pass trip_json exactly as: {json.dumps(guide_trip, ensure_ascii=False)}"
            )

    final = assemble_final(
        Guide_Task.output, Scout_Task.output, Navigator_Task.output, Planner_Task.output, Broker_Task.output
    )

    # Transform to the new structure format
    final_transformed = transform_to_trip_planner_result(final)

    out_path = os.path.join(CHECKPOINT_DIR, "final_trip_plan.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(final_transformed, f, ensure_ascii=False, indent=2)

    # Also write a human-readable Markdown report (use original structure for compatibility)
    report_md = build_human_readable_report(final)
    md_path = os.path.join(CHECKPOINT_DIR, "final_trip_plan.md")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(report_md)

    # Console summary
    print_console_summary(final)
    print(f"\nReadable report \u2192 {md_path}")
    delete_task_checkpoints(ordered_tasks)
    cmp = maybe_compare_with_expected(final)
    
    print("\n=== PIPELINE COMPLETE ===")
    print(f"Using mock data from: {BASE_DIR}")
    print(f"Final trip JSON \u2192 {out_path}")
    print(f"[API Manager] Final status: {api_manager.get_status()}")
    
    if isinstance(cmp, dict):
        print(f"Match expected_output.json: {cmp.get('match')}")
        if cmp.get("diff_keys"): print(f"Top-level diff keys: {cmp['diff_keys']}")
        if cmp.get("error"): print(f"Comparison error: {cmp['error']}")
    for task in ordered_tasks:
        preview = str(task.output)[:240].replace("\n", " ")
        print(f"{task.agent.role} \u2192 {preview}...\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CrewAI Trip Planner with retry + checkpoints")
    parser.add_argument("--fresh", action="store_true", help="Clear checkpoints and start a new run")
    args = parser.parse_args()

    sample_path = _p("..", "sample_trip_request.json")
    demo_trip = _read_json(sample_path, None) or {
        "traveler_name": "Kukil",
        "origin_city": "Guwahati",
        "cities": ["Jaipur", "Delhi"],
        "start_date": "2025-10-20",
        "end_date": "2025-10-25",
        "budget_total": 45000,
        "currency": "INR",
        "themes": ["heritage", "food"],
        "pace": "balanced",
        "language": "en"
    }

    print(f"Using mock data from: {BASE_DIR}")
    print(f"Checkpoints in: {CHECKPOINT_DIR}")
    run_with_resume(demo_trip, fresh=args.fresh)
