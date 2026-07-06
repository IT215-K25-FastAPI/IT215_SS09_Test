from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

app = FastAPI()

flights_db: list[dict] = [
    {
        "id": 1,
        "flight_number": "VN-213",
        "destination": "Da Nang",
        "available_seats": 45,
        "status": "scheduled",
        "created_at": "2026-07-01T06:00:00Z",
    },
    {
        "id": 2,
        "flight_number": "VJ-122",
        "destination": "Phu Quoc",
        "available_seats": 12,
        "status": "scheduled",
        "created_at": "2026-07-01T07:30:00Z",
    },
]

_next_id = max(f["id"] for f in flights_db) + 1


class FlightStatus(str, Enum):
    scheduled = "scheduled"
    delayed = "delayed"
    landed = "landed"


class FlightCreateRequest(BaseModel):
    flight_number: str = Field(..., min_length=5, max_length=10)
    destination: str = Field(..., min_length=1)
    available_seats: int = Field(..., ge=1)

    @field_validator("flight_number")
    @classmethod
    def flight_number_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("flight_number không được để trống")
        return v

    @field_validator("destination")
    @classmethod
    def destination_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("destination không được để trống")
        return v


def build_envelope(
    status_code: int,
    message: str,
    data: Optional[Any],
    error: Optional[str],
    path: str,
):
    return {
        "statusCode": status_code,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "path": path,
    }


def find_flight_index(flight_id: int) -> Optional[int]:
    for idx, flight in enumerate(flights_db):
        if flight["id"] == flight_id:
            return idx
    return None


def find_flight_by_number(flight_number: str) -> Optional[dict]:
    for flight in flights_db:
        if flight["flight_number"] == flight_number:
            return flight
    return None


@app.exception_handler(HTTPException)
def http_exception_handler(request: Request, exc: HTTPException):
    detail = (
        exc.detail
        if isinstance(exc.detail, dict)
        else {"message": str(exc.detail), "error": None}
    )
    envelope = build_envelope(
        status_code=exc.status_code,
        message=detail.get("message", "lỗi xảy ra!"),
        data=None,
        error=detail.get("error"),
        path=str(request.url.path),
    )
    return JSONResponse(status_code=exc.status_code, content=envelope)


@app.get("/flights")
def get_flights(request: Request, status: Optional[FlightStatus] = None):
    if status is None:
        result = flights_db
    else:
        result = [f for f in flights_db if f["status"] == status.value]

    return build_envelope(
        status_code=200,
        message="Lấy danh sách chuyến bay thành công",
        data=result,
        error=None,
        path=str(request.url.path),
    )


@app.post("/flights", status_code=status.HTTP_201_CREATED)
def create_flight(payload: FlightCreateRequest, request: Request):
    global _next_id

    if find_flight_by_number(payload.flight_number) is not None:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Lỗi: Số hiệu chuyến bay này đã tồn tại trên hệ thống điều hành!",
                "error": "ERR-AIR-01: Flight number conflict in current active schedule database.",
            },
        )

    new_flight = {
        "id": _next_id,
        "flight_number": payload.flight_number,
        "destination": payload.destination,
        "available_seats": payload.available_seats,
        "status": FlightStatus.scheduled.value,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    flights_db.append(new_flight)
    _next_id += 1

    return build_envelope(
        status_code=201,
        message="Khởi tạo chuyến bay mới thành công!",
        data=new_flight,
        error=None,
        path=str(request.url.path),
    )


@app.delete("/flight/{flight_id}")
def delete_flight(flight_id: int, request: Request):
    idx = find_flight_index(flight_id)

    if idx is None:
        raise HTTPException(
            status_code=404,
            detail={
                "message": "Lỗi: Không tìm thấy mã chuyến bay yêu cầu để hủy!",
                "error": "ERR-AIR-02: Target flight ID is missing from system scope.",
            },
        )
    flights_db.pop(idx)

    return build_envelope(
        status_code=200,
        message="Hủy chuyến bay thành công!",
        data=None,
        error=None,
        path=str(request.url.path),
    )
