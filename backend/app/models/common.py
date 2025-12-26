from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class Location(BaseModel):
    id: str
    lat: float
    lng: float
    demand: float
    is_depot: bool = False
    
    class Config:
        from_attributes = True

class Vehicle(BaseModel):
    id: int
    capacity: float

class RouteStep(BaseModel):
    location_id: str
    lat: float
    lng: float
    type: str # 'depot' or 'customer'
    demand_delivered: float = 0
    arrival_time: Optional[float] = None
    distance_from_last: float = 0
    path_geometry: Optional[List[List[float]]] = None  # Geometry path từ điểm trước đến điểm này ([[lat, lng], ...])

class Route(BaseModel):
    vehicle_id: int
    steps: List[RouteStep]
    total_distance: float
    total_load: float
    capacity_utilization: float

class CVRPInput(BaseModel):
    locations: List[Location]
    num_vehicles: int
    vehicle_capacity: float
    depot: Location
    algorithm: str = "kmeans" # 'kmeans', 'genetic', 'backtracking'
    distance_mode: str = "haversine" # 'haversine' (đường chim bay) hoặc 'osrm' (đường giao thông thực tế)
    osrm_url: Optional[str] = None # URL của OSRM server (mặc định: http://router.project-osrm.org)
    params: Dict[str, Any] = {}

class Solution(BaseModel):
    job_id: str
    routes: List[Route]
    summary: Dict[str, Any] # global stats like total_distance, computation_time
    error: Optional[str] = None  # Error message khi không tìm được lời giải

