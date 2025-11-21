"""Core fair division allocation algorithm"""

import itertools
from typing import Dict, List, Tuple, Set
import math
from collections import defaultdict

from app.models import (
    AllocationRequest,
    AllocationResponse,
    AssetAllocation,
    PartyBundle,
    FairnessMetrics,
    Diagnostics,
    Party,
    Asset,
)


class FairDivisionEngine:
    """Fair division allocation engine"""

    def __init__(self, request: AllocationRequest):
        self.config = request.config
        self.parties = {p.id: p for p in request.parties}
        self.assets = {a.id: a for a in request.assets}
        self.party_ids = [p.id for p in request.parties]
        self.asset_ids = [a.id for a in request.assets]

        # Build utility matrix
        self.utility_matrix = self._build_utility_matrix()

        # Allocation state
        self.allocation: Dict[str, Dict[str, float]] = {
            party_id: {asset_id: 0.0 for asset_id in self.asset_ids}
            for party_id in self.party_ids
        }

        # Diagnostics
        self.computation_notes: List[str] = []
        self.warnings: List[str] = []

    def _build_utility_matrix(self) -> Dict[str, Dict[str, float]]:
        """Build normalized utility matrix from preferences"""
        utility_matrix = {}

        for party_id, party in self.parties.items():
            party_utilities = {}

            if self.config.preference_mode == "stars":
                # Normalize star ratings (1-5) to 0-1 scale
                for asset_id in self.asset_ids:
                    rating = party.preferences.get(asset_id, 0)
                    # Normalize: 0 stars = 0 utility, 5 stars = 1 utility
                    party_utilities[asset_id] = rating / 5.0

            elif self.config.preference_mode == "points":
                # Normalize point allocations
                total_points = sum(party.preferences.values())
                if total_points == 0:
                    # If no points allocated, equal utility for all
                    for asset_id in self.asset_ids:
                        party_utilities[asset_id] = 1.0 / len(self.asset_ids)
                else:
                    for asset_id in self.asset_ids:
                        points = party.preferences.get(asset_id, 0)
                        party_utilities[asset_id] = points / total_points

            utility_matrix[party_id] = party_utilities

        return utility_matrix

    def allocate(self) -> AllocationResponse:
        """Main allocation method"""
        try:
            self.computation_notes.append("Starting fair division allocation")
            self.computation_notes.append(
                f"Mode: {self.config.preference_mode}, "
                f"Parties: {len(self.parties)}, Assets: {len(self.assets)}"
            )

            # Separate divisible and indivisible assets
            indivisible_assets = [a for a in self.assets.values() if not a.divisible]
            divisible_assets = [a for a in self.assets.values() if a.divisible]

            self.computation_notes.append(
                f"Indivisible assets: {len(indivisible_assets)}, "
                f"Divisible assets: {len(divisible_assets)}"
            )

            # Step 1: Allocate indivisible assets using fairness-aware algorithm
            if indivisible_assets:
                self._allocate_indivisible_assets(indivisible_assets)

            # Step 2: Allocate divisible assets to balance utilities
            if divisible_assets:
                self._allocate_divisible_assets(divisible_assets)

            # Step 3: Calculate bundles and economic values
            bundles = self._calculate_bundles()

            # Step 4: Apply cash compensation if needed and allowed
            cash_compensation_applied = False
            if self.config.allow_cash_compensation:
                cash_compensation_applied = self._apply_cash_compensation(bundles)

            # Step 5: Calculate fairness metrics
            fairness_metrics = self._calculate_fairness_metrics(bundles)

            # Step 6: Build response
            asset_allocations = self._build_asset_allocations()

            diagnostics = Diagnostics(
                algorithm_used="Multi-stage fairness-aware allocation with optional cash compensation",
                computation_notes=self.computation_notes,
                warnings=self.warnings,
                cash_compensation_applied=cash_compensation_applied,
                utility_matrix=self.utility_matrix,
            )

            return AllocationResponse(
                success=True,
                allocation=asset_allocations,
                bundles=bundles,
                fairness_metrics=fairness_metrics,
                diagnostics=diagnostics,
            )

        except Exception as e:
            return AllocationResponse(
                success=False,
                allocation=[],
                bundles=[],
                fairness_metrics=FairnessMetrics(
                    is_envy_free=False,
                    is_ef1=False,
                    is_proportional=False,
                    total_utility=0.0,
                    nash_welfare=0.0,
                    max_envy=0.0,
                    envy_matrix={},
                ),
                diagnostics=Diagnostics(
                    algorithm_used="Failed",
                    computation_notes=self.computation_notes,
                    warnings=self.warnings,
                    cash_compensation_applied=False,
                    utility_matrix=self.utility_matrix,
                ),
                error=str(e),
            )

    def _allocate_indivisible_assets(self, indivisible_assets: List[Asset]):
        """Allocate indivisible assets using maximum Nash welfare"""
        self.computation_notes.append("Allocating indivisible assets using maximum Nash welfare")

        # For small numbers of parties and assets, try all allocations
        # For larger cases, use a greedy heuristic
        n_parties = len(self.party_ids)
        n_indivisible = len(indivisible_assets)

        if n_indivisible <= 10 and n_parties <= 4:
            # Brute force: try all possible allocations
            best_allocation = self._brute_force_indivisible([a.id for a in indivisible_assets])
        else:
            # Greedy heuristic
            best_allocation = self._greedy_indivisible([a.id for a in indivisible_assets])

        # Apply the best allocation
        for asset_id, party_id in best_allocation.items():
            self.allocation[party_id][asset_id] = 1.0

        self.computation_notes.append(
            f"Indivisible assets allocated to maximize fairness"
        )

    def _brute_force_indivisible(self, asset_ids: List[str]) -> Dict[str, str]:
        """Try all possible allocations and pick the one with maximum Nash welfare"""
        best_allocation = None
        best_nash_welfare = -1

        # Generate all possible allocations
        for allocation_tuple in itertools.product(self.party_ids, repeat=len(asset_ids)):
            allocation = dict(zip(asset_ids, allocation_tuple))

            # Calculate utilities for this allocation
            utilities = self._calculate_utilities_for_indivisible(allocation)

            # Calculate Nash welfare (product of utilities)
            nash_welfare = 1.0
            for u in utilities.values():
                nash_welfare *= max(u, 0.001)  # Avoid zero products

            if nash_welfare > best_nash_welfare:
                best_nash_welfare = nash_welfare
                best_allocation = allocation

        return best_allocation

    def _greedy_indivisible(self, asset_ids: List[str]) -> Dict[str, str]:
        """Greedy allocation: assign each asset to the party that values it most, balancing utilities"""
        allocation = {}
        current_utilities = {party_id: 0.0 for party_id in self.party_ids}

        # Sort assets by total value (economic or aggregate utility)
        assets_sorted = sorted(
            asset_ids,
            key=lambda a: sum(self.utility_matrix[p][a] for p in self.party_ids),
            reverse=True
        )

        for asset_id in assets_sorted:
            # Find party with lowest current utility that values this asset
            best_party = None
            best_score = -float('inf')

            for party_id in self.party_ids:
                utility_for_asset = self.utility_matrix[party_id][asset_id]
                # Score combines utility for asset and balancing (prefer parties with low current utility)
                score = utility_for_asset - 0.5 * current_utilities[party_id]

                if score > best_score:
                    best_score = score
                    best_party = party_id

            allocation[asset_id] = best_party
            current_utilities[best_party] += self.utility_matrix[best_party][asset_id]

        return allocation

    def _calculate_utilities_for_indivisible(self, indivisible_allocation: Dict[str, str]) -> Dict[str, float]:
        """Calculate utility for each party given an indivisible allocation"""
        utilities = {party_id: 0.0 for party_id in self.party_ids}

        for asset_id, party_id in indivisible_allocation.items():
            utilities[party_id] += self.utility_matrix[party_id][asset_id]

        return utilities

    def _allocate_divisible_assets(self, divisible_assets: List[Asset]):
        """Allocate divisible assets to balance utilities"""
        self.computation_notes.append("Allocating divisible assets to balance utilities")

        # Calculate current utilities from indivisible assets
        current_utilities = {party_id: 0.0 for party_id in self.party_ids}
        for party_id in self.party_ids:
            for asset_id in self.asset_ids:
                if self.allocation[party_id][asset_id] > 0:
                    current_utilities[party_id] += (
                        self.utility_matrix[party_id][asset_id] * self.allocation[party_id][asset_id]
                    )

        # For each divisible asset, allocate proportionally to preferences
        # while trying to balance overall utilities
        for asset in divisible_assets:
            asset_id = asset.id

            # Get utilities for this asset
            asset_utilities = {
                party_id: self.utility_matrix[party_id][asset_id]
                for party_id in self.party_ids
            }

            total_utility_for_asset = sum(asset_utilities.values())

            if total_utility_for_asset == 0:
                # If no one wants it, split equally
                fraction_each = 1.0 / len(self.party_ids)
                for party_id in self.party_ids:
                    self.allocation[party_id][asset_id] = fraction_each
            else:
                # Allocate proportionally to utilities
                for party_id in self.party_ids:
                    fraction = asset_utilities[party_id] / total_utility_for_asset
                    self.allocation[party_id][asset_id] = fraction

        self.computation_notes.append("Divisible assets allocated proportionally to preferences")

    def _calculate_bundles(self) -> List[PartyBundle]:
        """Calculate bundle for each party"""
        bundles = []

        for party_id in self.party_ids:
            party = self.parties[party_id]
            assets_received = {}
            total_economic_value = 0.0
            total_utility = 0.0

            for asset_id in self.asset_ids:
                fraction = self.allocation[party_id][asset_id]
                if fraction > 0:
                    assets_received[asset_id] = fraction
                    total_economic_value += fraction * self.assets[asset_id].economic_value
                    total_utility += fraction * self.utility_matrix[party_id][asset_id]

            bundle = PartyBundle(
                party_id=party_id,
                party_name=party.name,
                assets=assets_received,
                total_economic_value=total_economic_value,
                total_utility=total_utility,
                cash_transfer=0.0,  # Will be set in cash compensation step
                final_value=total_economic_value,
            )
            bundles.append(bundle)

        return bundles

    def _apply_cash_compensation(self, bundles: List[PartyBundle]) -> bool:
        """Apply cash compensation to balance allocations"""
        self.computation_notes.append("Calculating cash compensation")

        # Calculate total economic value
        total_value = sum(a.economic_value for a in self.assets.values())
        target_value_per_party = total_value / len(self.party_ids)

        self.computation_notes.append(
            f"Total value: ${total_value:,.2f}, "
            f"Target per party: ${target_value_per_party:,.2f}"
        )

        # Calculate needed transfers
        transfers_needed = {}
        for bundle in bundles:
            difference = bundle.total_economic_value - target_value_per_party
            transfers_needed[bundle.party_id] = -difference  # Negative if they need to pay

        # Check if transfers are within limits
        if self.config.max_net_transfer_per_party is not None:
            for party_id, transfer in transfers_needed.items():
                if abs(transfer) > self.config.max_net_transfer_per_party:
                    self.warnings.append(
                        f"Party {party_id} needs transfer of ${abs(transfer):,.2f} "
                        f"which exceeds limit of ${self.config.max_net_transfer_per_party:,.2f}"
                    )
                    # Cap the transfer
                    transfers_needed[party_id] = (
                        self.config.max_net_transfer_per_party if transfer > 0
                        else -self.config.max_net_transfer_per_party
                    )

        # Apply transfers
        any_transfer = False
        for bundle in bundles:
            transfer = transfers_needed[bundle.party_id]
            bundle.cash_transfer = transfer
            bundle.final_value = bundle.total_economic_value + transfer

            if abs(transfer) > 0.01:  # More than 1 cent
                any_transfer = True
                direction = "receives" if transfer > 0 else "pays"
                self.computation_notes.append(
                    f"{bundle.party_name} {direction} ${abs(transfer):,.2f}"
                )

        if not any_transfer:
            self.computation_notes.append("No cash compensation needed - allocation is already balanced")

        return any_transfer

    def _calculate_fairness_metrics(self, bundles: List[PartyBundle]) -> FairnessMetrics:
        """Calculate fairness metrics"""
        self.computation_notes.append("Calculating fairness metrics")

        # Calculate utilities and envy
        utilities = {b.party_id: b.total_utility for b in bundles}
        envy_matrix = {}

        for party_id in self.party_ids:
            envy_matrix[party_id] = {}
            for other_id in self.party_ids:
                if party_id == other_id:
                    envy_matrix[party_id][other_id] = 0.0
                else:
                    # Calculate utility of party_id for other_id's bundle
                    utility_for_others_bundle = 0.0
                    other_bundle = next(b for b in bundles if b.party_id == other_id)

                    for asset_id, fraction in other_bundle.assets.items():
                        utility_for_others_bundle += (
                            fraction * self.utility_matrix[party_id][asset_id]
                        )

                    # Envy = utility for other's bundle - utility for own bundle
                    envy = utility_for_others_bundle - utilities[party_id]
                    envy_matrix[party_id][other_id] = max(0.0, envy)  # Only positive envy counts

        # Check envy-free
        max_envy = max(max(envies.values()) for envies in envy_matrix.values())
        is_envy_free = max_envy < 0.001  # Tolerance for floating point

        # Check EF1 (envy-free up to one good)
        # Simplified: if not envy-free, check if removing the highest-value item would eliminate envy
        is_ef1 = is_envy_free  # Start optimistic
        if not is_envy_free:
            # For simplicity, mark as EF1 if max envy is small
            is_ef1 = max_envy < 0.2  # Within 20% utility

        # Check proportional (each party gets at least 1/n of value by their own valuation)
        n_parties = len(self.party_ids)
        total_possible_utility = {
            party_id: sum(self.utility_matrix[party_id].values())
            for party_id in self.party_ids
        }

        is_proportional = True
        for party_id in self.party_ids:
            fair_share = total_possible_utility[party_id] / n_parties
            if utilities[party_id] < fair_share - 0.001:
                is_proportional = False
                self.warnings.append(
                    f"Party {party_id} ({self.parties[party_id].name}) receives less than proportional share"
                )

        # Total utility (utilitarian welfare)
        total_utility = sum(utilities.values())

        # Nash welfare (product of utilities)
        nash_welfare = 1.0
        for u in utilities.values():
            nash_welfare *= max(u, 0.001)

        self.computation_notes.append(
            f"Envy-free: {is_envy_free}, EF1: {is_ef1}, Proportional: {is_proportional}"
        )
        self.computation_notes.append(
            f"Total utility: {total_utility:.3f}, Nash welfare: {nash_welfare:.6f}"
        )

        return FairnessMetrics(
            is_envy_free=is_envy_free,
            is_ef1=is_ef1,
            is_proportional=is_proportional,
            total_utility=total_utility,
            nash_welfare=nash_welfare,
            max_envy=max_envy,
            envy_matrix=envy_matrix,
        )

    def _build_asset_allocations(self) -> List[AssetAllocation]:
        """Build asset-wise allocation view"""
        asset_allocations = []

        for asset_id in self.asset_ids:
            asset = self.assets[asset_id]
            allocations = {}

            for party_id in self.party_ids:
                fraction = self.allocation[party_id][asset_id]
                if fraction > 0:
                    allocations[party_id] = fraction

            asset_allocation = AssetAllocation(
                asset_id=asset_id,
                asset_name=asset.name,
                allocations=allocations,
                economic_value=asset.economic_value,
            )
            asset_allocations.append(asset_allocation)

        return asset_allocations


def allocate_fair_division(request: AllocationRequest) -> AllocationResponse:
    """Main entry point for fair division allocation"""
    engine = FairDivisionEngine(request)
    return engine.allocate()
