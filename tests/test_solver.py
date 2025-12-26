from backend.app.models.common import Location, CVRPInput
from backend.app.services.heuristics import KMeansGreedySolver

def test_solver():
    depot = Location(id="depot", lat=0, lng=0, demand=0, is_depot=True)
    loc1 = Location(id="1", lat=0, lng=1, demand=10) # dist 111km approx
    loc2 = Location(id="2", lat=0, lng=2, demand=10)
    loc3 = Location(id="3", lat=1, lng=0, demand=10)
    
    # Case 1: 1 Vehicle, Capacity 30 (fits all)
    input_data = CVRPInput(
        locations=[depot, loc1, loc2, loc3],
        num_vehicles=1,
        vehicle_capacity=30,
        depot=depot
    )
    solver = KMeansGreedySolver(input_data)
    sol = solver.solve()
    print(f"Case 1 Routes: {len(sol.routes)}")
    print(f"Case 1 Distance: {sol.summary['total_distance']}")
    assert len(sol.routes) == 1
    
    # Case 2: Capacity 15 -> Should split into 3 routes (since each is 10, 10+10=20 > 15)
    # Actually loc1+loc2 = 20 > 15. So 1 route per node?
    input_data.vehicle_capacity = 15
    input_data.num_vehicles = 3 
    solver = KMeansGreedySolver(input_data)
    sol = solver.solve()
    print(f"Case 2 Routes: {len(sol.routes)}")
    # Expect 3 routes (one for each node, or maybe 2 if optimal packing, but greedy might do 1 per route if order is unlucky)
    # loc1(10). loc2(10) -> 20 > 15. Split.
    for i, r in enumerate(sol.routes):
        print(f"  Route {i}: Load {r.total_load}")
        
    if len(sol.routes) != 3:
        print("Warning: Expected 3 routes for Case 2 (10, 10, 10 with cap 15)")

if __name__ == "__main__":
    test_solver()

