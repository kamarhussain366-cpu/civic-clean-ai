"""
================================================================================
Civic Clean AI - Module 2: Priority & Routing Optimization Service
================================================================================

This module solves the Vehicle Routing Problem (VRP) using Google OR-Tools.
It dispatches municipal garbage trucks from a designated MCD depot to visit
all pending/in-progress waste reports along mathematically optimal routes,
minimizing total travel distance and fuel consumption.

Concepts Explained:
1. Haversine Formula:
   Calculates great-circle distance between two GPS coordinates on Earth's sphere.
2. Distance Matrix:
   An N x N matrix storing pairwise travel distances between the depot and all report stops.
3. OR-Tools RoutingIndexManager & RoutingModel:
   - RoutingIndexManager maps between internal solver indices and physical node IDs.
   - RoutingModel encapsulates the graph, vehicles, costs, and constraints.
4. Transit Callback & Arc Cost:
   Tells the solver how much "cost" (distance in meters) it takes to travel between any two nodes.
5. FirstSolutionStrategy (PATH_CHEAPEST_ARC):
   Greedily builds an initial routing path by connecting the cheapest available edges,
   providing fast, high-quality VRP solutions in milliseconds.
"""

import math
import logging
from typing import List, Tuple, Dict, Any, Optional

logger = logging.getLogger(__name__)


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculates great-circle distance in kilometers between two coordinates
    using the Haversine formula.
    
    Formula:
      a = sin²(Δlat/2) + cos(lat1) * cos(lat2) * sin²(Δlon/2)
      c = 2 * atan2(√a, √(1-a))
      d = R * c  (where R = 6371.0 km Earth radius)
    """
    R = 6371.0  # Earth's mean radius in km

    # Convert degrees to radians
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    # Haversine formula
    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    distance_km = R * c

    return round(distance_km, 4)


def build_distance_matrix(locations: List[Tuple[float, float]]) -> List[List[int]]:
    """
    Builds a 2D symmetric distance matrix for a list of (latitude, longitude) tuples.
    Index 0 is always the depot, and indices 1..N are report stops.
    
    Returns:
      2D matrix of integer distances in METERS.
      (Google OR-Tools requires integer costs for exact constraint propagation).
    """
    num_nodes = len(locations)
    matrix = [[0] * num_nodes for _ in range(num_nodes)]

    for i in range(num_nodes):
        for j in range(num_nodes):
            if i == j:
                matrix[i][j] = 0
            else:
                dist_km = haversine_distance(
                    locations[i][0], locations[i][1],
                    locations[j][0], locations[j][1]
                )
                # Convert km to integer meters for OR-Tools solver
                matrix[i][j] = int(round(dist_km * 1000))

    return matrix


def _fallback_greedy_vrp(
    report_locations: List[Tuple[float, float]],
    depot_location: Tuple[float, float],
    num_trucks: int
) -> Dict[str, List[int]]:
    """
    Lightweight greedy nearest-neighbor fallback in case OR-Tools is unable
    to find a solution or encounters unexpected constraint limits.
    Distributes stops evenly among available trucks.
    """
    routes: Dict[str, List[int]] = {f"truck_{i + 1}": [] for i in range(num_trucks)}
    if not report_locations:
        return routes

    remaining = list(range(len(report_locations)))
    current_truck = 0

    while remaining:
        truck_key = f"truck_{(current_truck % num_trucks) + 1}"
        # Pick the unvisited stop closest to the last stop or depot
        if not routes[truck_key]:
            prev_lat, prev_lon = depot_location
        else:
            prev_idx = routes[truck_key][-1]
            prev_lat, prev_lon = report_locations[prev_idx]

        best_stop = None
        best_dist = float("inf")
        for stop_idx in remaining:
            cur_lat, cur_lon = report_locations[stop_idx]
            d = haversine_distance(prev_lat, prev_lon, cur_lat, cur_lon)
            if d < best_dist:
                best_dist = d
                best_stop = stop_idx

        if best_stop is not None:
            routes[truck_key].append(best_stop)
            remaining.remove(best_stop)

        current_truck += 1

    return routes


def compute_optimal_routes(
    report_locations: List[Tuple[float, float]],
    depot_location: Tuple[float, float],
    num_trucks: int = 2
) -> Dict[str, List[int]]:
    """
    Solves the Vehicle Routing Problem (VRP) using Google OR-Tools.
    
    Args:
      report_locations: List of (latitude, longitude) for waste pickup sites.
      depot_location: (latitude, longitude) of municipal sanitation headquarters.
      num_trucks: Number of garbage collection trucks available (default 2).
      
    Returns:
      Dictionary mapping truck identifiers to zero-indexed report indices:
      {
        "truck_1": [0, 3, 1],
        "truck_2": [2, 4]
      }
    """
    num_reports = len(report_locations)

    # Initialize empty routes dictionary
    routes: Dict[str, List[int]] = {f"truck_{i + 1}": [] for i in range(num_trucks)}

    # If there are no reports to visit, return empty truck schedules
    if num_reports == 0:
        return routes

    # Combine depot + report locations into one list: Depot is ALWAYS index 0
    all_locations = [depot_location] + list(report_locations)
    num_nodes = len(all_locations)

    # If we have fewer reports than trucks, adjust active vehicles to avoid solver underflow
    effective_trucks = min(num_trucks, num_reports)

    try:
        from ortools.constraint_solver import pywrapcp, routing_enums_pb2

        # 1. Build distance matrix in meters
        distance_matrix = build_distance_matrix(all_locations)

        # 2. Create the Routing Index Manager
        #    Parameters: (number of nodes, number of vehicles, depot node index)
        manager = pywrapcp.RoutingIndexManager(num_nodes, effective_trucks, 0)

        # 3. Create Routing Model
        routing = pywrapcp.RoutingModel(manager)

        # 4. Create and register a transit callback
        #    Defines the cost (distance) of moving from node i to node j
        def distance_callback(from_index: int, to_index: int) -> int:
            from_node = manager.IndexToNode(from_index)
            to_node = manager.IndexToNode(to_index)
            return distance_matrix[from_node][to_node]

        transit_callback_index = routing.RegisterTransitCallback(distance_callback)

        # 5. Define cost of each arc (edge)
        routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

        # 6. Add Distance Dimension to balance route lengths across vehicles
        dimension_name = "Distance"
        routing.AddDimension(
            transit_callback_index,
            0,            # no slack (waiting time)
            3000000,      # maximum travel distance per vehicle (3000 km)
            True,         # start cumul to zero
            dimension_name
        )
        distance_dimension = routing.GetDimensionOrDie(dimension_name)
        distance_dimension.SetGlobalSpanCostCoefficient(100)  # balances workload among trucks

        # 7. Setting first solution heuristic
        search_parameters = pywrapcp.DefaultRoutingSearchParameters()
        search_parameters.first_solution_strategy = (
            routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
        )
        search_parameters.time_limit.seconds = 5  # fast timeout for web response

        # 8. Solve the VRP
        solution = routing.SolveWithParameters(search_parameters)

        if not solution:
            logger.warning("[RoutingService] No OR-Tools solution found. Falling back to greedy VRP.")
            return _fallback_greedy_vrp(report_locations, depot_location, num_trucks)

        # 9. Extract routes from the solution
        for vehicle_id in range(num_trucks):
            truck_key = f"truck_{vehicle_id + 1}"
            routes[truck_key] = []

            if vehicle_id < effective_trucks:
                index = routing.Start(vehicle_id)
                while not routing.IsEnd(index):
                    node = manager.IndexToNode(index)
                    # Node 0 is the depot; nodes 1..N map to report indices 0..(N-1)
                    if node != 0:
                        report_index = node - 1
                        routes[truck_key].append(report_index)
                    index = solution.Value(routing.NextVar(index))

        return routes

    except Exception as e:
        logger.warning(f"[RoutingService] OR-Tools exception: {e}. Using greedy fallback.")
        return _fallback_greedy_vrp(report_locations, depot_location, num_trucks)
