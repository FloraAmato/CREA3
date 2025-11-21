"""FAIRDIV REST API - FastAPI Application"""

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import logging

from app.models import AllocationRequest, AllocationResponse, HealthResponse
from app.core.fairdiv import allocate_fair_division
from app import __version__

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="FAIRDIV API",
    description="Fair Division Allocation REST API - Computes fair and efficient allocations of assets among parties",
    version=__version__,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["General"])
async def root():
    """Root endpoint - API information"""
    return {
        "name": "FAIRDIV API",
        "version": __version__,
        "description": "Fair Division Allocation REST API",
        "endpoints": {
            "health": "/health",
            "allocate": "/allocate",
            "docs": "/docs",
            "openapi": "/openapi.json"
        }
    }


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """Health check endpoint"""
    logger.info("Health check requested")
    return HealthResponse(
        status="healthy",
        version=__version__
    )


@app.post(
    "/allocate",
    response_model=AllocationResponse,
    status_code=status.HTTP_200_OK,
    tags=["Allocation"],
    summary="Compute fair division allocation",
    description="""
    Computes a fair and efficient allocation of assets among parties.

    The algorithm:
    1. Normalizes party preferences into utility matrices
    2. Allocates indivisible assets using maximum Nash welfare
    3. Allocates divisible assets proportionally to preferences
    4. Applies cash compensation if enabled to balance allocations
    5. Returns detailed allocation, fairness metrics, and diagnostics

    Supports:
    - Star ratings (1-5) or point allocation preferences
    - Divisible and indivisible assets
    - Optional cash compensation
    - Multiple fairness criteria (envy-free, proportional, utilitarian)
    """
)
async def allocate(request: AllocationRequest):
    """
    Main allocation endpoint

    Args:
        request: AllocationRequest containing config, parties, and assets

    Returns:
        AllocationResponse with allocation results, fairness metrics, and diagnostics

    Raises:
        HTTPException: If validation fails or allocation encounters an error
    """
    try:
        logger.info(
            f"Allocation requested: {len(request.parties)} parties, "
            f"{len(request.assets)} assets, mode={request.config.preference_mode}"
        )

        # Validate request
        _validate_allocation_request(request)

        # Perform allocation
        response = allocate_fair_division(request)

        if response.success:
            logger.info(
                f"Allocation successful: envy_free={response.fairness_metrics.is_envy_free}, "
                f"proportional={response.fairness_metrics.is_proportional}"
            )
        else:
            logger.error(f"Allocation failed: {response.error}")

        return response

    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Unexpected error during allocation: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


def _validate_allocation_request(request: AllocationRequest):
    """
    Validate allocation request for business logic constraints

    Args:
        request: AllocationRequest to validate

    Raises:
        ValueError: If validation fails
    """
    # Validate that all assets referenced in preferences exist
    asset_ids = {a.id for a in request.assets}

    for party in request.parties:
        for asset_id in party.preferences.keys():
            if asset_id not in asset_ids:
                raise ValueError(
                    f"Party {party.id} references unknown asset {asset_id}"
                )

    # Validate preference values based on mode
    if request.config.preference_mode == "stars":
        for party in request.parties:
            for asset_id, rating in party.preferences.items():
                if not (0 <= rating <= 5):
                    raise ValueError(
                        f"Party {party.id} has invalid star rating {rating} for asset {asset_id}. "
                        "Star ratings must be between 0 and 5."
                    )

    elif request.config.preference_mode == "points":
        if request.config.total_points_budget is None:
            raise ValueError(
                "total_points_budget must be specified when using points mode"
            )

        for party in request.parties:
            total_points = sum(party.preferences.values())
            # Allow some tolerance
            if total_points > request.config.total_points_budget * 1.01:
                raise ValueError(
                    f"Party {party.id} has allocated {total_points} points, "
                    f"which exceeds budget of {request.config.total_points_budget}"
                )

    # Validate that at least one party has non-zero preferences
    all_zero = True
    for party in request.parties:
        if any(v > 0 for v in party.preferences.values()):
            all_zero = False
            break

    if all_zero:
        raise ValueError(
            "At least one party must have non-zero preferences"
        )

    logger.info("Request validation passed")


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "error": "Internal server error occurred",
            "detail": str(exc)
        }
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )
