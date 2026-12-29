"""One contract for offline experiments and online scoring."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

SOURCES = {
    "Git": ["churn", "files"],
    "Developer": ["experience"],
    "Jenkins": ["fail_rate"],
    "Terraform": ["changes"],
    "Kubernetes": ["restarts"],
    "Prometheus": ["cpu", "memory", "cpu_trend", "memory_trend"],
}
FEATURES = [field for fields in SOURCES.values() for field in fields]
Count = Annotated[int, Field(ge=0, le=10**9)]
Fraction = Annotated[float, Field(ge=0, le=1)]
Delta = Annotated[float, Field(ge=-1, le=1)]


class Service(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,64}$")
    churn: Count
    files: Count
    experience: Count
    fail_rate: Fraction
    changes: Count
    restarts: Count
    cpu: Fraction
    memory: Fraction
    cpu_trend: Delta = Field(
        description="Current CPU fraction minus fraction 15 minutes earlier"
    )
    memory_trend: Delta = Field(
        description="Current memory fraction minus fraction 15 minutes earlier"
    )

    @model_validator(mode="after")
    def possible_history(self):
        for key in ("cpu", "memory"):
            start = getattr(self, key) - getattr(self, key + "_trend")
            if not -1e-9 <= start <= 1 + 1e-9:
                raise ValueError(f"{key} 15 minutes ago must be between zero and one")
        return self


class Release(BaseModel):
    model_config = ConfigDict(extra="forbid")
    services: list[Service] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_services(self):
        if len({s.name for s in self.services}) != len(self.services):
            raise ValueError("Duplicate service name")
        return self


def action(risk):
    return "Rollback" if risk >= 0.7 else "Canary" if risk >= 0.3 else "Proceed"


GUIDANCE = {
    "Proceed": "Proceed with readiness checks and retain the stable image.",
    "Canary": "Start with 5% of traffic. Compare errors and latency with the stable version before expanding.",
    "Rollback": "Hold the candidate. If already exposed and unhealthy, check migration compatibility, restore the last healthy version and verify readiness.",
}
