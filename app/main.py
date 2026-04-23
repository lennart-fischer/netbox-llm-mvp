import json
import os

from dotenv import load_dotenv
from rich import print
from pydantic import ValidationError


load_dotenv()

from models import NetBoxCommand
from prompts import SYSTEM_PROMPT, build_user_prompt, build_repair_prompt
from llm import call_llm
import netbox


print("LMSTUDIO_BASE_URL =", os.getenv("LMSTUDIO_BASE_URL"))
print("LMSTUDIO_MODEL =", os.getenv("LMSTUDIO_MODEL"))
print("NETBOX_URL =", os.getenv("NETBOX_URL"))
print("NETBOX_TOKEN gesetzt =", bool(os.getenv("NETBOX_TOKEN")))


def extract_json(text: str) -> str:
    text = text.strip()

    # Fall 1: Markdown code fence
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

    # Fall 2: erstes JSON-Objekt über geschweifte Klammern extrahieren
    first = text.find("{")
    last = text.rfind("}")
    if first != -1 and last != -1 and last > first:
        return text[first:last + 1].strip()

    raise ValueError("Kein JSON im LLM-Output gefunden.")


def detect_requested_objects(instruction: str) -> dict:
    text = instruction.lower()

    wants_site = "site" in text
    wants_device = "device" in text
    wants_ip = " ip " in f" {text} " or "ip address" in text

    return {
        "site": wants_site,
        "device": wants_device,
        "ip_address": wants_ip,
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

            cleaned = prune_unrequested_objects(instruction, validated)
            return cleaned

        except (json.JSONDecodeError, ValidationError, ValueError) as e:
            print(f"\n[red]Versuch {attempt} fehlgeschlagen:[/red] {e}")

            if attempt == max_attempts:
                raise

            repair_prompt = build_repair_prompt(raw)
            raw = call_llm(SYSTEM_PROMPT, repair_prompt)
            print("\n[magenta]LLM Repair Output:[/magenta]\n", raw)

    raise RuntimeError("Unerwarteter Fehler in get_validated_command().")


def main():
    instruction = input("Instruction: ")

    data = get_validated_command(instruction)

    if "error" in data:
        print("[red]Fehlende Informationen:[/red]", data.get("missing"))
        return

    print("\n[green]Validated Command:[/green]\n", data)

    # Für den ersten Test erstmal nur Site sicher ausführen
    if data.get("site"):
        resp = netbox.create_site(data["site"]["name"])
        print("[blue]Site response:[/blue]", resp.status_code, resp.text)

    # Device und IP vorerst noch nicht wirklich schreiben
    if data.get("device"):
        print("[yellow]Device erkannt, aber Create ist im aktuellen MVP noch deaktiviert.[/yellow]")

    if data.get("ip_address"):
        print("[yellow]IP erkannt, aber Create ist im aktuellen MVP noch deaktiviert.[/yellow]")

    print("\n[green]✅ Done[/green]")


if __name__ == "__main__":
    main()