"""Tests for FAIRDIV allocation API"""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_check():
    """Test health check endpoint"""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data


def test_root_endpoint():
    """Test root endpoint"""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "FAIRDIV API"
    assert "endpoints" in data


def test_basic_allocation_stars():
    """Test basic allocation with star ratings"""
    request_data = {
        "config": {
            "preference_mode": "stars",
            "allow_cash_compensation": True,
            "cash_source": "external"
        },
        "parties": [
            {
                "id": "P1",
                "name": "Alice",
                "preferences": {
                    "A1": 5,
                    "A2": 3
                }
            },
            {
                "id": "P2",
                "name": "Bob",
                "preferences": {
                    "A1": 2,
                    "A2": 5
                }
            }
        ],
        "assets": [
            {
                "id": "A1",
                "name": "Asset 1",
                "economic_value": 100000,
                "divisible": False
            },
            {
                "id": "A2",
                "name": "Asset 2",
                "economic_value": 100000,
                "divisible": False
            }
        ]
    }

    response = client.post("/allocate", json=request_data)
    assert response.status_code == 200

    data = response.json()
    assert data["success"] is True
    assert len(data["allocation"]) == 2
    assert len(data["bundles"]) == 2

    # Check that allocation is complete (all assets allocated)
    for asset_alloc in data["allocation"]:
        total_allocated = sum(asset_alloc["allocations"].values())
        assert abs(total_allocated - 1.0) < 0.001  # Should sum to 1


def test_allocation_with_divisible_assets():
    """Test allocation with mixed divisible and indivisible assets"""
    request_data = {
        "config": {
            "preference_mode": "stars",
            "allow_cash_compensation": True,
            "cash_source": "external"
        },
        "parties": [
            {
                "id": "P1",
                "name": "Alice",
                "preferences": {
                    "house": 5,
                    "car": 3,
                    "savings": 4
                }
            },
            {
                "id": "P2",
                "name": "Bob",
                "preferences": {
                    "house": 2,
                    "car": 5,
                    "savings": 4
                }
            }
        ],
        "assets": [
            {
                "id": "house",
                "name": "House",
                "economic_value": 400000,
                "divisible": False
            },
            {
                "id": "car",
                "name": "Car",
                "economic_value": 50000,
                "divisible": False
            },
            {
                "id": "savings",
                "name": "Savings",
                "economic_value": 100000,
                "divisible": True
            }
        ]
    }

    response = client.post("/allocate", json=request_data)
    assert response.status_code == 200

    data = response.json()
    assert data["success"] is True

    # Check that divisible assets are split
    savings_alloc = next(
        a for a in data["allocation"] if a["asset_id"] == "savings"
    )
    assert len(savings_alloc["allocations"]) >= 1

    # Check fairness metrics exist
    assert "fairness_metrics" in data
    assert "is_envy_free" in data["fairness_metrics"]
    assert "total_utility" in data["fairness_metrics"]


def test_allocation_points_mode():
    """Test allocation with point allocation mode"""
    request_data = {
        "config": {
            "preference_mode": "points",
            "total_points_budget": 100,
            "allow_cash_compensation": True,
            "cash_source": "external"
        },
        "parties": [
            {
                "id": "P1",
                "name": "Alice",
                "preferences": {
                    "A1": 60,
                    "A2": 40
                }
            },
            {
                "id": "P2",
                "name": "Bob",
                "preferences": {
                    "A1": 30,
                    "A2": 70
                }
            }
        ],
        "assets": [
            {
                "id": "A1",
                "name": "Asset 1",
                "economic_value": 150000,
                "divisible": True
            },
            {
                "id": "A2",
                "name": "Asset 2",
                "economic_value": 150000,
                "divisible": True
            }
        ]
    }

    response = client.post("/allocate", json=request_data)
    assert response.status_code == 200

    data = response.json()
    assert data["success"] is True

    # With divisible assets and points, should be able to achieve fairness
    # Check that utility matrix is computed correctly
    assert "utility_matrix" in data["diagnostics"]
    assert "P1" in data["diagnostics"]["utility_matrix"]
    assert "P2" in data["diagnostics"]["utility_matrix"]


def test_allocation_no_cash_compensation():
    """Test allocation without cash compensation"""
    request_data = {
        "config": {
            "preference_mode": "stars",
            "allow_cash_compensation": False
        },
        "parties": [
            {
                "id": "P1",
                "name": "Alice",
                "preferences": {
                    "A1": 5,
                    "A2": 1
                }
            },
            {
                "id": "P2",
                "name": "Bob",
                "preferences": {
                    "A1": 1,
                    "A2": 5
                }
            }
        ],
        "assets": [
            {
                "id": "A1",
                "name": "Asset 1",
                "economic_value": 200000,
                "divisible": False
            },
            {
                "id": "A2",
                "name": "Asset 2",
                "economic_value": 50000,
                "divisible": False
            }
        ]
    }

    response = client.post("/allocate", json=request_data)
    assert response.status_code == 200

    data = response.json()
    assert data["success"] is True

    # Check that no cash transfers were applied
    assert data["diagnostics"]["cash_compensation_applied"] is False

    # All cash_transfer values should be 0
    for bundle in data["bundles"]:
        assert bundle["cash_transfer"] == 0.0


def test_allocation_three_parties():
    """Test allocation with three parties"""
    request_data = {
        "config": {
            "preference_mode": "stars",
            "allow_cash_compensation": True,
            "cash_source": "external"
        },
        "parties": [
            {
                "id": "P1",
                "name": "Alice",
                "preferences": {"A1": 5, "A2": 3, "A3": 2}
            },
            {
                "id": "P2",
                "name": "Bob",
                "preferences": {"A1": 2, "A2": 5, "A3": 3}
            },
            {
                "id": "P3",
                "name": "Carol",
                "preferences": {"A1": 3, "A2": 2, "A3": 5}
            }
        ],
        "assets": [
            {"id": "A1", "name": "Asset 1", "economic_value": 150000, "divisible": False},
            {"id": "A2", "name": "Asset 2", "economic_value": 150000, "divisible": False},
            {"id": "A3", "name": "Asset 3", "economic_value": 150000, "divisible": False}
        ]
    }

    response = client.post("/allocate", json=request_data)
    assert response.status_code == 200

    data = response.json()
    assert data["success"] is True
    assert len(data["bundles"]) == 3

    # Check that each party gets something
    for bundle in data["bundles"]:
        # Each should get at least one asset or cash compensation
        assert len(bundle["assets"]) > 0 or bundle["cash_transfer"] != 0


def test_invalid_preference_mode():
    """Test with invalid preference mode"""
    request_data = {
        "config": {
            "preference_mode": "invalid_mode",
            "allow_cash_compensation": True
        },
        "parties": [
            {"id": "P1", "name": "Alice", "preferences": {"A1": 5}},
            {"id": "P2", "name": "Bob", "preferences": {"A1": 3}}
        ],
        "assets": [
            {"id": "A1", "name": "Asset 1", "economic_value": 100000, "divisible": False}
        ]
    }

    response = client.post("/allocate", json=request_data)
    assert response.status_code == 422  # Validation error


def test_invalid_star_rating():
    """Test with invalid star rating (out of range)"""
    request_data = {
        "config": {
            "preference_mode": "stars",
            "allow_cash_compensation": True
        },
        "parties": [
            {"id": "P1", "name": "Alice", "preferences": {"A1": 10}},  # Invalid: > 5
            {"id": "P2", "name": "Bob", "preferences": {"A1": 3}}
        ],
        "assets": [
            {"id": "A1", "name": "Asset 1", "economic_value": 100000, "divisible": False}
        ]
    }

    response = client.post("/allocate", json=request_data)
    assert response.status_code == 422  # Validation error


def test_points_exceed_budget():
    """Test with points exceeding budget"""
    request_data = {
        "config": {
            "preference_mode": "points",
            "total_points_budget": 100,
            "allow_cash_compensation": True
        },
        "parties": [
            {"id": "P1", "name": "Alice", "preferences": {"A1": 60, "A2": 50}},  # Total: 110 > 100
            {"id": "P2", "name": "Bob", "preferences": {"A1": 50, "A2": 50}}
        ],
        "assets": [
            {"id": "A1", "name": "Asset 1", "economic_value": 100000, "divisible": False},
            {"id": "A2", "name": "Asset 2", "economic_value": 100000, "divisible": False}
        ]
    }

    response = client.post("/allocate", json=request_data)
    assert response.status_code == 422  # Validation error


def test_unknown_asset_in_preferences():
    """Test with reference to unknown asset"""
    request_data = {
        "config": {
            "preference_mode": "stars",
            "allow_cash_compensation": True
        },
        "parties": [
            {"id": "P1", "name": "Alice", "preferences": {"A1": 5, "A99": 3}},  # A99 doesn't exist
            {"id": "P2", "name": "Bob", "preferences": {"A1": 3}}
        ],
        "assets": [
            {"id": "A1", "name": "Asset 1", "economic_value": 100000, "divisible": False}
        ]
    }

    response = client.post("/allocate", json=request_data)
    assert response.status_code == 422  # Validation error


def test_duplicate_party_ids():
    """Test with duplicate party IDs"""
    request_data = {
        "config": {
            "preference_mode": "stars",
            "allow_cash_compensation": True
        },
        "parties": [
            {"id": "P1", "name": "Alice", "preferences": {"A1": 5}},
            {"id": "P1", "name": "Bob", "preferences": {"A1": 3}}  # Duplicate ID
        ],
        "assets": [
            {"id": "A1", "name": "Asset 1", "economic_value": 100000, "divisible": False}
        ]
    }

    response = client.post("/allocate", json=request_data)
    assert response.status_code == 422  # Validation error


def test_complex_scenario():
    """Test complex real-world scenario"""
    request_data = {
        "config": {
            "preference_mode": "stars",
            "allow_cash_compensation": True,
            "cash_source": "external",
            "max_net_transfer_per_party": 100000
        },
        "parties": [
            {
                "id": "P1",
                "name": "Alice",
                "preferences": {
                    "house": 5,
                    "car": 3,
                    "savings": 4,
                    "stocks": 4,
                    "furniture": 2
                }
            },
            {
                "id": "P2",
                "name": "Bob",
                "preferences": {
                    "house": 2,
                    "car": 5,
                    "savings": 4,
                    "stocks": 5,
                    "furniture": 3
                }
            }
        ],
        "assets": [
            {"id": "house", "name": "Family Home", "economic_value": 500000, "divisible": False},
            {"id": "car", "name": "Car", "economic_value": 40000, "divisible": False},
            {"id": "savings", "name": "Savings Account", "economic_value": 80000, "divisible": True},
            {"id": "stocks", "name": "Stock Portfolio", "economic_value": 120000, "divisible": True},
            {"id": "furniture", "name": "Furniture", "economic_value": 10000, "divisible": True}
        ]
    }

    response = client.post("/allocate", json=request_data)
    assert response.status_code == 200

    data = response.json()
    assert data["success"] is True

    # Verify total economic value is preserved
    total_asset_value = sum(a["economic_value"] for a in request_data["assets"])
    total_allocated_value = sum(b["total_economic_value"] for b in data["bundles"])
    assert abs(total_allocated_value - total_asset_value) < 1.0  # Within $1

    # Verify cash transfers sum to zero (or close to it)
    total_cash_transfer = sum(b["cash_transfer"] for b in data["bundles"])
    assert abs(total_cash_transfer) < 1.0  # Within $1

    # Check that transfer limits are respected
    for bundle in data["bundles"]:
        assert abs(bundle["cash_transfer"]) <= request_data["config"]["max_net_transfer_per_party"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
