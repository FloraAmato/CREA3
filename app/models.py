"""Pydantic models for FAIRDIV REST API"""

from typing import Dict, List, Optional, Literal
from pydantic import BaseModel, Field, field_validator


class Config(BaseModel):
    """Configuration for the allocation algorithm"""

    preference_mode: Literal["stars", "points"] = Field(
        ...,
        description="How preferences are expressed: star ratings (1-5) or point allocations"
    )
    total_points_budget: Optional[int] = Field(
        100,
        description="Total points budget when using points mode"
    )
    allow_cash_compensation: bool = Field(
        True,
        description="Whether to allow cash transfers to balance allocations"
    )
    cash_source: Literal["existing_assets", "external"] = Field(
        "external",
        description="Source of cash for compensation"
    )
    max_net_transfer_per_party: Optional[float] = Field(
        None,
        description="Maximum absolute value of net cash transfer per party"
    )
    fairness_priority: List[str] = Field(
        default=["envy_free", "proportional", "utilitarian"],
        description="Priority order of fairness criteria"
    )
    tie_breaking: Literal["random", "lexicographic", "minimize_cash_transfers"] = Field(
        "minimize_cash_transfers",
        description="How to break ties between equally good allocations"
    )


class Party(BaseModel):
    """A party involved in the allocation"""

    id: str = Field(..., description="Unique party identifier")
    name: str = Field(..., description="Party name")
    preferences: Dict[str, float] = Field(
        ...,
        description="Mapping from asset_id to preference value (stars or points)"
    )

    @field_validator('preferences')
    @classmethod
    def validate_preferences(cls, v):
        """Ensure all preference values are non-negative"""
        for asset_id, value in v.items():
            if value < 0:
                raise ValueError(f"Preference values must be non-negative, got {value} for {asset_id}")
        return v


class Asset(BaseModel):
    """An asset to be allocated"""

    id: str = Field(..., description="Unique asset identifier")
    name: str = Field(..., description="Asset name")
    economic_value: float = Field(
        ...,
        ge=0,
        description="Fair market value of the asset"
    )
    divisible: bool = Field(
        ...,
        description="Whether the asset can be divided among parties"
    )
    min_fraction: Optional[float] = Field(
        None,
        ge=0,
        le=1,
        description="Minimum fraction that can be allocated (for divisible assets)"
    )
    max_fraction: Optional[float] = Field(
        None,
        ge=0,
        le=1,
        description="Maximum fraction that can be allocated to one party (for divisible assets)"
    )


class AllocationRequest(BaseModel):
    """Request body for the /allocate endpoint"""

    config: Config
    parties: List[Party] = Field(..., min_length=2, description="Parties involved in allocation")
    assets: List[Asset] = Field(..., min_length=1, description="Assets to be allocated")

    @field_validator('parties')
    @classmethod
    def validate_parties(cls, v):
        """Ensure party IDs are unique"""
        ids = [p.id for p in v]
        if len(ids) != len(set(ids)):
            raise ValueError("Party IDs must be unique")
        return v

    @field_validator('assets')
    @classmethod
    def validate_assets(cls, v):
        """Ensure asset IDs are unique"""
        ids = [a.id for a in v]
        if len(ids) != len(set(ids)):
            raise ValueError("Asset IDs must be unique")
        return v


class AssetAllocation(BaseModel):
    """Allocation of a single asset"""

    asset_id: str
    asset_name: str
    allocations: Dict[str, float] = Field(
        ...,
        description="Mapping from party_id to fraction allocated (0-1 for divisible, 0 or 1 for indivisible)"
    )
    economic_value: float


class PartyBundle(BaseModel):
    """Bundle allocated to a party"""

    party_id: str
    party_name: str
    assets: Dict[str, float] = Field(
        ...,
        description="Mapping from asset_id to fraction received"
    )
    total_economic_value: float = Field(
        ...,
        description="Total market value of assets received"
    )
    total_utility: float = Field(
        ...,
        description="Total utility (normalized, 0-1 scale) according to party's preferences"
    )
    cash_transfer: float = Field(
        ...,
        description="Net cash transfer (positive = receives cash, negative = pays cash)"
    )
    final_value: float = Field(
        ...,
        description="Total economic value including cash transfer"
    )


class FairnessMetrics(BaseModel):
    """Fairness and efficiency metrics for the allocation"""

    is_envy_free: bool = Field(..., description="Whether allocation is envy-free")
    is_ef1: bool = Field(..., description="Whether allocation is EF1 (envy-free up to one good)")
    is_proportional: bool = Field(..., description="Whether allocation is proportional")
    total_utility: float = Field(..., description="Sum of all parties' utilities (utilitarian welfare)")
    nash_welfare: float = Field(..., description="Product of all parties' utilities (Nash welfare)")
    max_envy: float = Field(..., description="Maximum envy between any two parties")
    envy_matrix: Dict[str, Dict[str, float]] = Field(
        ...,
        description="Matrix showing how much each party envies each other (utility difference)"
    )


class Diagnostics(BaseModel):
    """Detailed diagnostics about the allocation process"""

    algorithm_used: str
    computation_notes: List[str] = Field(
        default=[],
        description="Step-by-step notes about the allocation process"
    )
    warnings: List[str] = Field(
        default=[],
        description="Warnings about constraints or fairness violations"
    )
    cash_compensation_applied: bool
    utility_matrix: Dict[str, Dict[str, float]] = Field(
        ...,
        description="Normalized utility matrix: party_id -> asset_id -> utility"
    )


class AllocationResponse(BaseModel):
    """Response body for the /allocate endpoint"""

    success: bool
    allocation: List[AssetAllocation] = Field(
        ...,
        description="Asset-wise allocation showing which party gets what fraction"
    )
    bundles: List[PartyBundle] = Field(
        ...,
        description="Party-wise bundles showing what each party receives"
    )
    fairness_metrics: FairnessMetrics
    diagnostics: Diagnostics
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Response for health check endpoint"""

    status: str
    version: str
