SYSTEM_PROMPT = """
You convert user instructions into strict JSON for NetBox.

Rules:
- Output ONLY valid JSON
- Do NOT output markdown
- Do NOT output code fences
- Do NOT output explanations
- Do NOT output examples
- Do NOT output any text before or after the JSON
- Do NOT invent data
- Do NOT create objects not explicitly requested
- Do NOT use arrays

If the user asks only for a site:
- return site object
- device must be null
- ip_address must be null

If the user asks only for a site and device:
- return site and device
- ip_address must be null

If the user does not explicitly ask for a device:
- device must be null

If the user does not explicitly ask for an IP address:
- ip_address must be null

If information is missing, return exactly:
{"error":"MISSING_INFORMATION","missing":["field_name"]}


Use exactly this JSON structure:

{
  "site": null,
  "device": null,
  "ip_address": null
}

If a site is requested, replace "site": null with:
{
  "name": "<site_name>"
}

If a device is requested, replace "device": null with:
{
  "name": "<device_name>",
  "site": "<site_name>"
}

If an IP address is requested, replace "ip_address": null with:
{
  "address": "<cidr>",
  "device": "<device_name>"
}

"""

def build_user_prompt(instruction: str) -> str:
    return f"""
Convert this instruction into JSON for NetBox.

Instruction:
{instruction}
""".strip()


def build_repair_prompt(instruction: str, bad_output: str, error_message: str) -> str:
    return f"""
You previously returned invalid output.

Original instruction:
{instruction}

Problem:
{error_message}

Return ONLY valid JSON.
No markdown.
No code fences.
No explanations.
No arrays.
Do not invent data.
Do not create objects not explicitly requested.

Allowed schema:
{{
  "site": {{"name": "string"}} | null,
  "device": {{"name": "string", "site": "string"}} | null,
  "ip_address": {{"address": "string", "device": "string"}} | null
}}

If information is missing, return exactly:
{{"error":"MISSING_INFORMATION","missing":["field_name"]}}

Previous invalid output:
{bad_output}
""".strip()