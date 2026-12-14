import random
import time
from datetime import datetime

import psutil
import requests

LHM_URL = "http://localhost:8085/data.json"
LHM_RETRY_S = 60      # after a failed probe, skip LibreHardwareMonitor for this long
_lhm_retry_at = 0.0

# The first cpu_percent(interval=None) call always returns 0.0; prime it here
# so the first stored reading is real.
psutil.cpu_percent(interval=None)


def _sensor_value(value, unit):
    """Parse a LibreHardwareMonitor value like '45.0 °C' or '45,0 °C'; None if unreadable."""
    try:
        return float(value.replace(unit, "").strip().replace(",", "."))
    except ValueError:
        return None


def get_real_temp_power():
    """
    Try to read real CPU temperature and power from LibreHardwareMonitor.

    When it isn't running, the probe would cost up to the timeout on every
    reading, so failures back off for LHM_RETRY_S seconds.
    """
    global _lhm_retry_at
    if time.monotonic() < _lhm_retry_at:
        return None, None
    try:
        response = requests.get(LHM_URL, timeout=1)
        data = response.json()

        temperature = None
        power = None

        def extract(node):
            nonlocal temperature, power
            if isinstance(node, dict):
                text = node.get("Text", "")
                value = node.get("Value", "")
                if "CPU Package" in text:
                    if temperature is None and value.endswith("°C"):
                        temperature = _sensor_value(value, "°C")
                    if power is None and value.endswith(" W"):
                        power = _sensor_value(value, " W")
                for child in node.get("Children", []):
                    extract(child)

        extract(data)
        return temperature, power

    except Exception:
        _lhm_retry_at = time.monotonic() + LHM_RETRY_S
        return None, None


def get_data():
    cpu = psutil.cpu_percent(interval=None)
    memory = psutil.virtual_memory().percent

    temperature, power = get_real_temp_power()

    if temperature is None:
        temperature = 40 + (cpu * 0.3) + random.uniform(-2, 2)
        temp_source = "fallback"
    else:
        temp_source = "real"

    if power is None:
        power = 80 + (cpu * 1.5) + random.uniform(-5, 5)
        power_source = "fallback"
    else:
        power_source = "real"

    return {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cpu": cpu,
        "memory": memory,
        "temperature": round(temperature, 2),
        "power": round(power, 2),
        "temp_source": temp_source,
        "power_source": power_source,
    }
