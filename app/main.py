import json
import os

from dotenv import load_dotenv
from rich import print
from pydantic import ValidationError

from models import NetBoxCommand
from prompts import SYSTEM_PROMPT, build_user_prompt, build_repair_prompt
from llm import call_llm
import netbox

load_dotenv()

print("LMSTUDIO_BASE_URL =", os.getenv("LMSTUDIO_BASE_URL"))
print("LMSTUDIO_MODEL =", os.getenv("LMSTUDIO_MODEL"))
print("NETBOX_URL =", os.getenv("NETBOX_URL"))
print("NETBOX_TOKEN gesetzt =", bool(os.getenv("NETBOX_TOKEN")))


# ============================================================
# Helpers
# ============================================================

def extract_json(text: str) -> str:
    text = text.strip()

    if "```json" in text:
        start = text.find("```json") + len("```json")
        end = text.find("```", start)
        if end != -1:
            return text[start:end].strip()

    if "```" in text:
        start = text.find("```") + len("```")
        end = text.find("```", start)
        if end != -1:
            return text[start:end].strip()

    first = text.find("{")
    last = text.rfind("}")
    if first != -1 and last != -1 and last > first:
        return text[first:last + 1].strip()

    raise ValueError("Kein JSON im LLM-Output gefunden.")


def detect_requested_objects(instruction: str) -> dict:
    text = instruction.lower()

    return {
        "site": "site" in text,
        "device": "device" in text,
        "ip_address": " ip " in f" {text} " or "ip address" in text,
    }


def prune_unrequested_objects(instruction: str, data: dict) -> dict:
    requested = detect_requested_objects(instruction)

    cleaned = dict(data)

    if not requested["site"]:
        cleaned["site"] = None
    if not requested["device"]:
        cleaned["device"] = None
    if not requested["ip_address"]:
        cleaned["ip_address"] = None

    return cleaned


def get_validated_command(instruction: str, max_attempts: int = 3) -> dict:
    raw = call_llm(SYSTEM_PROMPT, build_user_prompt(instruction))
    print("\n[cyan]LLM Output (raw):[/cyan]\n", raw)

    for attempt in range(1, max_attempts + 1):
        try:
            json_text = extract_json(raw)
            print("\n[yellow]Extracted JSON:[/yellow]\n", json_text)

            data = json.loads(json_text)

            if "error" in data:
                return data

            cmd = NetBoxCommand(**data)
            validated = cmd.model_dump()

            return prune_unrequested_objects(instruction, validated)

        except (json.JSONDecodeError, ValidationError, ValueError) as e:
            print(f"\n[red]Versuch {attempt} fehlgeschlagen:[/red] {e}")

            if attempt == max_attempts:
                raise

            repair_prompt = build_repair_prompt(raw)
            raw = call_llm(SYSTEM_PROMPT, repair_prompt)
            print("\n[magenta]LLM Repair Output:[/magenta]\n", raw)

    raise RuntimeError("Unerwarteter Fehler in get_validated_command().")


# ============================================================
# Main
# ============================================================

def main():
    instruction = input("Instruction: ")

    data = get_validated_command(instruction)

    if "error" in data:
        print("[red]Fehlende Informationen:[/red]", data.get("missing"))
        return

    print("\n[green]Validated Command:[/green]\n", data)

    site = None
    device = None
    iface = None
    ip = None

    # --------------------
    # Site
    # --------------------
    if data.get("site"):
        site_name = data["site"]["name"]
        site = netbox.get_or_create_site(site_name)
        print(f"[blue]Site:[/blue] {site['name']}")

    # --------------------
    # Device
    # --------------------
    if data.get("device"):
        device_name = data["device"]["name"]
        site_name = data["device"]["site"]

        device = netbox.get_or_create_device(
            name=device_name,
            site_name=site_name,
            role_name="Switch",
            device_type_model="Generic Device",
        )
        print(f"[blue]Device:[/blue] {device['name']}")

        iface = netbox.get_or_create_interface(
            device_id=device["id"],
            name="eth0",
        )
        print(f"[blue]Interface:[/blue] {iface['name']}")

    # --------------------
    # IP Address
    # --------------------
    if data.get("ip_address") and iface:
        ip_addr = data["ip_address"]["address"]

        ip = netbox.get_or_create_ip(ip_addr)
        netbox.assign_ip_to_interface(
            ip_id=ip["id"],
            interface_id=iface["id"],
        )

        print(f"[blue]IP Address:[/blue] {ip['address']} → {iface['name']}")

    print("\n[green]✅ NetBox Update completed[/green]")


if __name__ == "__main__":
    main()
