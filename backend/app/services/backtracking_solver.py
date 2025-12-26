import time
import uuid
from typing import List, Optional, Tuple
from backend.app.models.common import Solution, Route, RouteStep, Location
from backend.app.services.solver_base import BaseSolver
import itertools


class BacktrackingSolver(BaseSolver):
    """
    Backtracking solver cho CVRP với ràng buộc chặt về số xe.
    Phù hợp cho bài toán nhỏ (< 20 locations) vì độ phức tạp cao.
    """
    
    def solve(self) -> Solution:
        start_time = time.time()
        customers = [loc for loc in self.input_data.locations if not loc.is_depot]
        depot = self.input_data.depot
        
        if not customers:
            return Solution(job_id=str(uuid.uuid4()), routes=[], summary={})
        
        K = self.input_data.num_vehicles  # Số xe (ràng buộc chặt)
        Q = self.input_data.vehicle_capacity
        
        # Kiểm tra feasibility cơ bản
        total_demand = sum(c.demand for c in customers)
        if total_demand > K * Q:
            return Solution(
                job_id=str(uuid.uuid4()),
                routes=[],
                summary={
                    "computation_time": time.time() - start_time,
                    "algorithm": "Backtracking"
                },
                error="Không tìm được lời giải"
            )
        
        # Kiểm tra nếu có customer nào có demand > capacity
        for c in customers:
            if c.demand > Q:
                return Solution(
                    job_id=str(uuid.uuid4()),
                    routes=[],
                    summary={
                        "computation_time": time.time() - start_time,
                        "algorithm": "Backtracking"
                    },
                    error="Không tìm được lời giải"
                )
        
        # Backtracking để tìm assignment tối ưu
        best_assignment = None
        best_distance = float('inf')
        
        # Thử tất cả các cách phân bổ customers vào K routes
        best_assignment = self._backtrack(customers, K, Q, depot)
        
        if best_assignment is None:
            return Solution(
                job_id=str(uuid.uuid4()),
                routes=[],
                summary={
                    "computation_time": time.time() - start_time,
                    "algorithm": "Backtracking"
                },
                error="Không tìm được lời giải"
            )
        
        # Tạo routes từ assignment
        routes = self._build_routes(best_assignment, depot, Q)
        
        total_dist = sum(r.total_distance for r in routes)
        
        solution = Solution(
            job_id=str(uuid.uuid4()),
            routes=routes,
            summary={
                "total_distance": total_dist,
                "total_vehicles": len(routes),
                "computation_time": time.time() - start_time,
                "algorithm": "Backtracking (Exact)"
            }
        )
        self.calculate_timings(solution)
        return solution
    
    def _backtrack(self, customers: List[Location], K: int, Q: float, depot: Location) -> Optional[List[List[Location]]]:
        """
        Backtracking để tìm cách phân bổ customers vào K routes.
        Mỗi route không vượt quá capacity Q.
        Trả về assignment tối ưu (tổng distance nhỏ nhất).
        """
        n = len(customers)
        
        # Khởi tạo K routes rỗng
        routes: List[List[Location]] = [[] for _ in range(K)]
        route_loads: List[float] = [0.0] * K
        
        best_assignment: Optional[List[List[Location]]] = None
        best_distance = [float('inf')]  # Dùng list để có thể modify trong nested function
        
        def calculate_route_distance(route: List[Location]) -> float:
            """Tính tổng distance của một route (depot -> customers -> depot)"""
            if not route:
                return 0.0
            
            dist = self.distance_matrix.get_distance(depot.id, route[0].id)
            for i in range(len(route) - 1):
                dist += self.distance_matrix.get_distance(route[i].id, route[i + 1].id)
            dist += self.distance_matrix.get_distance(route[-1].id, depot.id)
            return dist
        
        def calculate_total_distance() -> float:
            """Tính tổng distance của tất cả routes"""
            return sum(calculate_route_distance(r) for r in routes)
        
        def optimize_route_order(route: List[Location]) -> List[Location]:
            """Tối ưu thứ tự trong route bằng nearest neighbor"""
            if len(route) <= 1:
                return route
            
            # Nearest neighbor từ depot
            optimized = []
            remaining = route[:]
            current = depot
            
            while remaining:
                nearest = min(remaining, key=lambda c: self.distance_matrix.get_distance(current.id, c.id))
                optimized.append(nearest)
                remaining.remove(nearest)
                current = nearest
            
            return optimized
        
        def backtrack(customer_idx: int):
            nonlocal best_assignment
            
            # Base case: đã phân bổ hết customers
            if customer_idx == n:
                # Tối ưu thứ tự trong mỗi route
                optimized_routes = [optimize_route_order(r[:]) for r in routes]
                
                # Tạo routes tạm để tính distance
                temp_routes = optimized_routes
                total_dist = sum(calculate_route_distance(r) for r in temp_routes)
                
                if total_dist < best_distance[0]:
                    best_distance[0] = total_dist
                    best_assignment = [r[:] for r in optimized_routes]
                return
            
            customer = customers[customer_idx]
            
            # Pruning: nếu current distance đã vượt best, bỏ qua
            current_dist = calculate_total_distance()
            if current_dist >= best_distance[0]:
                return
            
            # Thử đặt customer vào từng route
            for k in range(K):
                # Kiểm tra capacity constraint
                if route_loads[k] + customer.demand <= Q:
                    # Đặt customer vào route k
                    routes[k].append(customer)
                    route_loads[k] += customer.demand
                    
                    # Đệ quy
                    backtrack(customer_idx + 1)
                    
                    # Backtrack
                    routes[k].pop()
                    route_loads[k] -= customer.demand
                
                # Optimization: nếu route k rỗng và ta đã thử, không cần thử các route rỗng khác
                if not routes[k]:
                    break
        
        backtrack(0)
        return best_assignment
    
    def _build_routes(self, assignment: List[List[Location]], depot: Location, Q: float) -> List[Route]:
        """Xây dựng Route objects từ assignment"""
        routes = []
        vehicle_id = 1
        
        for route_customers in assignment:
            if not route_customers:
                # Route rỗng, vẫn tạo để đảm bảo đúng số xe
                routes.append(Route(
                    vehicle_id=vehicle_id,
                    steps=[
                        self._make_step(depot, 0, "depot"),
                        self._make_step(depot, 0, "depot")
                    ],
                    total_distance=0,
                    total_load=0,
                    capacity_utilization=0
                ))
            else:
                steps = []
                current_loc = depot
                total_dist = 0
                total_load = 0
                
                # Start at depot
                steps.append(self._make_step(depot, 0, "depot"))
                
                # Visit customers
                for customer in route_customers:
                    dist = self.distance_matrix.get_distance(current_loc.id, customer.id)
                    total_dist += dist
                    total_load += customer.demand
                    steps.append(self._make_step(customer, dist, "customer", customer.demand))
                    current_loc = customer
                
                # Return to depot
                dist_home = self.distance_matrix.get_distance(current_loc.id, depot.id)
                total_dist += dist_home
                steps.append(self._make_step(depot, dist_home, "depot"))
                
                routes.append(Route(
                    vehicle_id=vehicle_id,
                    steps=steps,
                    total_distance=total_dist,
                    total_load=total_load,
                    capacity_utilization=total_load / Q if Q > 0 else 0
                ))
            
            vehicle_id += 1
        
        return routes
    
    def _make_step(self, loc: Location, dist: float, type_str: str, delivered: float = 0) -> RouteStep:
        return RouteStep(
            location_id=loc.id,
            lat=loc.lat,
            lng=loc.lng,
            type=type_str,
            distance_from_last=dist,
            demand_delivered=delivered
        )


