from dataclasses import dataclass


@dataclass(frozen=True)
class ZipAddress:
    zip: str
    street: str
    complement: str
    unit: str
    neighborhood: str
    city: str
    state: str
    state_name: str
    region: str
    ibge_code: str
    area_code: str
