from typing import Optional, List, Literal
from pydantic import BaseModel


class SiteCreate(BaseModel):
    name: str


class DeviceCreate(BaseModel):
    name: str
    site: str


class IPAddressCreate(BaseModel):
    address: str
    device: str


class MissingInformation(BaseModel):
    error: Literal["MISSING_INFORMATION"]
    missing: List[str]


class NetBoxCommand(BaseModel):
    site: Optional[SiteCreate] = None
    device: Optional[DeviceCreate] = None
    ip_address: Optional[IPAddressCreate] = None
