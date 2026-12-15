#!/usr/bin/python3

import http.server
import importlib.util
import json
import math
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import ipaddress
import logging
import requests
import phonenumbers
from phonenumbers import carrier, geocoder, timezone as ph_timezone
from datetime import datetime, timezone
from pathlib import Path

try:
    import psutil
except ImportError:
    psutil = None

_LOG_LEVEL = os.environ.get("PHANTOM_TRACK_LOG_LEVEL", "WARNING").upper()
logging.basicConfig(
    level=getattr(logging, _LOG_LEVEL, logging.WARNING),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("phantom_track")

Bl   = '\033[30m'
Re   = '\033[1;31m'
Gr   = '\033[1;32m'
Ye   = '\033[1;33m'
Blu  = '\033[1;34m'
Mage = '\033[1;35m'
Cy   = '\033[1;36m'
Wh   = '\033[1;37m'
Rs   = '\033[0m'
Dim  = '\033[2m'
Bld  = '\033[1m'

TOOL_NAME    = "PHANTOM TRACK"
TOOL_VERSION = "2.1.0"
TOOL_AUTHOR  = "Alb4don"
USER_AGENT   = "PhantomTrack/3.1"

BRAZIL_AREA_CODES = {
    "11": "São Paulo - SP", "12": "São José dos Campos - SP", "13": "Santos - SP",
    "14": "Bauru - SP", "15": "Sorocaba - SP", "16": "Ribeirão Preto - SP",
    "17": "São José do Rio Preto - SP", "18": "Presidente Prudente - SP",
    "19": "Campinas - SP", "21": "Rio de Janeiro - RJ", "22": "Campos dos Goytacazes - RJ",
    "24": "Volta Redonda - RJ", "27": "Vitória - ES", "28": "Cachoeiro de Itapemirim - ES",
    "31": "Belo Horizonte - MG", "32": "Juiz de Fora - MG", "33": "Governador Valadares - MG",
    "34": "Uberlândia - MG", "35": "Poços de Caldas - MG", "37": "Divinópolis - MG",
    "38": "Montes Claros - MG", "41": "Curitiba - PR", "42": "Ponta Grossa - PR",
    "43": "Londrina - PR", "44": "Maringá - PR", "45": "Foz do Iguaçu - PR",
    "46": "Francisco Beltrão - PR", "47": "Joinville - SC", "48": "Florianópolis - SC",
    "49": "Chapecó - SC", "51": "Porto Alegre - RS", "53": "Pelotas - RS",
    "54": "Caxias do Sul - RS", "55": "Santa Maria - RS", "61": "Brasília - DF",
    "62": "Goiânia - GO", "63": "Palmas - TO", "64": "Rio Verde - GO",
    "65": "Cuiabá - MT", "66": "Rondonópolis - MT", "67": "Campo Grande - MS",
    "68": "Rio Branco - AC", "69": "Porto Velho - RO", "71": "Salvador - BA",
    "73": "Ilhéus - BA", "74": "Juazeiro - BA", "75": "Feira de Santana - BA",
    "77": "Vitória da Conquista - BA", "79": "Aracaju - SE", "81": "Recife - PE",
    "82": "Maceió - AL", "83": "João Pessoa - PB", "84": "Natal - RN",
    "85": "Fortaleza - CE", "86": "Teresina - PI", "87": "Petrolina - PE",
    "88": "Juazeiro do Norte - CE", "89": "Picos - PI", "91": "Belém - PA",
    "92": "Manaus - AM", "93": "Santarém - PA", "94": "Marabá - PA",
    "95": "Boa Vista - RR", "96": "Macapá - AP", "97": "Coari - AM",
    "98": "São Luís - MA", "99": "Imperatriz - MA",
}

BRAZIL_OPERATORS = {
    "Vivo":   ["11", "17", "15", "19", "21", "31", "41", "51", "61", "71", "81", "85", "91"],
    "Claro":  ["11", "21", "31", "41", "51", "61", "71", "81", "85", "91"],
    "TIM":    ["11", "21", "31", "41", "51", "61", "71", "81", "85", "91"],
    "Oi":     ["21", "31", "61", "71", "81", "85", "91"],
    "Nextel": ["11", "21"],
}

INT_COUNTRY_CODES = {
    "1":  "United States / Canada", "7":  "Russia / Kazakhstan",
    "20": "Egypt",  "27": "South Africa", "30": "Greece",
    "31": "Netherlands", "32": "Belgium",  "33": "France",
    "34": "Spain",  "36": "Hungary",  "39": "Italy",
    "40": "Romania", "41": "Switzerland", "43": "Austria",
    "44": "United Kingdom", "45": "Denmark", "46": "Sweden",
    "47": "Norway", "48": "Poland",   "49": "Germany",
    "51": "Peru",   "52": "Mexico",   "53": "Cuba",
    "54": "Argentina", "55": "Brazil", "56": "Chile",
    "57": "Colombia", "58": "Venezuela", "60": "Malaysia",
    "61": "Australia", "62": "Indonesia", "63": "Philippines",
    "64": "New Zealand", "65": "Singapore", "66": "Thailand",
    "81": "Japan",  "82": "South Korea", "84": "Vietnam",
    "86": "China",  "90": "Turkey",   "91": "India",
    "92": "Pakistan", "93": "Afghanistan", "94": "Sri Lanka",
    "95": "Myanmar", "98": "Iran",    "212": "Morocco",
    "213": "Algeria", "216": "Tunisia", "218": "Libya",
    "220": "Gambia", "221": "Senegal", "222": "Mauritania",
    "234": "Nigeria", "251": "Ethiopia", "254": "Kenya",
    "255": "Tanzania", "256": "Uganda", "260": "Zambia",
    "263": "Zimbabwe", "351": "Portugal", "352": "Luxembourg",
    "353": "Ireland", "354": "Iceland", "358": "Finland",
    "380": "Ukraine", "381": "Serbia", "385": "Croatia",
    "386": "Slovenia", "420": "Czech Republic", "421": "Slovakia",
    "966": "Saudi Arabia", "971": "UAE", "972": "Israel",
    "973": "Bahrain", "974": "Qatar", "975": "Bhutan",
    "977": "Nepal",  "994": "Azerbaijan", "995": "Georgia",
    "996": "Kyrgyzstan", "998": "Uzbekistan",
}

SUSPICIOUS_PATTERNS = [
    r"^(\d)\1{6,}",
    r"^1234567",
    r"^0987654",
    r"^000000",
    r"^111111",
]

USERNAME_FALSE_POSITIVE_SIGNALS = (
    "page not found",
    "user not found",
    "this account doesn't exist",
    "sorry, this page isn't available",
    "profile not found",
    "account suspended",
    "user doesn't exist",
    "no user found",
    "does not exist",
    "couldn't find",
    "not available",
    "user has been banned",
    "404",
)

USERNAME_PLATFORMS = [
    ("Facebook", "https://www.facebook.com/{}"),
    ("Twitter (X)", "https://www.twitter.com/{}"),
    ("Instagram", "https://www.instagram.com/{}/"),
    ("LinkedIn", "https://www.linkedin.com/in/{}"),
    ("GitHub", "https://www.github.com/{}"),
    ("Pinterest", "https://www.pinterest.com/{}/"),
    ("Tumblr", "https://www.tumblr.com/{}"),
    ("YouTube", "https://www.youtube.com/@{}"),
    ("SoundCloud", "https://soundcloud.com/{}"),
    ("Snapchat", "https://www.snapchat.com/add/{}"),
    ("TikTok", "https://www.tiktok.com/@{}"),
    ("Behance", "https://www.behance.net/{}"),
    ("Medium", "https://medium.com/@{}"),
    ("Quora", "https://www.quora.com/profile/{}"),
    ("Flickr", "https://www.flickr.com/people/{}"),
    ("Twitch", "https://www.twitch.tv/{}"),
    ("Dribbble", "https://www.dribbble.com/{}"),
    ("Telegram", "https://t.me/{}"),
    ("Reddit", "https://www.reddit.com/user/{}"),
    ("Keybase", "https://keybase.io/{}"),
    ("About.me", "https://about.me/{}"),
    ("Product Hunt", "https://www.producthunt.com/@{}"),
    ("Spotify", "https://open.spotify.com/user/{}"),
    ("Steam", "https://steamcommunity.com/id/{}"),
]


def clear():
    _ = os.system('cls' if os.name == 'nt' else 'clear')


def sanitize_input(text, max_len=256, allowed_chars=None):
    if not isinstance(text, str):
        return ""
    text = text.strip()[:max_len]
    if allowed_chars:
        text = re.sub(f"[^{re.escape(allowed_chars)}]", "", text)
    return text


def validate_ip(ip_str):
    try:
        ipaddress.ip_address(ip_str)
        return True
    except (ValueError, TypeError):
        return False


def haversine(lat1, lon1, lat2, lon2):
    radius = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2.0) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2.0) ** 2)
    a = max(0.0, min(1.0, a))
    return radius * 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def safe_get(url, timeout=10):
    try:
        return requests.get(
            url,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT},
            allow_redirects=True,
        )
    except requests.exceptions.RequestException as exc:
        logger.warning("request_failed type=%s", type(exc).__name__)
        return None


class IPWhoisProvider:
    BASE = "https://ipwho.is/"

    def get_location(self, ip):
        response = safe_get(f"{self.BASE}{ip}")
        if response is None or response.status_code != 200:
            return None
        try:
            data = response.json()
        except ValueError:
            return None
        if not isinstance(data, dict):
            return None
        if not data.get("success", True):
            return None
        return data


class IPApiCoProvider:
    BASE = "https://ipapi.co/"

    def get_location(self, ip):
        response = safe_get(f"{self.BASE}{ip}/json/")
        if response is None or response.status_code != 200:
            return None
        try:
            data = response.json()
        except ValueError:
            return None
        if not isinstance(data, dict) or data.get("error"):
            return None
        ip_resolved = data.get("ip") or ip
        return {
            "ip": ip_resolved,
            "type": "IPv6" if ":" in str(ip_resolved) else "IPv4",
            "success": True,
            "country": data.get("country_name") or "N/A",
            "country_code": data.get("country_code") or "N/A",
            "continent": data.get("continent_code") or "N/A",
            "continent_code": data.get("continent_code") or "N/A",
            "region": data.get("region") or "N/A",
            "region_code": data.get("region_code") or "N/A",
            "city": data.get("city") or "N/A",
            "postal": data.get("postal") or "N/A",
            "latitude": data.get("latitude", 0) or 0,
            "longitude": data.get("longitude", 0) or 0,
            "is_eu": bool(data.get("in_eu", False)),
            "calling_code": str(data.get("country_calling_code") or "").lstrip("+") or "N/A",
            "capital": data.get("country_capital") or "N/A",
            "borders": data.get("country_borders") or [],
            "flag": {"emoji": ""},
            "connection": {
                "asn": data.get("asn") or "N/A",
                "org": data.get("org") or "N/A",
                "isp": data.get("org") or "N/A",
                "domain": "N/A",
            },
            "timezone": {
                "id": data.get("timezone") or "N/A",
                "abbr": "N/A",
                "is_dst": False,
                "utc": data.get("utc_offset") or "N/A",
                "current_time": "N/A",
            },
        }


class _WebhookServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, handler):
        super().__init__(addr, handler)
        self._lock = threading.Lock()
        self._payload = None
        self._event = threading.Event()

    def capture(self, payload):
        if not isinstance(payload, dict):
            return
        if payload.get("status") != "success":
            return
        if "lat" not in payload or "lon" not in payload:
            return
        with self._lock:
            self._payload = payload
            self._event.set()

    def has_location(self):
        return self._event.is_set()

    def get_location(self):
        with self._lock:
            return self._payload


class _WebhookHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0 or length > 65536:
                self.send_response(400)
                self.end_headers()
                return
            body = self.rfile.read(length)
            payload = json.loads(body.decode("utf-8"))
            self.server.capture(payload)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
        except (ValueError, UnicodeDecodeError, OSError):
            try:
                self.send_response(400)
                self.end_headers()
            except OSError:
                pass

    def log_message(self, fmt, *args):
        return


class SeekerProvider:
    SEEKER_HOME = os.environ.get("SEEKER_HOME", "/opt/seeker")
    SEEKER_SCRIPT = "seeker.py"
    DEFAULT_TEMPLATE = 0
    DEFAULT_TIMEOUT = 90

    def __init__(self, seeker_home=None, template_index=None, timeout=None):
        self.seeker_home = Path(seeker_home or self.SEEKER_HOME)
        self.template_index = self.DEFAULT_TEMPLATE if template_index is None else int(template_index)
        self.timeout = self.DEFAULT_TIMEOUT if timeout is None else int(timeout)
        self.php_port = None
        self._server = None
        self._proc = None
        self._thread = None

    def _available(self):
        return (self.seeker_home / self.SEEKER_SCRIPT).is_file()

    def _template_count(self):
        try:
            path = self.seeker_home / "template" / "templates.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            items = data.get("templates")
            if isinstance(items, list):
                return len(items)
        except (OSError, ValueError):
            pass
        return 0

    def _valid_template(self):
        count = self._template_count()
        return 0 <= self.template_index < count

    def _dependencies_ok(self):
        if shutil.which("php") is None:
            return False
        for name in ("requests", "psutil", "packaging"):
            if importlib.util.find_spec(name) is None:
                return False
        return True

    @staticmethod
    def _free_port():
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    @staticmethod
    def _coerce_coordinate(value, limit):
        if value is None:
            return None
        text = str(value).replace("deg", "").strip()
        try:
            number = float(text)
        except ValueError:
            return None
        if math.isnan(number) or math.isinf(number):
            return None
        if abs(number) > limit:
            return None
        return number

    @staticmethod
    def _coerce_accuracy(value):
        if value is None:
            return None
        text = str(value).replace("meters", "").replace("meter", "").strip()
        try:
            number = float(text)
        except ValueError:
            return None
        if math.isnan(number) or math.isinf(number) or number < 0:
            return None
        return number

    def _kill_php(self):
        pid_file = self.seeker_home / "pid"
        try:
            if not pid_file.is_file():
                return
            raw = pid_file.read_text(encoding="utf-8").strip()
            pid = int(raw)
        except (OSError, ValueError):
            return
        if pid <= 0:
            return
        if psutil is not None:
            try:
                proc = psutil.Process(pid)
                if "php" not in proc.name().lower():
                    return
            except psutil.NoSuchProcess:
                return
            except psutil.AccessDenied:
                return
            except psutil.Error:
                pass
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass

    def _terminate(self, proc):
        if proc is None:
            return
        if proc.poll() is None:
            try:
                if os.name == "nt":
                    proc.send_signal(signal.CTRL_BREAK_EVENT)
                else:
                    proc.send_signal(signal.SIGINT)
                proc.wait(timeout=5)
            except (OSError, ValueError, subprocess.TimeoutExpired):
                try:
                    proc.terminate()
                    proc.wait(timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    try:
                        proc.kill()
                        proc.wait(timeout=5)
                    except OSError:
                        pass
        self._kill_php()

    def _launch(self, webhook_url, php_port):
        cmd = [
            sys.executable,
            str(self.seeker_home / self.SEEKER_SCRIPT),
            "-t", str(self.template_index),
            "-p", str(php_port),
            "--webhook", webhook_url,
        ]
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
        return subprocess.Popen(
            cmd,
            cwd=str(self.seeker_home),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
        )

    def start(self):
        if not self._available():
            logger.warning("seeker_not_found")
            return None
        if not self._valid_template():
            logger.warning("seeker_invalid_template")
            return None
        if not self._dependencies_ok():
            logger.warning("seeker_dependencies_missing")
            return None
        try:
            self._server = _WebhookServer(("127.0.0.1", 0), _WebhookHandler)
        except OSError:
            logger.warning("seeker_webhook_bind_failed")
            return None
        webhook_port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        self.php_port = self._free_port()
        webhook_url = f"http://127.0.0.1:{webhook_port}/"
        try:
            self._proc = self._launch(webhook_url, self.php_port)
        except OSError as exc:
            logger.warning("seeker_launch_failed type=%s", type(exc).__name__)
            self.stop()
            return None
        return self.php_port

    def _wait_payload(self, server, proc, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if server.has_location():
                return server.get_location()
            if proc.poll() is not None:
                return server.get_location()
            time.sleep(0.2)
        return server.get_location()

    def _build_result(self, payload):
        lat = self._coerce_coordinate(payload.get("lat"), 90.0)
        lon = self._coerce_coordinate(payload.get("lon"), 180.0)
        if lat is None or lon is None:
            return None
        acc = self._coerce_accuracy(payload.get("acc"))
        return {
            "ip": "N/A",
            "type": "GPS",
            "success": True,
            "country": "N/A",
            "country_code": "N/A",
            "continent": "N/A",
            "continent_code": "N/A",
            "region": "N/A",
            "region_code": "N/A",
            "city": "N/A",
            "postal": "N/A",
            "latitude": lat,
            "longitude": lon,
            "is_eu": False,
            "calling_code": "N/A",
            "capital": "N/A",
            "borders": [],
            "flag": {"emoji": ""},
            "connection": {"asn": "N/A", "org": "N/A", "isp": "N/A", "domain": "N/A"},
            "timezone": {"id": "N/A", "abbr": "N/A", "is_dst": False, "utc": "N/A", "current_time": "N/A"},
            "_accuracy_meters": acc,
            "_source": "seeker",
        }

    def wait(self):
        if self._proc is None or self._server is None:
            return None
        payload = self._wait_payload(self._server, self._proc, self.timeout)
        if payload is None:
            logger.warning("seeker_no_location exit=%s", self._proc.poll())
            return None
        result = self._build_result(payload)
        if result is None:
            logger.warning("seeker_invalid_payload")
            return None
        return result

    def stop(self):
        self._terminate(self._proc)
        self._proc = None
        if self._server is not None:
            try:
                self._server.shutdown()
                self._server.server_close()
            except OSError:
                pass
            self._server = None


class HighAccuracyGeolocationProvider:
    def __init__(self):
        self.primary = IPWhoisProvider()
        self.secondary = IPApiCoProvider()

    def _coords(self, data):
        try:
            lat = float(data.get("latitude", 0) or 0)
            lon = float(data.get("longitude", 0) or 0)
            return lat, lon
        except (ValueError, TypeError):
            return 0.0, 0.0

    def get_location(self, ip):
        main_data = self.primary.get_location(ip)
        if main_data is None:
            fallback = self.secondary.get_location(ip)
            if fallback is not None:
                logger.info("geolocation_fallback source=ipapi.co")
            return fallback
        lat1, lon1 = self._coords(main_data)
        alt = self.secondary.get_location(ip)
        if alt is not None:
            lat2, lon2 = self._coords(alt)
            if (lat1 != 0.0 or lon1 != 0.0) and (lat2 != 0.0 or lon2 != 0.0):
                distance = haversine(lat1, lon1, lat2, lon2)
                if distance <= 500.0:
                    main_data["latitude"] = round((lat1 + lat2) / 2.0, 6)
                    main_data["longitude"] = round((lon1 + lon2) / 2.0, 6)
                    main_data["_consensus"] = {
                        "sources": ["ipwho.is", "ipapi.co"],
                        "distance_km": round(distance, 2),
                    }
                    logger.info("consensus_applied distance_km=%s", round(distance, 2))
                else:
                    logger.warning("consensus_skipped distance_km=%s", round(distance, 2))
        return main_data


def estimate_location_accuracy(ip_data):
    accuracy_score = 0.0
    notes = []
    source = ip_data.get("_source")
    if source == "seeker":
        accuracy_score = 0.99
        notes.append("GPS-level accuracy via Seeker (browser Geolocation API)")
        meters = ip_data.get("_accuracy_meters")
        if isinstance(meters, (int, float)):
            notes.append(f"Reported accuracy radius: ±{round(meters)} meters")
        return round(accuracy_score * 100), notes
    conn = ip_data.get("connection") or {}
    org = str(conn.get("org", "") or "").lower()
    isp = str(conn.get("isp", "") or "").lower()
    if any(k in org for k in ("hosting", "cloud", "datacenter", "amazon", "google", "microsoft", "azure", "digital ocean")):
        accuracy_score += 0.2
        notes.append("Datacenter/Cloud IP - location may reflect server, not user")
    elif any(k in isp for k in ("mobile", "cellular", "wireless", "telecom")):
        accuracy_score += 0.6
        notes.append("Mobile carrier - city-level accuracy likely")
    else:
        accuracy_score += 0.75
        notes.append("Residential ISP - city-level accuracy expected")
    if ip_data.get("is_eu"):
        notes.append("EU IP - GDPR may limit granularity")
    consensus = ip_data.get("_consensus")
    if isinstance(consensus, dict):
        distance = consensus.get("distance_km")
        if isinstance(distance, (int, float)) and distance < 50:
            accuracy_score += 0.15
            notes.append("Multi-source consensus - high agreement between providers")
    return round(min(accuracy_score, 1.0) * 100), notes


def detect_ip_anomalies(ip_data):
    anomalies = []
    conn = ip_data.get("connection") or {}
    org = str(conn.get("org", "") or "").lower()
    if any(k in org for k in ("vpn", "proxy", "tor", "anonymous", "hide", "privacy")):
        anomalies.append("VPN/Proxy/Tor detected")
    if ip_data.get("type") == "IPv6":
        anomalies.append("IPv6 address - geolocation less precise")
    try:
        lat = float(ip_data.get("latitude", 0) or 0)
        lon = float(ip_data.get("longitude", 0) or 0)
        if lat == 0.0 and lon == 0.0:
            anomalies.append("Null Island coordinates (0,0) - geolocation failed")
    except (ValueError, TypeError):
        pass
    return anomalies


def analyze_phone_risk(parsed_number, number_str):
    risk_score = 0
    risk_notes = []
    cleaned = re.sub(r"\D", "", number_str)
    for pattern in SUSPICIOUS_PATTERNS:
        if re.search(pattern, cleaned[-10:]):
            risk_score += 30
            risk_notes.append("Sequential/repeated digit pattern detected")
            break
    if not phonenumbers.is_valid_number(parsed_number):
        risk_score += 50
        risk_notes.append("Number fails international validity check")
    if not phonenumbers.is_possible_number(parsed_number):
        risk_score += 40
        risk_notes.append("Number length/format not possible for region")
    ntype = phonenumbers.number_type(parsed_number)
    if ntype == phonenumbers.PhoneNumberType.VOIP:
        risk_score += 35
        risk_notes.append("VoIP number - commonly used for fraud")
    elif ntype == phonenumbers.PhoneNumberType.TOLL_FREE:
        risk_score += 15
        risk_notes.append("Toll-free number")
    elif ntype == phonenumbers.PhoneNumberType.PREMIUM_RATE:
        risk_score += 25
        risk_notes.append("Premium rate number")
    return min(risk_score, 100), risk_notes


def get_brazil_details(number_str):
    cleaned = re.sub(r"\D", "", number_str)
    if cleaned.startswith("55"):
        cleaned = cleaned[2:]
    if len(cleaned) < 10:
        return None
    ddd = cleaned[:2]
    local = cleaned[2:]
    details = {"ddd": ddd, "local": local}
    details["city_region"] = BRAZIL_AREA_CODES.get(ddd, "Unknown region")
    if len(local) == 9 and local[0] == "9":
        details["line_type"] = "Mobile (9-digit)"
        details["is_mobile"] = True
    elif len(local) == 8:
        details["line_type"] = "Fixed-line or older mobile"
        details["is_mobile"] = False
    else:
        details["line_type"] = "Unknown"
        details["is_mobile"] = None
    matched_ops = [op for op, areas in BRAZIL_OPERATORS.items() if ddd in areas]
    details["likely_operators"] = matched_ops if matched_ops else ["Unknown"]
    return details


def get_number_type_label(number_type):
    mapping = {
        phonenumbers.PhoneNumberType.MOBILE: "Mobile",
        phonenumbers.PhoneNumberType.FIXED_LINE: "Fixed-line",
        phonenumbers.PhoneNumberType.FIXED_LINE_OR_MOBILE: "Fixed-line or Mobile",
        phonenumbers.PhoneNumberType.TOLL_FREE: "Toll-free",
        phonenumbers.PhoneNumberType.PREMIUM_RATE: "Premium Rate",
        phonenumbers.PhoneNumberType.SHARED_COST: "Shared Cost",
        phonenumbers.PhoneNumberType.VOIP: "VoIP",
        phonenumbers.PhoneNumberType.PERSONAL_NUMBER: "Personal Number",
        phonenumbers.PhoneNumberType.PAGER: "Pager",
        phonenumbers.PhoneNumberType.UAN: "UAN",
        phonenumbers.PhoneNumberType.UNKNOWN: "Unknown",
    }
    return mapping.get(number_type, "Other")


def run_banner():
    clear()
    time.sleep(0.3)
    sys.stderr.write(f"""{Cy}
  ██████╗ ██╗  ██╗ █████╗ ███╗   ██╗████████╗ ██████╗ ███╗   ███╗
  ██╔══██╗██║  ██║██╔══██╗████╗  ██║╚══██╔══╝██╔═══██╗████╗ ████║
  ██████╔╝███████║███████║██╔██╗ ██║   ██║   ██║   ██║██╔████╔██║
  ██╔═══╝ ██╔══██║██╔══██║██║╚██╗██║   ██║   ██║   ██║██║╚██╔╝██║
  ██║     ██║  ██║██║  ██║██║ ╚████║   ██║   ╚██████╔╝██║ ╚═╝ ██║
  ╚═╝     ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝   ╚═╝    ╚═════╝ ╚═╝     ╚═╝
{Wh}
  ████████╗██████╗  █████╗  ██████╗██╗  ██╗
  ╚══██╔══╝██╔══██╗██╔══██╗██╔════╝██║ ██╔╝
     ██║   ██████╔╝███████║██║     █████╔╝
     ██║   ██╔══██╗██╔══██║██║     ██╔═██╗
     ██║   ██║  ██║██║  ██║╚██████╗██║  ██╗
     ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝╚═╝  ╚═╝
{Dim}
  {Cy}╔══════════════════════════════════════════════════════╗
  ║  {Wh}v{TOOL_VERSION} {Gr}OSINT Intelligence Framework{Cy}║
  ║  {Dim}By: Alb4don{Wh}|  {Gr}Version 2.1.0{Cy}        ║
  ║  {Ye}"The greatest asset of a modern investigator    ║
  ║        is not a magnifying glass,                    ║
  ║       but an internet connection." - Unknown{Cy}     ║
  ╚══════════════════════════════════════════════════════╝{Rs}
""")
    time.sleep(0.4)


def is_option(func):
    def wrapper(*args, **kwargs):
        run_banner()
        func(*args, **kwargs)
    return wrapper


@is_option
def IP_Track():
    raw = input(f"{Wh}\n  Enter IP target : {Gr}")
    ip = sanitize_input(raw, max_len=64, allowed_chars="0123456789abcdefABCDEF:.")
    if not ip:
        print(f"{Re}  [!] Empty input.{Rs}")
        return
    if not validate_ip(ip):
        print(f"{Re}  [!] Invalid IP address format.{Rs}")
        return
    print(f"\n  {Wh}Querying geolocation data...{Rs}")
    ip_data = HighAccuracyGeolocationProvider().get_location(ip)
    if not ip_data:
        print(f"{Re}  [!] Failed to reach geolocation API. Check connectivity.{Rs}")
        return
    accuracy_pct, acc_notes = estimate_location_accuracy(ip_data)
    anomalies = detect_ip_anomalies(ip_data)
    try:
        lat = float(ip_data.get("latitude", 0) or 0)
        lon = float(ip_data.get("longitude", 0) or 0)
    except (ValueError, TypeError):
        lat, lon = 0.0, 0.0
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"\n  {Wh}{'═' * 55}")
    print(f"  {Cy}  PHANTOM TRACK — IP INTELLIGENCE REPORT")
    print(f"  {Wh}{'═' * 55}")
    print(f"  {Dim}Query Time       : {Wh}{now}")
    print(f"  {Wh}IP Target        : {Gr}{ip}")
    print(f"  {Wh}IP Type          : {Gr}{ip_data.get('type', 'N/A')}")
    print(f"  {Wh}{'─' * 55}")
    print(f"  {Cy}[ GEOGRAPHIC LOCATION ]")
    flag = ip_data.get("flag") or {}
    print(f"  {Wh}Country          : {Gr}{ip_data.get('country', 'N/A')} ({ip_data.get('country_code', 'N/A')}) {flag.get('emoji', '')}")
    print(f"  {Wh}Continent        : {Gr}{ip_data.get('continent', 'N/A')} ({ip_data.get('continent_code', 'N/A')})")
    print(f"  {Wh}Region           : {Gr}{ip_data.get('region', 'N/A')} ({ip_data.get('region_code', 'N/A')})")
    print(f"  {Wh}City             : {Gr}{ip_data.get('city', 'N/A')}")
    print(f"  {Wh}Postal Code      : {Gr}{ip_data.get('postal', 'N/A')}")
    print(f"  {Wh}Latitude         : {Gr}{lat}")
    print(f"  {Wh}Longitude        : {Gr}{lon}")
    print(f"  {Wh}Maps (approx.)   : {Blu}https://www.google.com/maps/@{lat},{lon},12z")
    print(f"  {Wh}OSM Map          : {Blu}https://www.openstreetmap.org/?mlat={lat}&mlon={lon}&zoom=12")
    print(f"  {Wh}EU Member        : {Gr}{ip_data.get('is_eu', 'N/A')}")
    print(f"  {Wh}Calling Code     : {Gr}{ip_data.get('calling_code', 'N/A')}")
    print(f"  {Wh}Capital          : {Gr}{ip_data.get('capital', 'N/A')}")
    print(f"  {Wh}Borders          : {Gr}{ip_data.get('borders', 'N/A')}")
    print(f"  {Wh}{'─' * 55}")
    print(f"  {Cy}[ NETWORK / ASN ]")
    conn = ip_data.get("connection") or {}
    print(f"  {Wh}ASN              : {Gr}{conn.get('asn', 'N/A')}")
    print(f"  {Wh}Organization     : {Gr}{conn.get('org', 'N/A')}")
    print(f"  {Wh}ISP              : {Gr}{conn.get('isp', 'N/A')}")
    print(f"  {Wh}Domain           : {Gr}{conn.get('domain', 'N/A')}")
    print(f"  {Wh}{'─' * 55}")
    print(f"  {Cy}[ TIMEZONE ]")
    tz = ip_data.get("timezone") or {}
    print(f"  {Wh}TZ ID            : {Gr}{tz.get('id', 'N/A')}")
    print(f"  {Wh}Abbreviation     : {Gr}{tz.get('abbr', 'N/A')}")
    print(f"  {Wh}DST              : {Gr}{tz.get('is_dst', 'N/A')}")
    print(f"  {Wh}UTC Offset       : {Gr}{tz.get('utc', 'N/A')}")
    print(f"  {Wh}Current Time     : {Gr}{tz.get('current_time', 'N/A')}")
    print(f"  {Wh}{'─' * 55}")
    print(f"  {Cy}[ LOCATION ACCURACY ANALYSIS ]")
    bar_filled = "█" * (accuracy_pct // 10)
    bar_empty = "░" * (10 - accuracy_pct // 10)
    color = Gr if accuracy_pct >= 70 else (Ye if accuracy_pct >= 40 else Re)
    print(f"  {Wh}Accuracy Score   : {color}{bar_filled}{Dim}{bar_empty}{Rs} {color}{accuracy_pct}%")
    for note in acc_notes:
        print(f"  {Ye}  ↳ {note}")
    if anomalies:
        print(f"  {Wh}{'─' * 55}")
        print(f"  {Cy}[ ANOMALY / RISK DETECTION ]")
        for a in anomalies:
            print(f"  {Re}  ⚠  {a}")
    print(f"  {Wh}{'═' * 55}{Rs}")


@is_option
def phoneGW():
    raw = input(f"\n  {Wh}Enter phone number {Gr}(e.g. +5544999999999 or +6281xxxxxxxxx){Wh}: {Gr}")
    user_phone = sanitize_input(raw, max_len=20, allowed_chars="+0123456789 -()")
    if not user_phone:
        print(f"{Re}  [!] Empty input.{Rs}")
        return
    digits = re.sub(r"\D", "", user_phone)
    if len(digits) < 2:
        print(f"{Re}  [!] Number too short.{Rs}")
        return
    cc2 = digits[:2]
    cc3 = digits[:3]
    detected_country = INT_COUNTRY_CODES.get(cc3) or INT_COUNTRY_CODES.get(cc2)
    if user_phone.startswith("+55") or (user_phone.startswith("55") and not user_phone.startswith("+")):
        default_region = "BR"
    elif user_phone.startswith("+62") or (not user_phone.startswith("+") and user_phone.startswith("0")):
        default_region = "ID"
    else:
        default_region = None
    try:
        if default_region:
            parsed = phonenumbers.parse(user_phone, default_region)
        else:
            parsed = phonenumbers.parse(user_phone)
    except phonenumbers.NumberParseException:
        print(f"{Re}  [!] Could not parse phone number format.{Rs}")
        return
    region_code = phonenumbers.region_code_for_number(parsed)
    provider = carrier.name_for_number(parsed, "en")
    location_en = geocoder.description_for_number(parsed, "en")
    location_pt = geocoder.description_for_number(parsed, "pt")
    is_valid = phonenumbers.is_valid_number(parsed)
    is_possible = phonenumbers.is_possible_number(parsed)
    fmt_intl = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL)
    fmt_e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    fmt_national = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL)
    number_type = phonenumbers.number_type(parsed)
    type_label = get_number_type_label(number_type)
    tz_list = ph_timezone.time_zones_for_number(parsed)
    tz_str = ", ".join(tz_list) if tz_list else "N/A"
    risk_score, risk_notes = analyze_phone_risk(parsed, user_phone)
    is_brazil = (parsed.country_code == 55)
    brazil_details = get_brazil_details(user_phone) if is_brazil else None
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"\n  {Wh}{'═' * 55}")
    print(f"  {Cy}  PHANTOM TRACK — PHONE INTELLIGENCE REPORT")
    print(f"  {Wh}{'═' * 55}")
    print(f"  {Dim}Query Time           : {Wh}{now}")
    print(f"  {Wh}{'─' * 55}")
    print(f"  {Cy}[ NUMBER DETAILS ]")
    print(f"  {Wh}International Format : {Gr}{fmt_intl}")
    print(f"  {Wh}E.164 Format         : {Gr}{fmt_e164}")
    print(f"  {Wh}National Format      : {Gr}{fmt_national}")
    print(f"  {Wh}Country Code         : {Gr}+{parsed.country_code}")
    print(f"  {Wh}National Number      : {Gr}{parsed.national_number}")
    print(f"  {Wh}Extension            : {Gr}{parsed.extension or 'None'}")
    print(f"  {Wh}{'─' * 55}")
    print(f"  {Cy}[ GEOGRAPHIC INFO ]")
    print(f"  {Wh}Region Code          : {Gr}{region_code or 'N/A'}")
    print(f"  {Wh}Location (EN)        : {Gr}{location_en or 'N/A'}")
    print(f"  {Wh}Location (PT)        : {Gr}{location_pt or 'N/A'}")
    print(f"  {Wh}Country (detected)   : {Gr}{detected_country or 'N/A'}")
    print(f"  {Wh}Timezone(s)          : {Gr}{tz_str}")
    print(f"  {Wh}{'─' * 55}")
    print(f"  {Cy}[ CARRIER / TYPE ]")
    print(f"  {Wh}Operator (known)     : {Gr}{provider or 'N/A'}")
    print(f"  {Wh}Number Type          : {Gr}{type_label}")
    valid_color = Gr if is_valid else Re
    poss_color = Gr if is_possible else Re
    print(f"  {Wh}Valid Number         : {valid_color}{is_valid}")
    print(f"  {Wh}Possible Number      : {poss_color}{is_possible}")
    if is_brazil and brazil_details:
        print(f"  {Wh}{'─' * 55}")
        print(f"  {Cy}[ BRAZIL-SPECIFIC ANALYSIS ]")
        print(f"  {Wh}DDD (Area Code)      : {Gr}{brazil_details['ddd']}")
        print(f"  {Wh}City / Region        : {Gr}{brazil_details['city_region']}")
        print(f"  {Wh}Line Type            : {Gr}{brazil_details['line_type']}")
        ops = ", ".join(brazil_details["likely_operators"])
        print(f"  {Wh}Likely Operators     : {Gr}{ops}")
        if brazil_details.get("is_mobile"):
            print(f"  {Ye}  ↳ 9-digit mobile numbers indicate post-2012 format (ANATEL regulation)")
    print(f"  {Wh}{'─' * 55}")
    print(f"  {Cy}[ RISK / ANOMALY ANALYSIS ]")
    risk_color = Gr if risk_score < 30 else (Ye if risk_score < 60 else Re)
    bar_f = "█" * (risk_score // 10)
    bar_e = "░" * (10 - risk_score // 10)
    print(f"  {Wh}Risk Score           : {risk_color}{bar_f}{Dim}{bar_e}{Rs} {risk_color}{risk_score}%")
    if risk_notes:
        for rn in risk_notes:
            print(f"  {Ye}  ⚠  {rn}")
    else:
        print(f"  {Gr}  ✓  No anomalies detected")
    print(f"  {Wh}{'═' * 55}{Rs}")


@is_option
def TrackLu():
    try:
        raw = input(f"\n  {Wh}Enter Username : {Gr}")
        username = sanitize_input(
            raw,
            max_len=50,
            allowed_chars="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-",
        )
        if not username:
            print(f"{Re}  [!] Invalid username.{Rs}")
            return
        results = {}
        found_count = 0
        checked_count = 0
        print(f"\n  {Wh}Scanning {len(USERNAME_PLATFORMS)} platforms for {Gr}{username}{Wh}...{Rs}")
        for site_name, template in USERNAME_PLATFORMS:
            url = template.format(username)
            response = safe_get(url, timeout=8)
            checked_count += 1
            if response is None:
                results[site_name] = {"status": "timeout", "url": url, "found": False}
            elif response.status_code == 200:
                body_lower = response.text.lower()
                if any(signal in body_lower for signal in USERNAME_FALSE_POSITIVE_SIGNALS):
                    results[site_name] = {"status": "not_found", "url": url, "found": False}
                else:
                    results[site_name] = {"status": "found", "url": url, "found": True}
                    found_count += 1
            elif response.status_code == 404:
                results[site_name] = {"status": "not_found", "url": url, "found": False}
            elif response.status_code in (301, 302):
                results[site_name] = {"status": "redirect", "url": url, "found": False}
            elif response.status_code == 429:
                results[site_name] = {"status": "rate_limited", "url": url, "found": False}
            else:
                results[site_name] = {"status": f"http_{response.status_code}", "url": url, "found": False}
        print(f"\n  {Wh}{'═' * 55}")
        print(f"  {Cy}  PHANTOM TRACK — USERNAME INTELLIGENCE REPORT")
        print(f"  {Wh}{'═' * 55}")
        print(f"  {Wh}Target Username  : {Gr}{username}")
        print(f"  {Wh}Platforms Scanned: {Gr}{checked_count}")
        print(f"  {Wh}Profiles Found   : {Gr}{found_count}")
        print(f"  {Wh}{'─' * 55}")
        print(f"  {Cy}[ FOUND PROFILES ]{Rs}")
        any_found = False
        for site, data in results.items():
            if data["found"]:
                any_found = True
                print(f"  {Gr}  ✓  {Wh}{site:<20} {Gr}{data['url']}")
        if not any_found:
            print(f"  {Dim}  No profiles found on scanned platforms.")
        print(f"\n  {Cy}[ NOT FOUND / UNAVAILABLE ]{Rs}")
        status_map = {
            "not_found": f"{Dim}Not found",
            "timeout": f"{Ye}Timeout",
            "redirect": f"{Ye}Redirect",
            "rate_limited": f"{Ye}Rate limited",
        }
        for site, data in results.items():
            if not data["found"]:
                status_label = status_map.get(data["status"], f"{Re}{data['status']}")
                print(f"  {Dim}  ✗  {Wh}{site:<20} {status_label}{Rs}")
        print(f"  {Wh}{'─' * 55}")
        print(f"  {Ye}  Note: 200 OK with false-positive detection applied.{Rs}")
        print(f"  {Ye}  Some platforms may block automated requests.{Rs}")
        print(f"  {Wh}{'═' * 55}{Rs}")
    except KeyboardInterrupt:
        print(f"\n{Re}  [!] Interrupted.{Rs}")


@is_option
def showIP():
    print(f"\n  {Wh}Fetching your public IP...{Rs}")
    r4 = safe_get("https://api.ipify.org/")
    r6 = safe_get("https://api6.ipify.org/")
    print(f"\n  {Wh}{'═' * 50}")
    print(f"  {Cy}  PHANTOM TRACK — YOUR IP ADDRESS")
    print(f"  {Wh}{'═' * 50}")
    if r4 and r4.status_code == 200:
        v4 = sanitize_input(r4.text.strip(), max_len=45, allowed_chars="0123456789abcdefABCDEF:.")
        if v4:
            print(f"  {Wh}IPv4 Address : {Gr}{v4}")
        else:
            print(f"  {Wh}IPv4 Address : {Re}Unavailable")
    else:
        print(f"  {Wh}IPv4 Address : {Re}Unavailable")
    if r6 and r6.status_code == 200:
        v6 = sanitize_input(r6.text.strip(), max_len=64, allowed_chars="0123456789abcdefABCDEF:.")
        if v6 and ":" in v6:
            print(f"  {Wh}IPv6 Address : {Gr}{v6}")
        else:
            print(f"  {Wh}IPv6 Address : {Dim}Not available (no IPv6 connectivity)")
    else:
        print(f"  {Wh}IPv6 Address : {Dim}Not available")
    print(f"  {Wh}{'═' * 50}{Rs}")


@is_option
def AIAssist():
    print(f"\n  {Wh}{'═' * 55}")
    print(f"  {Cy}  PHANTOM TRACK — AI CONTEXT ANALYZER")
    print(f"  {Wh}{'═' * 55}")
    print(f"  {Gr}  Analyze suspicious indicators without external APIs.")
    print(f"  {Wh}{'─' * 55}")
    print(f"  {Wh}  Select analysis type:")
    print(f"  {Wh}  [{Gr}1{Wh}] Analyze Phone Number")
    print(f"  {Wh}  [{Gr}2{Wh}] Analyze IP Address")
    print(f"  {Wh}  [{Gr}3{Wh}] Analyze Username pattern")
    print(f"  {Wh}  [{Gr}0{Wh}] Back")
    print(f"  {Wh}{'─' * 55}")
    choice = input(f"  {Wh}Select: {Gr}").strip()
    if choice == "1":
        raw = input(f"\n  {Wh}Enter phone number: {Gr}")
        num = sanitize_input(raw, max_len=20, allowed_chars="+0123456789 -()")
        if not num:
            print(f"{Re}  [!] Empty input.{Rs}")
            return
        try:
            parsed = phonenumbers.parse(num, None)
        except phonenumbers.NumberParseException:
            try:
                parsed = phonenumbers.parse(num, "ID")
            except phonenumbers.NumberParseException:
                print(f"{Re}  [!] Could not parse phone number.{Rs}")
                return
        risk, notes = analyze_phone_risk(parsed, num)
        ntype = get_number_type_label(phonenumbers.number_type(parsed))
        region = phonenumbers.region_code_for_number(parsed)
        loc = geocoder.description_for_number(parsed, "en")
        valid = phonenumbers.is_valid_number(parsed)
        print(f"\n  {Cy}[ AI ANALYSIS — PHONE ]{Rs}")
        print(f"  {Wh}Number        : {Gr}{phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL)}")
        print(f"  {Wh}Region        : {Gr}{region or 'Unknown'}")
        print(f"  {Wh}Location      : {Gr}{loc or 'Unknown'}")
        print(f"  {Wh}Type          : {Gr}{ntype}")
        print(f"  {Wh}Valid         : {Gr if valid else Re}{valid}")
        risk_color = Gr if risk < 30 else (Ye if risk < 60 else Re)
        print(f"  {Wh}Risk Score    : {risk_color}{risk}%")
        if notes:
            for n in notes:
                print(f"  {Ye}  ⚠  {n}")
        if risk < 30:
            print(f"\n  {Gr}  ✓ Low risk indicators. Number appears legitimate.")
        elif risk < 60:
            print(f"\n  {Ye}  ⚠ Moderate risk. Verify through additional channels.")
        else:
            print(f"\n  {Re}  ✗ High risk. Strong indicators of fraudulent/unusual number.")
    elif choice == "2":
        raw = input(f"\n  {Wh}Enter IP address: {Gr}")
        ip = sanitize_input(raw, max_len=64, allowed_chars="0123456789abcdefABCDEF:.")
        if not validate_ip(ip):
            print(f"{Re}  [!] Invalid IP.{Rs}")
            return
        data = HighAccuracyGeolocationProvider().get_location(ip)
        if not data:
            print(f"{Re}  [!] Network error.{Rs}")
            return
        acc, notes = estimate_location_accuracy(data)
        anomalies = detect_ip_anomalies(data)
        risk_score = 100 - acc
        if anomalies:
            risk_score = min(risk_score + 20 * len(anomalies), 100)
        risk_color = Gr if risk_score < 30 else (Ye if risk_score < 60 else Re)
        print(f"\n  {Cy}[ AI ANALYSIS — IP ]{Rs}")
        print(f"  {Wh}IP            : {Gr}{ip}")
        print(f"  {Wh}Country       : {Gr}{data.get('country', 'N/A')}")
        print(f"  {Wh}City          : {Gr}{data.get('city', 'N/A')}")
        print(f"  {Wh}ISP           : {Gr}{(data.get('connection') or {}).get('isp', 'N/A')}")
        print(f"  {Wh}Accuracy Est. : {Gr}{acc}%")
        print(f"  {Wh}Risk Score    : {risk_color}{risk_score}%")
        for n in notes:
            print(f"  {Ye}  ↳ {n}")
        for a in anomalies:
            print(f"  {Re}  ⚠  {a}")
        if risk_score < 30:
            print(f"\n  {Gr}  ✓ Low risk. Likely residential/legitimate IP.")
        elif risk_score < 60:
            print(f"\n  {Ye}  ⚠ Moderate risk. Could be shared/NAT/mobile.")
        else:
            print(f"\n  {Re}  ✗ High risk. Likely VPN/Proxy/Datacenter.")
    elif choice == "3":
        raw = input(f"\n  {Wh}Enter username to analyze: {Gr}")
        username = sanitize_input(raw, max_len=50)
        if not username:
            print(f"{Re}  [!] Empty input.{Rs}")
            return
        notes = []
        score = 0
        if re.search(r"\d{4,}", username):
            notes.append("Contains 4+ consecutive digits (common in generated usernames)")
            score += 20
        if re.search(r"[_.\-]{2,}", username):
            notes.append("Multiple consecutive special chars")
            score += 15
        if len(username) > 30:
            notes.append("Unusually long username")
            score += 10
        if re.search(r"^[a-z]{6,12}\d{2,4}$", username, re.I):
            notes.append("Pattern: letters + trailing digits (very common for bots/bulk accounts)")
            score += 25
        if re.search(r"(admin|support|official|help|team|staff)", username, re.I):
            notes.append("Impersonation keyword detected")
            score += 35
        risk_color = Gr if score < 30 else (Ye if score < 60 else Re)
        print(f"\n  {Cy}[ AI ANALYSIS — USERNAME ]{Rs}")
        print(f"  {Wh}Username      : {Gr}{username}")
        print(f"  {Wh}Length        : {Gr}{len(username)}")
        print(f"  {Wh}Risk Score    : {risk_color}{score}%")
        if notes:
            for n in notes:
                print(f"  {Ye}  ⚠  {n}")
        else:
            print(f"  {Gr}  ✓ No suspicious patterns detected.")
    print(f"  {Wh}{'═' * 55}{Rs}")


@is_option
def SeekerCapture():
    print(f"\n  {Wh}{'═' * 55}")
    print(f"  {Cy}  PHANTOM TRACK — SEEKER LOCATION CAPTURE")
    print(f"  {Wh}{'═' * 55}")
    print(f"  {Gr}  Consent-based GPS capture via the Seeker project.")
    print(f"  {Ye}  Use only against authorized targets.{Rs}")
    print(f"  {Wh}{'─' * 55}")
    raw_label = input(f"  {Wh}Target label (optional): {Gr}")
    label = sanitize_input(raw_label, max_len=64, allowed_chars="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ._-")
    provider = SeekerProvider()
    port = provider.start()
    if port is None:
        print(f"{Re}  [!] Seeker could not be started.{Rs}")
        print(f"  {Ye}  Verify SEEKER_HOME, PHP in PATH, and Python packages:{Rs}")
        print(f"  {Ye}  requests, psutil, packaging.{Rs}")
        return
    print(f"\n  {Wh}Seeker is running. Expose this URL through a tunnel:{Rs}")
    print(f"  {Blu}  http://127.0.0.1:{port}/{Rs}")
    print(f"  {Ye}  Example: ngrok http {port}{Rs}")
    print(f"  {Ye}  Send the public link only to an authorized target.{Rs}")
    print(f"\n  {Wh}Waiting for the target to grant location permission...{Rs}")
    try:
        result = provider.wait()
    finally:
        provider.stop()
    if result is None:
        print(f"{Re}  [!] No location was captured before timeout or Seeker exit.{Rs}")
        return
    accuracy_pct, acc_notes = estimate_location_accuracy(result)
    lat = result["latitude"]
    lon = result["longitude"]
    acc = result.get("_accuracy_meters")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"\n  {Wh}{'═' * 55}")
    print(f"  {Cy}  PHANTOM TRACK — SEEKER LOCATION REPORT")
    print(f"  {Wh}{'═' * 55}")
    print(f"  {Dim}Query Time       : {Wh}{now}")
    print(f"  {Wh}Label            : {Gr}{label or 'N/A'}")
    print(f"  {Wh}Source           : {Gr}Seeker (browser Geolocation API)")
    print(f"  {Wh}Latitude         : {Gr}{lat}")
    print(f"  {Wh}Longitude        : {Gr}{lon}")
    if acc is not None:
        print(f"  {Wh}Accuracy         : {Gr}±{round(acc)} meters")
    print(f"  {Wh}Accuracy Score   : {Gr}{accuracy_pct}%")
    for note in acc_notes:
        print(f"  {Ye}  ↳ {note}")
    print(f"  {Wh}Google Maps      : {Blu}https://www.google.com/maps/@{lat},{lon},17z")
    print(f"  {Wh}OpenStreetMap    : {Blu}https://www.openstreetmap.org/?mlat={lat}&mlon={lon}&zoom=17")
    print(f"  {Wh}{'─' * 55}")
    print(f"  {Ye}  Accuracy depends on target GPS hardware, browser, and calibration.{Rs}")
    print(f"  {Ye}  Seeker falls back to IP geolocation or cached coordinates without GPS.{Rs}")
    print(f"  {Wh}{'═' * 55}{Rs}")


options = [
    {"num": 1, "text": "IP Tracker", "func": IP_Track},
    {"num": 2, "text": "Show Your IP", "func": showIP},
    {"num": 3, "text": "Phone Number Tracker", "func": phoneGW},
    {"num": 4, "text": "Username Tracker", "func": TrackLu},
    {"num": 5, "text": "AI Context Analyzer", "func": AIAssist},
    {"num": 6, "text": "Seeker Location Capture", "func": SeekerCapture},
    {"num": 0, "text": "Exit", "func": None},
]


def is_in_options(num):
    return any(o["num"] == num for o in options)


def option_text():
    lines = ""
    for opt in options:
        num_color = Re if opt["num"] == 0 else Gr
        lines += f"  {Wh}[{num_color}{opt['num']}{Wh}] {Gr}{opt['text']}{Rs}\n"
    return lines


def option():
    clear()
    sys.stderr.write(f"""{Cy}
  ██████╗ ██╗  ██╗ █████╗ ███╗   ██╗████████╗ ██████╗ ███╗   ███╗
  ██╔══██╗██║  ██║██╔══██╗████╗  ██║╚══██╔══╝██╔═══██╗████╗ ████║
  ██████╔╝███████║███████║██╔██╗ ██║   ██║   ██║   ██║██╔████╔██║
  ██╔═══╝ ██╔══██║██╔══██║██║╚██╗██║   ██║   ██║   ██║██║╚██╔╝██║
  ██║     ██║  ██║██║  ██║██║ ╚████║   ██║   ╚██████╔╝██║ ╚═╝ ██║
  ╚═╝     ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝   ╚═╝    ╚═════╝ ╚═╝     ╚═╝

  {Wh}████████╗██████╗  █████╗  ██████╗██╗  ██╗
  ╚══██╔══╝██╔══██╗██╔══██╗██╔════╝██║ ██╔╝
     ██║   ██████╔╝███████║██║     █████╔╝
     ██║   ██╔══██╗██╔══██║██║     ██╔═██╗
     ██║   ██║  ██║██║  ██║╚██████╗██║  ██╗
     ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝╚═╝  ╚═╝

  {Dim}v{TOOL_VERSION}  |  {Gr}OSINT Intelligence Framework  {Dim}|  By: Alb4don{Rs}
  {Ye}  "The greatest asset of a modern investigator is not a magnifying glass,                    
                   but an internet connection." - Unknown{Rs}

  {Wh}{'─' * 55}{Rs}
""")
    sys.stderr.write(option_text())
    sys.stderr.write(f"\n  {Wh}{'─' * 55}{Rs}\n")


def call_option(opt):
    for option_item in options:
        if option_item["num"] == opt:
            func = option_item.get("func")
            if func is not None:
                func()
            return
    raise ValueError("Option not found")


def execute_option(opt):
    try:
        call_option(opt)
    except ValueError:
        print(f"{Re}  [!] Invalid option.{Rs}")
        time.sleep(2)


def main():
    while True:
        clear()
        option()
        time.sleep(0.2)
        try:
            raw = input(f"\n  {Wh}[ + ] {Gr}Select Option : {Wh}")
            opt = int(raw)
        except ValueError:
            print(f"\n  {Re}[!] Please enter a number.{Rs}")
            time.sleep(1.5)
            continue
        except KeyboardInterrupt:
            print(f"\n  {Re}[!] Exit{Rs}")
            time.sleep(1)
            sys.exit(0)
        if opt == 0:
            print(f"\n  {Re}[!] Exit{Rs}")
            time.sleep(1)
            break
        if not is_in_options(opt):
            print(f"{Re}  [!] Invalid option. Please choose from menu.{Rs}")
            time.sleep(1.5)
            continue
        execute_option(opt)
        try:
            input(f"\n  {Wh}[ {Gr}+ {Wh}] Press enter to continue")
        except KeyboardInterrupt:
            print(f"\n  {Re}[!] Interrupted. Returning to menu...{Rs}")
            time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n  {Re}[!] Exit{Rs}")
        time.sleep(1)
        sys.exit(0)
    except Exception as exc:
        logger.critical("fatal_error type=%s", type(exc).__name__)
        print(f"\n  {Re}[!] An unexpected error occurred. Please try again.{Rs}")
        sys.exit(1)
