from abc import ABC, abstractmethod
from backend.app.models.common import CVRPInput, Solution, Route, Location
import math
import os
from typing import Dict, Optional, List
import requests

class DistanceMatrix:
    """
    Distance Matrix với 2 modes:
    - 'haversine': Đường chim bay (Haversine formula) - nhanh, không cần internet
    - 'osrm': Đường giao thông thực tế (OSRM API) - chính xác hơn, cần internet/OSRM server
    """
    def __init__(self, locations: list[Location], mode: str = 'haversine', osrm_url: Optional[str] = None):
        self.locations = locations
        self.loc_map = {loc.id: loc for loc in locations}
        self.mode = mode.lower()
        self.osrm_url = osrm_url or os.getenv('OSRM_URL', 'http://router.project-osrm.org')
        self._cache: Dict[tuple, float] = {}  # Cache để tránh gọi API nhiều lần
        
        # Pre-calculate distance matrix nếu dùng OSRM và số lượng locations không quá lớn
        if self.mode == 'osrm' and len(locations) <= 100:
            self._precompute_matrix()
    
    def _precompute_matrix(self):
        """Pre-compute toàn bộ distance matrix để tối ưu performance"""
        try:
            coords = [[loc.lng, loc.lat] for loc in self.locations]
            url = f"{self.osrm_url}/table/v1/driving/{';'.join([f'{c[0]},{c[1]}' for c in coords])}"
            params = {'annotations': 'distance'}
            
            response = requests.get(url, params=params, timeout=30)
            if response.status_code == 200:
                data = response.json()
                distances = data.get('distances', [])
                for i, loc1 in enumerate(self.locations):
                    for j, loc2 in enumerate(self.locations):
                        if i < len(distances) and j < len(distances[i]):
                            # OSRM trả về distance bằng mét, convert sang km
                            dist_km = distances[i][j] / 1000.0
                            self._cache[(loc1.id, loc2.id)] = dist_km
                print(f"Pre-computed OSRM distance matrix for {len(self.locations)} locations")
            else:
                print(f"OSRM pre-compute failed, falling back to Haversine")
                self.mode = 'haversine'
        except Exception as e:
            print(f"OSRM pre-compute error: {e}, falling back to Haversine")
            self.mode = 'haversine'
        
    def get_distance(self, id1: str, id2: str) -> float:
        # Check cache first
        cache_key = (id1, id2)
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        loc1 = self.loc_map[id1]
        loc2 = self.loc_map[id2]
        
        # Same location
        if id1 == id2:
            return 0.0
        
        if self.mode == 'osrm':
            dist = self._osrm_distance(loc1, loc2)
        else:
            dist = self._haversine(loc1.lat, loc1.lng, loc2.lat, loc2.lng)
        
        # Cache result
        self._cache[cache_key] = dist
        return dist

    def _haversine(self, lat1, lon1, lat2, lon2):
        """Tính khoảng cách đường chim bay (Haversine formula)"""
        R = 6371  # Earth radius in km
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlambda = math.radians(lon2 - lon1)
        
        a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return R * c
    
    def _osrm_distance(self, loc1: Location, loc2: Location) -> float:
        """Tính khoảng cách đường giao thông thực tế qua OSRM API"""
        try:
            # OSRM format: lng,lat (longitude trước, latitude sau)
            url = f"{self.osrm_url}/route/v1/driving/{loc1.lng},{loc1.lat};{loc2.lng},{loc2.lat}"
            params = {'overview': 'false', 'geometries': 'geojson'}
            
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 'Ok' and len(data.get('routes', [])) > 0:
                    # OSRM trả về distance bằng mét, convert sang km
                    distance_m = data['routes'][0]['distance']
                    return distance_m / 1000.0
            # Fallback to Haversine nếu OSRM fail
            return self._haversine(loc1.lat, loc1.lng, loc2.lat, loc2.lng)
        except Exception as e:
            # Fallback to Haversine nếu có lỗi
            print(f"OSRM request failed: {e}, using Haversine fallback")
            return self._haversine(loc1.lat, loc1.lng, loc2.lat, loc2.lng)
    
    def get_route_geometry(self, loc1: Location, loc2: Location) -> Optional[List[List[float]]]:
        """
        Lấy geometry path (danh sách các điểm) giữa 2 locations từ OSRM.
        Chỉ hoạt động khi mode='osrm'. Trả về None nếu không có hoặc mode='haversine'.
        Returns: [[lat, lng], [lat, lng], ...] hoặc None
        """
        if self.mode != 'osrm':
            return None
        
        try:
            url = f"{self.osrm_url}/route/v1/driving/{loc1.lng},{loc1.lat};{loc2.lng},{loc2.lat}"
            params = {'overview': 'full', 'geometries': 'geojson'}  # 'full' để lấy toàn bộ geometry
            
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 'Ok' and len(data.get('routes', [])) > 0:
                    # OSRM trả về geometry dạng GeoJSON: [[lng, lat], [lng, lat], ...]
                    geometry = data['routes'][0]['geometry']['coordinates']
                    # Convert sang format [lat, lng] cho Leaflet
                    return [[coord[1], coord[0]] for coord in geometry]
            return None
        except Exception as e:
            print(f"OSRM geometry request failed: {e}")
            return None

class BaseSolver(ABC):
    def __init__(self, input_data: CVRPInput, distance_mode: str = 'haversine', osrm_url: Optional[str] = None):
        """
        Args:
            input_data: CVRP input data
            distance_mode: 'haversine' (đường chim bay) hoặc 'osrm' (đường giao thông thực tế)
            osrm_url: URL của OSRM server (mặc định: http://router.project-osrm.org)
        """
        self.input_data = input_data
        self.distance_matrix = DistanceMatrix(
            input_data.locations, 
            mode=distance_mode,
            osrm_url=osrm_url
        )
        self.distance_mode = distance_mode

    @abstractmethod
    def solve(self) -> Solution:
        pass

    def calculate_timings(self, solution: Solution, average_speed_kmh: float = 40.0) -> Solution:
        """
        Tính toán thời gian đến (arrival_time) cho từng điểm trong route.
        Giả định thời gian bắt đầu là 0.
        Average speed mặc định: 40 km/h.
        """
        for route in solution.routes:
            current_time = 0.0
            for step in route.steps:
                # Thời gian di chuyển = Khoảng cách / Vận tốc
                travel_time = step.distance_from_last / average_speed_kmh
                current_time += travel_time
                step.arrival_time = current_time
        return solution
    
    def enrich_routes_with_geometry(self, solution: Solution) -> Solution:
        """
        Enrich routes với geometry path từ OSRM (nếu distance_mode = 'osrm').
        Chỉ gọi method này nếu muốn hiển thị đường giao thông thực tế trên map.
        """
        if self.distance_mode != 'osrm':
            return solution
        
        from backend.app.models.common import RouteStep
        
        for route in solution.routes:
            for i in range(1, len(route.steps)):
                prev_step = route.steps[i - 1]
                current_step = route.steps[i]
                
                # Lấy location objects
                prev_loc = self.distance_matrix.loc_map.get(prev_step.location_id)
                current_loc = self.distance_matrix.loc_map.get(current_step.location_id)
                
                if prev_loc and current_loc:
                    geometry = self.distance_matrix.get_route_geometry(prev_loc, current_loc)
                    if geometry:
                        # Lưu geometry vào current_step (path từ prev_step đến current_step)
                        current_step.path_geometry = geometry
        
        return solution

