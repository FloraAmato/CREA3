# FAIRDIV REST API

A production-ready, containerized REST API for computing fair and efficient allocations of assets among parties.

## Overview

FAIRDIV implements sophisticated fair division algorithms to allocate assets (both divisible and indivisible) among multiple parties based on their preferences. The service ensures fairness through multiple criteria including envy-freeness, proportionality, and utilitarian efficiency, with optional cash compensation to achieve perfect fairness.

## Features

- **Multiple Preference Modes**: Star ratings (1-5) or point allocation
- **Mixed Asset Types**: Handles both divisible (e.g., cash, stocks) and indivisible (e.g., house, car) assets
- **Fairness Guarantees**: Implements envy-free, proportional, and utilitarian allocation
- **Cash Compensation**: Optional monetary transfers to balance allocations
- **Detailed Diagnostics**: Comprehensive fairness metrics and computation notes
- **REST API**: JSON-based API with OpenAPI documentation
- **Docker Ready**: Fully containerized for easy deployment

## Quick Start

### Using Docker (Recommended)

1. Build the Docker image:
```bash
docker build -t fairdiv-api .
```

2. Run the container:
```bash
docker run -p 8000:8000 fairdiv-api
```

3. Access the API:
- API: http://localhost:8000
- Docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

### Local Development

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run the application:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## API Endpoints

### POST /allocate

Compute a fair division allocation.

**Request Body:**

```json
{
  "config": {
    "preference_mode": "stars",
    "total_points_budget": 100,
    "allow_cash_compensation": true,
    "cash_source": "external",
    "max_net_transfer_per_party": null,
    "fairness_priority": ["envy_free", "proportional", "utilitarian"],
    "tie_breaking": "minimize_cash_transfers"
  },
  "parties": [
    {
      "id": "P1",
      "name": "Alice",
      "preferences": {
        "A1": 5,
        "A2": 3,
        "A3": 0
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
      "name": "Family Home",
      "economic_value": 400000,
      "divisible": false
    },
    {
      "id": "A2",
      "name": "Investment Portfolio",
      "economic_value": 200000,
      "divisible": true
    },
    {
      "id": "A3",
      "name": "Car",
      "economic_value": 30000,
      "divisible": false
    }
  ]
}
```

**Response:**

```json
{
  "success": true,
  "allocation": [
    {
      "asset_id": "A1",
      "asset_name": "Family Home",
      "allocations": {
        "P1": 1.0
      },
      "economic_value": 400000
    },
    {
      "asset_id": "A2",
      "asset_name": "Investment Portfolio",
      "allocations": {
        "P1": 0.375,
        "P2": 0.625
      },
      "economic_value": 200000
    },
    {
      "asset_id": "A3",
      "asset_name": "Car",
      "allocations": {
        "P2": 1.0
      },
      "economic_value": 30000
    }
  ],
  "bundles": [
    {
      "party_id": "P1",
      "party_name": "Alice",
      "assets": {
        "A1": 1.0,
        "A2": 0.375
      },
      "total_economic_value": 475000,
      "total_utility": 0.825,
      "cash_transfer": -160000,
      "final_value": 315000
    },
    {
      "party_id": "P2",
      "party_name": "Bob",
      "assets": {
        "A2": 0.625,
        "A3": 1.0
      },
      "total_economic_value": 155000,
      "total_utility": 0.925,
      "cash_transfer": 160000,
      "final_value": 315000
    }
  ],
  "fairness_metrics": {
    "is_envy_free": true,
    "is_ef1": true,
    "is_proportional": true,
    "total_utility": 1.75,
    "nash_welfare": 0.763125,
    "max_envy": 0.0,
    "envy_matrix": {
      "P1": {"P1": 0.0, "P2": 0.0},
      "P2": {"P1": 0.0, "P2": 0.0}
    }
  },
  "diagnostics": {
    "algorithm_used": "Multi-stage fairness-aware allocation with optional cash compensation",
    "computation_notes": [
      "Starting fair division allocation",
      "Mode: stars, Parties: 2, Assets: 3",
      "Indivisible assets: 2, Divisible assets: 1",
      "Allocating indivisible assets using maximum Nash welfare",
      "Indivisible assets allocated to maximize fairness",
      "Allocating divisible assets to balance utilities",
      "Divisible assets allocated proportionally to preferences",
      "Calculating cash compensation",
      "Total value: $630,000.00, Target per party: $315,000.00",
      "Alice pays $160,000.00",
      "Calculating fairness metrics",
      "Envy-free: True, EF1: True, Proportional: True",
      "Total utility: 1.750, Nash welfare: 0.763125"
    ],
    "warnings": [],
    "cash_compensation_applied": true,
    "utility_matrix": {
      "P1": {"A1": 1.0, "A2": 0.6, "A3": 0.0},
      "P2": {"A1": 0.4, "A2": 1.0, "A3": 0.8}
    }
  }
}
```

### GET /health

Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "version": "1.0.0"
}
```

### GET /

API information and available endpoints.

## Algorithm

The FAIRDIV algorithm works in multiple stages:

1. **Utility Matrix Construction**: Normalizes preferences (stars or points) into a utility matrix on a 0-1 scale per party.

2. **Indivisible Asset Allocation**: Uses maximum Nash welfare (product of utilities) to allocate indivisible assets. For small problems, tries all possible allocations; for larger problems, uses a greedy heuristic.

3. **Divisible Asset Allocation**: Allocates divisible assets proportionally to parties' utilities for those assets.

4. **Cash Compensation** (optional): Computes monetary transfers to balance economic values:
   - Calculates target value per party (equal shares by default)
   - Computes actual value received by each party
   - Determines transfers to equalize final values
   - Respects maximum transfer limits if specified

5. **Fairness Analysis**: Evaluates the allocation against multiple criteria:
   - **Envy-Free (EF)**: No party prefers another's bundle to their own
   - **EF1**: Envy-free up to one item
   - **Proportional**: Each party receives at least 1/n of total value by their valuation
   - **Utilitarian**: Maximizes total utility
   - **Nash Welfare**: Maximizes product of utilities (balances efficiency and equity)

## Configuration Options

### Preference Modes

- **stars**: Ratings from 0-5, normalized to 0-1 utility scale
- **points**: Fixed point budget distributed across assets, normalized to sum to 1

### Cash Compensation

- **allow_cash_compensation**: Enable/disable monetary transfers
- **cash_source**:
  - `external`: Cash comes from outside the asset pool
  - `existing_assets`: Cash must come from divisible assets in the pool
- **max_net_transfer_per_party**: Optional limit on absolute transfer amount

### Fairness Priority

Order of importance when fairness criteria conflict:
1. **envy_free**: Minimize envy between parties
2. **proportional**: Ensure each party gets fair share
3. **utilitarian**: Maximize total utility

## Examples

### Example 1: Divorce Settlement (Stars Mode)

Two parties dividing marital assets with star ratings:

```bash
curl -X POST http://localhost:8000/allocate \
  -H "Content-Type: application/json" \
  -d '{
    "config": {
      "preference_mode": "stars",
      "allow_cash_compensation": true,
      "cash_source": "external"
    },
    "parties": [
      {
        "id": "spouse1",
        "name": "Alex",
        "preferences": {"house": 5, "car": 3, "savings": 4, "furniture": 2}
      },
      {
        "id": "spouse2",
        "name": "Jordan",
        "preferences": {"house": 2, "car": 5, "savings": 4, "furniture": 3}
      }
    ],
    "assets": [
      {"id": "house", "name": "Family Home", "economic_value": 500000, "divisible": false},
      {"id": "car", "name": "Car", "economic_value": 40000, "divisible": false},
      {"id": "savings", "name": "Savings", "economic_value": 100000, "divisible": true},
      {"id": "furniture", "name": "Furniture", "economic_value": 20000, "divisible": true}
    ]
  }'
```

### Example 2: Business Partnership Dissolution (Points Mode)

Three partners dividing business assets with 100-point budgets:

```bash
curl -X POST http://localhost:8000/allocate \
  -H "Content-Type: application/json" \
  -d '{
    "config": {
      "preference_mode": "points",
      "total_points_budget": 100,
      "allow_cash_compensation": true,
      "cash_source": "external",
      "max_net_transfer_per_party": 50000
    },
    "parties": [
      {
        "id": "P1",
        "name": "Alice",
        "preferences": {"equipment": 40, "inventory": 30, "ip": 30}
      },
      {
        "id": "P2",
        "name": "Bob",
        "preferences": {"equipment": 20, "inventory": 50, "ip": 30}
      },
      {
        "id": "P3",
        "name": "Carol",
        "preferences": {"equipment": 10, "inventory": 20, "ip": 70}
      }
    ],
    "assets": [
      {"id": "equipment", "name": "Equipment", "economic_value": 150000, "divisible": false},
      {"id": "inventory", "name": "Inventory", "economic_value": 200000, "divisible": true},
      {"id": "ip", "name": "Intellectual Property", "economic_value": 300000, "divisible": true}
    ]
  }'
```

### Example 3: No Cash Compensation

Allocation without monetary transfers:

```bash
curl -X POST http://localhost:8000/allocate \
  -H "Content-Type: application/json" \
  -d '{
    "config": {
      "preference_mode": "stars",
      "allow_cash_compensation": false
    },
    "parties": [
      {
        "id": "P1",
        "name": "Alice",
        "preferences": {"A1": 5, "A2": 3}
      },
      {
        "id": "P2",
        "name": "Bob",
        "preferences": {"A1": 3, "A2": 5}
      }
    ],
    "assets": [
      {"id": "A1", "name": "Asset 1", "economic_value": 100000, "divisible": false},
      {"id": "A2", "name": "Asset 2", "economic_value": 100000, "divisible": false}
    ]
  }'
```

## Testing

Run the test suite:

```bash
pytest tests/ -v
```

Run a specific test:

```bash
pytest tests/test_allocate.py::test_basic_allocation -v
```

## Project Structure

```
.
├── app/
│   ├── __init__.py           # Package initialization
│   ├── main.py               # FastAPI application
│   ├── models.py             # Pydantic schemas
│   └── core/
│       ├── __init__.py
│       └── fairdiv.py        # Fair division algorithm
├── tests/
│   ├── __init__.py
│   └── test_allocate.py      # API tests
├── requirements.txt          # Python dependencies
├── Dockerfile                # Container build file
└── README.md                 # This file
```

## Technical Details

### Technology Stack

- **Language**: Python 3.11
- **Framework**: FastAPI 0.104.1
- **Server**: Uvicorn (ASGI)
- **Validation**: Pydantic 2.5.0
- **Testing**: pytest 7.4.3
- **Container**: Docker (python:3.11-slim base)

### Performance

- Indivisible asset allocation:
  - Brute force for ≤10 assets and ≤4 parties (optimal)
  - Greedy heuristic for larger problems (approximate)
- Divisible asset allocation: O(n × m) where n=parties, m=assets
- Cash compensation: O(n) where n=parties

### Security

- Non-root user in container
- Input validation via Pydantic
- CORS middleware configured
- Health checks included
- Comprehensive error handling

## License

Copyright 2025. All rights reserved.

## Support

For issues, questions, or contributions, please contact the development team.
