import numpy as np
from sklearn.cluster import KMeans
from typing import List, Dict
from backend.app.models.common import Solution, Route, RouteStep, Location
from backend.app.services.solver_base import BaseSolver
import uuid
import time
import math

class KMeansGreedySolver(BaseSolver):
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
        
        # Kiểm tra nếu tổng demand vượt quá tổng capacity
        if total_demand > K * Q:
            return Solution(
                job_id=str(uuid.uuid4()),
                routes=[],
                summary={
                    "computation_time": time.time() - start_time,
                    "algorithm": "KMeans + Greedy TSP"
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
                        "algorithm": "KMeans + Greedy TSP"
                    },
                    error="Không tìm được lời giải"
                )
        
        # Số clusters = số xe (ràng buộc chặt)
        effective_k = min(K, len(customers))  # Không thể có nhiều clusters hơn customers

        # 1. K-Means Clustering
        coords = np.array([[c.lat, c.lng] for c in customers])
        
        # If K=1, no need to cluster, just one big group
        if effective_k > 1:
            kmeans = KMeans(n_clusters=effective_k, random_state=42, n_init=10)
            labels = kmeans.fit_predict(coords)
            clusters: Dict[int, List[Location]] = {i: [] for i in range(effective_k)}
            for idx, label in enumerate(labels):
                clusters[label].append(customers[idx])
        else:
            clusters = {0: customers}

        final_routes = []
        vehicle_idx_counter = 0
        warnings = []
        
        # 2. Solve TSP for each cluster with Capacity Constraint
        for cluster_id in clusters:
            cluster_nodes = clusters[cluster_id]
            if not cluster_nodes:
                continue
                
            # This might generate multiple routes if the cluster is too heavy
            cluster_routes, cluster_warnings = self._solve_cluster_capacitated(
                depot, cluster_nodes, vehicle_idx_counter + 1, Q
            )
            
            final_routes.extend(cluster_routes)
            warnings.extend(cluster_warnings)
            vehicle_idx_counter += len(cluster_routes)

        # 3. Kiểm tra ràng buộc chặt số xe
        if len(final_routes) > K:
            return Solution(
                job_id=str(uuid.uuid4()),
                routes=[],
                summary={
                    "computation_time": time.time() - start_time,
                    "algorithm": "KMeans + Greedy TSP"
                },
                error="Không tìm được lời giải"
            )
        
        # 4. Summarize
        total_dist = sum(r.total_distance for r in final_routes)
        
        summary = {
            "total_distance": total_dist,
            "total_vehicles": len(final_routes),
            "computation_time": time.time() - start_time,
            "algorithm": "KMeans + Greedy TSP (Capacitated)"
        }
        if warnings:
            summary["warnings"] = warnings

        solution = Solution(
            job_id=str(uuid.uuid4()),
            routes=final_routes,
            summary=summary
        )
        self.calculate_timings(solution)
        return solution

    def _solve_cluster_capacitated(self, depot: Location, nodes: List[Location], start_vehicle_id: int, capacity: float):
        """
        Routes a set of nodes. If total demand > capacity, splits into multiple routes 
        using a Greedy strategy (Nearest Neighbor that fits).
        """
        routes = []
        unvisited = nodes[:]
        current_vehicle_id = start_vehicle_id
        warnings = []
        
        while unvisited:
            # Start a new route
            current_route_steps = []
            current_load = 0
            current_dist = 0
            
            # Start at Depot
            current_loc = depot
            current_route_steps.append(RouteStep(
                location_id=depot.id,
                lat=depot.lat,
                lng=depot.lng,
                type="depot",
                distance_from_last=0
            ))
            
            route_active = True
            
            while route_active and unvisited:
                # Find nearest unvisited that fits capacity
                nearest = None
                min_dist = float('inf')
                nearest_idx = -1
                
                # Try to find something that fits
                candidates_that_fit = []
                for idx, candidate in enumerate(unvisited):
                     if current_load + candidate.demand <= capacity:
                         dist = self.distance_matrix.get_distance(current_loc.id, candidate.id)
                         candidates_that_fit.append((idx, candidate, dist))

                if candidates_that_fit:
                    # Pick nearest
                    candidates_that_fit.sort(key=lambda x: x[2])
                    nearest_idx, nearest, min_dist = candidates_that_fit[0]
                elif len(current_route_steps) == 1 and unvisited:
                    # If we are at depot and NOTHING fits (i.e. item > capacity), pick the smallest item anyway to make progress
                    # (Violation of capacity, but prevents infinite loop)
                    nearest_idx = 0
                    nearest = unvisited[0]
                    min_dist = self.distance_matrix.get_distance(current_loc.id, nearest.id)
                    warnings.append(f"Node {nearest.id} demand {nearest.demand} > capacity {capacity}. Force adding.")
                
                if nearest:
                    # Move to node
                    current_load += nearest.demand
                    current_dist += min_dist
                    current_route_steps.append(RouteStep(
                        location_id=nearest.id,
                        lat=nearest.lat,
                        lng=nearest.lng,
                        type="customer",
                        demand_delivered=nearest.demand,
                        distance_from_last=min_dist
                    ))
                    current_loc = nearest
                    unvisited.pop(nearest_idx)
                else:
                    # No node fits, or no nodes left
                    route_active = False
            
            # Return to Depot
            dist_to_home = self.distance_matrix.get_distance(current_loc.id, depot.id)
            current_dist += dist_to_home
            current_route_steps.append(RouteStep(
                location_id=depot.id,
                lat=depot.lat,
                lng=depot.lng,
                type="depot",
                distance_from_last=dist_to_home
            ))
            
            utilization = current_load / capacity if capacity > 0 else 0
            
            routes.append(Route(
                vehicle_id=current_vehicle_id,
                steps=current_route_steps,
                total_distance=current_dist,
                total_load=current_load,
                capacity_utilization=utilization
            ))
            
            current_vehicle_id += 1
            
        return routes, warnings
