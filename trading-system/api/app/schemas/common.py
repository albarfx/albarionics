"""
Common Pydantic schemas for the MT5 Trading System.
Contains base response models and common validation schemas.
"""

from pydantic import BaseModel, Field, validator
from typing import Any, Dict, List, Optional, Generic, TypeVar
from datetime import datetime
from enum import Enum

# Generic type for data responses
T = TypeVar('T')


class BaseResponse(BaseModel):
    """Base response schema for all API endpoints."""
    success: bool = Field(default=True, description="Indicates if the request was successful")
    message: str = Field(description="Human-readable message about the response")
    timestamp: float = Field(description="Unix timestamp when the response was generated")
    request_id: Optional[str] = Field(default=None, description="Unique request identifier for tracing")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Operation completed successfully",
                "timestamp": 1756302000.123,
                "request_id": "req_123456789"
            }
        }


class DataResponse(BaseResponse, Generic[T]):
    """Generic data response schema."""
    data: T = Field(description="Response data payload")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Data retrieved successfully",
                "timestamp": 1756302000.123,
                "request_id": "req_123456789",
                "data": {}
            }
        }


class ListResponse(BaseResponse, Generic[T]):
    """Response schema for list endpoints with pagination."""
    data: List[T] = Field(description="List of items")
    total: int = Field(ge=0, description="Total number of items available")
    page: int = Field(ge=1, description="Current page number")
    per_page: int = Field(ge=1, le=100, description="Number of items per page")
    total_pages: int = Field(ge=1, description="Total number of pages")

    @validator('total_pages', always=True)
    def calculate_total_pages(cls, v, values):
        """Calculate total pages based on total items and per_page."""
        total = values.get('total', 0)
        per_page = values.get('per_page', 50)
        return max(1, (total + per_page - 1) // per_page)

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Items retrieved successfully",
                "timestamp": 1756302000.123,
                "request_id": "req_123456789",
                "data": [],
                "total": 0,
                "page": 1,
                "per_page": 50,
                "total_pages": 1
            }
        }


class ErrorResponse(BaseResponse):
    """Error response schema."""
    success: bool = Field(default=False, description="Always false for error responses")
    error_code: Optional[str] = Field(default=None, description="Machine-readable error code")
    error_details: Optional[Dict[str, Any]] = Field(default=None, description="Additional error details")

    class Config:
        schema_extra = {
            "example": {
                "success": False,
                "message": "Validation error occurred",
                "timestamp": 1756302000.123,
                "request_id": "req_123456789",
                "error_code": "VALIDATION_ERROR",
                "error_details": {
                    "field": "symbol",
                    "issue": "Invalid symbol format"
                }
            }
        }


class PaginationParams(BaseModel):
    """Query parameters for pagination."""
    page: int = Field(default=1, ge=1, description="Page number to retrieve")
    per_page: int = Field(default=50, ge=1, le=100, description="Number of items per page")
    
    @property
    def skip(self) -> int:
        """Calculate skip value for database queries."""
        return (self.page - 1) * self.per_page
    
    @property
    def limit(self) -> int:
        """Get limit value for database queries."""
        return self.per_page
    
    class Config:
        schema_extra = {
            "example": {
                "page": 1,
                "per_page": 50
            }
        }


class SortOrder(str, Enum):
    """Sort order enumeration."""
    ASC = "asc"
    DESC = "desc"


class SortParams(BaseModel):
    """Query parameters for sorting."""
    sort_by: Optional[str] = Field(default=None, description="Field to sort by")
    sort_order: SortOrder = Field(default=SortOrder.DESC, description="Sort order")
    
    class Config:
        schema_extra = {
            "example": {
                "sort_by": "created_at",
                "sort_order": "desc"
            }
        }


class FilterParams(BaseModel):
    """Base class for filter parameters."""
    start_date: Optional[datetime] = Field(default=None, description="Filter from this date")
    end_date: Optional[datetime] = Field(default=None, description="Filter until this date")
    
    @validator('end_date')
    def end_date_after_start_date(cls, v, values):
        """Ensure end_date is after start_date."""
        start_date = values.get('start_date')
        if start_date and v and v <= start_date:
            raise ValueError('end_date must be after start_date')
        return v

    class Config:
        schema_extra = {
            "example": {
                "start_date": "2025-01-01T00:00:00Z",
                "end_date": "2025-12-31T23:59:59Z"
            }
        }


class HealthStatus(str, Enum):
    """Health status enumeration."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


class ComponentHealth(BaseModel):
    """Health status for individual components."""
    status: HealthStatus = Field(description="Component health status")
    message: Optional[str] = Field(default=None, description="Additional health information")
    last_check: datetime = Field(description="When the health was last checked")
    response_time_ms: Optional[float] = Field(default=None, description="Component response time in milliseconds")

    class Config:
        schema_extra = {
            "example": {
                "status": "healthy",
                "message": "Database connection active",
                "last_check": "2025-08-27T21:43:00Z",
                "response_time_ms": 12.5
            }
        }


class MessageResponse(BaseResponse):
    """Simple message response schema."""
    pass


class SystemHealthResponse(BaseResponse):
    """System health check response."""
    status: HealthStatus = Field(description="Overall system health status")
    components: Dict[str, ComponentHealth] = Field(description="Health status of individual components")
    uptime_seconds: float = Field(description="System uptime in seconds")
    version: str = Field(description="Application version")

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "System health check completed",
                "timestamp": 1756302000.123,
                "status": "healthy",
                "components": {
                    "database": {
                        "status": "healthy",
                        "message": "PostgreSQL connection active",
                        "last_check": "2025-08-27T21:43:00Z",
                        "response_time_ms": 12.5
                    },
                    "redis": {
                        "status": "healthy", 
                        "message": "Redis connection active",
                        "last_check": "2025-08-27T21:43:00Z",
                        "response_time_ms": 3.2
                    }
                },
                "uptime_seconds": 3600.0,
                "version": "1.0.0"
            }
        }
