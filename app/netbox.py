import os
import re
import requests
from typing import Optional

# ============================================================
# Helpers
# ============================================================

def _headers():
    token = os.getenv("NETBOX_TOKEN")
    if not token:
        raise ValueError("NETBOX_TOKEN ist nicht gesetzt. Prüfe deine .env.")
    return {
        "Authorization": f"Token {token}",
        "Content-Type": "application/json",
    }


def _base():
    base = os.getenv("NETBOX_URL")
    if not base:
        raise ValueError("NETBOX_URL ist nicht gesetzt. Prüfe deine .env.")
    return base


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = re.sub(r"-+", "-", value)
    return value.strip("-")


def _get(path: str, params: Optional[dict] = None):
    r = requests.get(f"{_base()}{path}", headers=_headers(), params=params)

    if not r.ok:
        raise ValueError(f"NetBox error: {r.status_code} {r.text}")

    r.raise_for_status()
    return r.json()


def _post(path: str, payload: dict):
    r = requests.post(f"{_base()}{path}", headers=_headers(), json=payload)
    return r


def _patch(path: str, payload: dict):
    r = requests.patch(f"{_base()}{path}", headers=_headers(), json=payload)
    return r


# ============================================================
# Sites
# ============================================================

def get_site_by_name(name: str) -> Optional[dict]:
    data = _get("/dcim/sites/", params={"name": name})
    results = data.get("results", [])
    return results[0] if results else None


def create_site(name: str):
    payload = {
        "name": name,
        "slug": slugify(name),
    }
    return _post("/dcim/sites/", payload)


def get_or_create_site(name: str) -> dict:
    site = get_site_by_name(name)
    if site:
        return site

    r = create_site(name)

    if not r.ok:
        raise ValueError(f"NetBox error: {r.status_code} {r.text}")

    r.raise_for_status()
    return r.json()


# ============================================================
# Device Roles & Device Types
# ============================================================

def get_device_role_by_name(name: str) -> Optional[dict]:
    data = _get("/dcim/device-roles/", params={"name": name})
    results = data.get("results", [])
    return results[0] if results else None


def get_device_type_by_model(model: str) -> Optional[dict]:
    data = _get("/dcim/device-types/", params={"model": model})
    results = data.get("results", [])
    return results[0] if results else None


# ============================================================
# Devices
# ============================================================

def get_device_by_name(name: str) -> Optional[dict]:
    data = _get("/dcim/devices/", params={"name": name})
    results = data.get("results", [])
    return results[0] if results else None


def create_device(
    *,
    name: str,
    site_name: str,
    role_name: str,
    device_type_model: str,
):
    site = get_or_create_site(site_name)

    role = get_device_role_by_name(role_name)
    if not role:
        raise ValueError(f"Device role '{role_name}' nicht in NetBox gefunden.")

    dtype = get_device_type_by_model(device_type_model)
    if not dtype:
        raise ValueError(f"Device type '{device_type_model}' nicht in NetBox gefunden.")

    payload = {
        "name": name,
        "site": site["id"],
        "role": role["id"],
        "device_type": dtype["id"],
        "status": "active",  # ✅ PFLICHTFELD
    }

    return _post("/dcim/devices/", payload)

def get_or_create_device(
    *,
    name: str,
    site_name: str,
    role_name: str,
    device_type_model: str,
) -> dict:
    device = get_device_by_name(name)
    if device:
        return device

    r = create_device(
        name=name,
        site_name=site_name,
        role_name=role_name,
        device_type_model=device_type_model,
    )

    if not r.ok:
        raise ValueError(f"NetBox error: {r.status_code} {r.text}")

    r.raise_for_status()

    return r.json()


# ============================================================
# Interfaces
# ============================================================

def get_interface(device_id: int, name: str) -> Optional[dict]:
    data = _get(
        "/dcim/interfaces/",
        params={"device_id": device_id, "name": name},
    )
    results = data.get("results", [])
    return results[0] if results else None


def create_interface(
    *,
    device_id: int,
    name: str,
    iftype: str = "1000base-t",
):
    payload = {
        "device": device_id,
        "name": name,
        "type": iftype,
    }
    return _post("/dcim/interfaces/", payload)


def get_or_create_interface(
    *,
    device_id: int,
    name: str,
    iftype: str = "1000base-t",
) -> dict:
    iface = get_interface(device_id, name)
    if iface:
        return iface

    r = create_interface(
        device_id=device_id,
        name=name,
        iftype=iftype,
    )

    if not r.ok:
        raise ValueError(f"NetBox error: {r.status_code} {r.text}")

    r.raise_for_status()
    return r.json()


# ============================================================
# IP Addresses
# ============================================================

def get_ip(address: str) -> Optional[dict]:
    data = _get("/ipam/ip-addresses/", params={"address": address})
    results = data.get("results", [])
    return results[0] if results else None


def create_ip(address: str):
    payload = {
        "address": address,
    }
    return _post("/ipam/ip-addresses/", payload)


def get_or_create_ip(address: str) -> dict:
    ip = get_ip(address)
    if ip:
        return ip

    r = create_ip(address)

    if not r.ok:
        raise ValueError(f"NetBox error: {r.status_code} {r.text}")

    r.raise_for_status()
    return r.json()


def assign_ip_to_interface(
    *,
    ip_id: int,
    interface_id: int,
):
    payload = {
        "assigned_object_type": "dcim.interface",
        "assigned_object_id": interface_id,
    }

    r = _patch(f"/ipam/ip-addresses/{ip_id}/", payload)

    if not r.ok:
        raise ValueError(f"NetBox error: {r.status_code} {r.text}")

    r.raise_for_status()
    return r.json()