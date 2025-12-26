import random
import time
import uuid
from typing import List
from backend.app.models.common import Solution, Route, RouteStep, Location, CVRPInput
from backend.app.services.solver_base import BaseSolver

class GeneticSolver(BaseSolver):
    def solve(self) -> Solution:
        start_time = time.time()
        
        # Params (could be extracted to input)
        POP_SIZE = 50
        GENERATIONS = 100
        MUTATION_RATE = 0.1
        VEHICLE_PENALTY = 10000  # Penalty cho mỗi xe vượt quá K
        
        # Initial Population: Random Permutations of Customers
        customers = [loc for loc in self.input_data.locations if not loc.is_depot]
        depot = self.input_data.depot
        K = self.input_data.num_vehicles  # Số xe (ràng buộc chặt)
        Q = self.input_data.vehicle_capacity
        
        if not customers:
            return Solution(job_id=str(uuid.uuid4()), routes=[], summary={})
        
        # Kiểm tra feasibility cơ bản
        total_demand = sum(c.demand for c in customers)
        
        # Kiểm tra nếu tổng demand vượt quá tổng capacity
        if total_demand > K * Q:
            return Solution(
                job_id=str(uuid.uuid4()),
                routes=[],
                summary={
                    "computation_time": time.time() - start_time,
                    "algorithm": "Genetic Algorithm"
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
                        "algorithm": "Genetic Algorithm"
                    },
                    error="Không tìm được lời giải"
                )

        population = []
        for _ in range(POP_SIZE):
            perm = customers[:]
            random.shuffle(perm)
            population.append(perm)
            
        best_solution = None
        best_fitness = float('inf')
        best_num_vehicles = float('inf')
        
        for gen in range(GENERATIONS):
            # Evaluate Fitness (Total Distance via Split) với penalty cho vượt số xe
            scored_pop = []
            for chrom in population:
                routes, dist = self._decode_chrom(chrom)
                num_vehicles = len(routes)
                
                # Thêm penalty nếu vượt quá số xe cho phép
                penalty = max(0, num_vehicles - K) * VEHICLE_PENALTY
                fitness = dist + penalty
                
                scored_pop.append((fitness, chrom, routes, num_vehicles))
                
                # Ưu tiên solution với số xe <= K
                if num_vehicles <= K and dist < best_fitness:
                    best_fitness = dist
                    best_solution = routes
                    best_num_vehicles = num_vehicles
                elif best_solution is None:
                    # Fallback nếu chưa có solution nào
                    best_fitness = dist
                    best_solution = routes
                    best_num_vehicles = num_vehicles
            
            # Selection / Crossover / Mutation (Simplified)
            # Sort by fitness (lower is better)
            scored_pop.sort(key=lambda x: x[0])
            
            # Elitism
            new_pop = [x[1] for x in scored_pop[:POP_SIZE//2]]
            
            # Fill rest with crossover/mutation of top 50%
            while len(new_pop) < POP_SIZE:
                parent = random.choice(new_pop[:10]) # Pick from top 10
                child = self._mutate(parent)
                new_pop.append(child)
            
            population = new_pop

        # Kiểm tra ràng buộc chặt số xe
        if best_num_vehicles > K:
            return Solution(
                job_id=str(uuid.uuid4()),
                routes=[],
                summary={
                    "computation_time": time.time() - start_time,
                    "algorithm": "Genetic Algorithm"
                },
                error="Không tìm được lời giải"
            )

        solution = Solution(
            job_id=str(uuid.uuid4()),
            routes=best_solution,
            summary={
                "total_distance": best_fitness,
                "total_vehicles": len(best_solution),
                "computation_time": time.time() - start_time,
                "algorithm": "Genetic Algorithm"
            }
        )
        self.calculate_timings(solution)
        return solution

    def _decode_chrom(self, customers: List[Location]):
        """
        Split permutation into routes based on capacity (Greedy Split).
        This is 'Route First, Cluster Second' approach implicitly, 
        or rather 'Giant Tour' splitting.
        """
        routes = []
        vehicle_id = 1
        
        Q = self.input_data.vehicle_capacity
        depot = self.input_data.depot
        
        current_route_steps = []
        current_load = 0
        current_dist = 0
        current_loc = depot
        
        # Init first route
        current_route_steps.append(self._make_step(depot, 0, "depot"))
        
        for cust in customers:
            if current_load + cust.demand <= Q:
                # Add to current
                dist = self.distance_matrix.get_distance(current_loc.id, cust.id)
                current_dist += dist
                current_load += cust.demand
                current_route_steps.append(self._make_step(cust, dist, "customer", cust.demand))
                current_loc = cust
            else:
                # Close current
                dist_home = self.distance_matrix.get_distance(current_loc.id, depot.id)
                current_dist += dist_home
                current_route_steps.append(self._make_step(depot, dist_home, "depot"))
                
                routes.append(Route(
                    vehicle_id=vehicle_id,
                    steps=current_route_steps,
                    total_distance=current_dist,
                    total_load=current_load,
                    capacity_utilization=current_load/Q if Q>0 else 0
                ))
                vehicle_id += 1
                
                # Start new
                current_route_steps = [self._make_step(depot, 0, "depot")]
                current_load = 0
                current_dist = 0
                current_loc = depot
                
                # Add cust
                dist = self.distance_matrix.get_distance(current_loc.id, cust.id)
                current_dist += dist
                current_load += cust.demand
                current_route_steps.append(self._make_step(cust, dist, "customer", cust.demand))
                current_loc = cust
                
        # Close last
        dist_home = self.distance_matrix.get_distance(current_loc.id, depot.id)
        current_dist += dist_home
        current_route_steps.append(self._make_step(depot, dist_home, "depot"))
        
        routes.append(Route(
            vehicle_id=vehicle_id,
            steps=current_route_steps,
            total_distance=current_dist,
            total_load=current_load,
            capacity_utilization=current_load/Q if Q>0 else 0
        ))
        
        total_total_dist = sum(r.total_distance for r in routes)
        return routes, total_total_dist

    def _make_step(self, loc, dist, type_str, delivered=0):
        return RouteStep(
            location_id=loc.id,
            lat=loc.lat,
            lng=loc.lng,
            type=type_str,
            distance_from_last=dist,
            demand_delivered=delivered
        )

    def _mutate(self, chrom: List[Location]) -> List[Location]:
        # Swap mutation
        new_chrom = chrom[:]
        i, j = random.sample(range(len(chrom)), 2)
        new_chrom[i], new_chrom[j] = new_chrom[j], new_chrom[i]
        return new_chrom

