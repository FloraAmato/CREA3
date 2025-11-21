#!/usr/bin/env python3
"""
Example usage script for FAIRDIV API

This script demonstrates how to use the FAIRDIV API to allocate assets fairly.
Run the API server first: uvicorn app.main:app --host 0.0.0.0 --port 8000
"""

import requests
import json


def example_divorce_settlement():
    """Example: Divorce settlement with mixed assets"""
    print("\n" + "="*80)
    print("EXAMPLE 1: Divorce Settlement")
    print("="*80)

    request_data = {
        "config": {
            "preference_mode": "stars",
            "allow_cash_compensation": True,
            "cash_source": "external"
        },
        "parties": [
            {
                "id": "spouse1",
                "name": "Alice",
                "preferences": {
                    "house": 5,
                    "car": 3,
                    "savings": 4,
                    "furniture": 2
                }
            },
            {
                "id": "spouse2",
                "name": "Bob",
                "preferences": {
                    "house": 2,
                    "car": 5,
                    "savings": 4,
                    "furniture": 3
                }
            }
        ],
        "assets": [
            {
                "id": "house",
                "name": "Family Home",
                "economic_value": 500000,
                "divisible": False
            },
            {
                "id": "car",
                "name": "Car",
                "economic_value": 40000,
                "divisible": False
            },
            {
                "id": "savings",
                "name": "Savings",
                "economic_value": 100000,
                "divisible": True
            },
            {
                "id": "furniture",
                "name": "Furniture",
                "economic_value": 20000,
                "divisible": True
            }
        ]
    }

    response = requests.post("http://localhost:8000/allocate", json=request_data)

    if response.status_code == 200:
        result = response.json()
        print_allocation_result(result)
    else:
        print(f"Error: {response.status_code}")
        print(response.text)


def example_business_dissolution():
    """Example: Business partnership dissolution with points"""
    print("\n" + "="*80)
    print("EXAMPLE 2: Business Partnership Dissolution")
    print("="*80)

    request_data = {
        "config": {
            "preference_mode": "points",
            "total_points_budget": 100,
            "allow_cash_compensation": True,
            "cash_source": "external",
            "max_net_transfer_per_party": 50000
        },
        "parties": [
            {
                "id": "P1",
                "name": "Alice",
                "preferences": {
                    "equipment": 40,
                    "inventory": 30,
                    "ip": 30
                }
            },
            {
                "id": "P2",
                "name": "Bob",
                "preferences": {
                    "equipment": 20,
                    "inventory": 50,
                    "ip": 30
                }
            },
            {
                "id": "P3",
                "name": "Carol",
                "preferences": {
                    "equipment": 10,
                    "inventory": 20,
                    "ip": 70
                }
            }
        ],
        "assets": [
            {
                "id": "equipment",
                "name": "Equipment",
                "economic_value": 150000,
                "divisible": False
            },
            {
                "id": "inventory",
                "name": "Inventory",
                "economic_value": 200000,
                "divisible": True
            },
            {
                "id": "ip",
                "name": "Intellectual Property",
                "economic_value": 300000,
                "divisible": True
            }
        ]
    }

    response = requests.post("http://localhost:8000/allocate", json=request_data)

    if response.status_code == 200:
        result = response.json()
        print_allocation_result(result)
    else:
        print(f"Error: {response.status_code}")
        print(response.text)


def example_simple_two_party():
    """Example: Simple two-party allocation"""
    print("\n" + "="*80)
    print("EXAMPLE 3: Simple Two-Party Allocation")
    print("="*80)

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
                    "A2": 3,
                    "A3": 1
                }
            },
            {
                "id": "P2",
                "name": "Bob",
                "preferences": {
                    "A1": 2,
                    "A2": 5,
                    "A3": 4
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
            },
            {
                "id": "A3",
                "name": "Asset 3",
                "economic_value": 50000,
                "divisible": False
            }
        ]
    }

    response = requests.post("http://localhost:8000/allocate", json=request_data)

    if response.status_code == 200:
        result = response.json()
        print_allocation_result(result)
    else:
        print(f"Error: {response.status_code}")
        print(response.text)


def print_allocation_result(result):
    """Print allocation result in a readable format"""
    if not result.get("success"):
        print(f"\n❌ Allocation failed: {result.get('error')}")
        return

    print("\n📊 ALLOCATION RESULTS")
    print("-" * 80)

    # Print bundles
    print("\n🎁 Party Bundles:")
    for bundle in result["bundles"]:
        print(f"\n  {bundle['party_name']} (ID: {bundle['party_id']})")
        print(f"    Assets received:")
        for asset_id, fraction in bundle["assets"].items():
            if fraction == 1.0:
                print(f"      - {asset_id}: 100%")
            else:
                print(f"      - {asset_id}: {fraction*100:.1f}%")
        print(f"    Economic value: ${bundle['total_economic_value']:,.2f}")
        print(f"    Utility (0-1 scale): {bundle['total_utility']:.3f}")
        if bundle["cash_transfer"] != 0:
            direction = "receives" if bundle["cash_transfer"] > 0 else "pays"
            print(f"    Cash transfer: {direction} ${abs(bundle['cash_transfer']):,.2f}")
        print(f"    Final value: ${bundle['final_value']:,.2f}")

    # Print fairness metrics
    print("\n⚖️  Fairness Metrics:")
    metrics = result["fairness_metrics"]
    print(f"    Envy-Free: {'✓' if metrics['is_envy_free'] else '✗'}")
    print(f"    EF1 (Envy-Free up to 1 item): {'✓' if metrics['is_ef1'] else '✗'}")
    print(f"    Proportional: {'✓' if metrics['is_proportional'] else '✗'}")
    print(f"    Total Utility: {metrics['total_utility']:.3f}")
    print(f"    Nash Welfare: {metrics['nash_welfare']:.6f}")
    print(f"    Max Envy: {metrics['max_envy']:.3f}")

    # Print key diagnostics
    print("\n📝 Key Notes:")
    diagnostics = result["diagnostics"]
    for note in diagnostics["computation_notes"][:5]:  # First 5 notes
        print(f"    • {note}")

    if diagnostics["warnings"]:
        print("\n⚠️  Warnings:")
        for warning in diagnostics["warnings"]:
            print(f"    • {warning}")


def check_api_health():
    """Check if API is running"""
    try:
        response = requests.get("http://localhost:8000/health", timeout=2)
        if response.status_code == 200:
            data = response.json()
            print(f"\n✓ API is running (version {data['version']})\n")
            return True
        else:
            print("\n✗ API returned unexpected status code\n")
            return False
    except requests.exceptions.ConnectionError:
        print("\n✗ Cannot connect to API. Is it running?")
        print("Start the API with: uvicorn app.main:app --host 0.0.0.0 --port 8000\n")
        return False
    except Exception as e:
        print(f"\n✗ Error checking API health: {e}\n")
        return False


def main():
    """Run example scenarios"""
    print("\n" + "="*80)
    print("FAIRDIV API - Example Usage")
    print("="*80)

    # Check if API is running
    if not check_api_health():
        return

    # Run examples
    try:
        example_simple_two_party()
        example_divorce_settlement()
        example_business_dissolution()

        print("\n" + "="*80)
        print("Examples completed successfully!")
        print("="*80 + "\n")

    except Exception as e:
        print(f"\n❌ Error running examples: {e}\n")


if __name__ == "__main__":
    main()
