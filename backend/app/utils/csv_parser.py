import pandas as pd
from io import BytesIO
from typing import List, Tuple
from backend.app.models.common import Location
import math

REQUIRED_COLUMNS = {'lat', 'lng', 'demand'}

def parse_csv_to_locations(file_content: bytes) -> Tuple[List[Location], Location]:
    """
    Parses CSV bytes and returns a list of locations and the depot.
    Handles empty lines, missing values, and basic validation.
    """
    try:
        # Read CSV, skip blank lines automatically by default in pandas
        # But explicitly drop fully empty rows or rows with all NaN
        df = pd.read_csv(BytesIO(file_content))
    except Exception as e:
        raise ValueError(f"Invalid CSV file: {str(e)}")

    if df.empty:
        raise ValueError("CSV file is empty")

    # Normalize column names to lowercase and strip whitespace
    df.columns = df.columns.str.lower().str.strip()
    
    # Check missing columns
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    # Drop rows where all required columns are NaN
    df.dropna(subset=list(REQUIRED_COLUMNS), how='any', inplace=True)
    
    # If empty after dropna
    if df.empty:
        raise ValueError("CSV file contains no valid data rows")

    locations = []
    depot = None

    for index, row in df.iterrows():
        try:
            # ID generation if missing or NaN
            if 'id' in df.columns and pd.notna(row['id']):
                loc_id = str(row['id']).strip()
            else:
                loc_id = f"loc_{index}"
            
            # Type detection
            loc_type = str(row['type']).lower().strip() if 'type' in df.columns and pd.notna(row['type']) else None
            
            # Convert and validate numbers
            try:
                demand = float(row['demand'])
                lat = float(row['lat'])
                lng = float(row['lng'])
            except (ValueError, TypeError):
                # Skip rows with non-numeric data in critical columns
                continue

            # Validate Lat/Lng bounds
            if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
                raise ValueError(f"Invalid coordinates for location {loc_id}: ({lat}, {lng})")
            
            if demand < 0:
                raise ValueError(f"Negative demand for location {loc_id}: {demand}")

            # Depot detection logic
            is_depot = False
            if loc_type == 'depot':
                is_depot = True
            elif demand == 0 and depot is None:
                # Assume first 0-demand node is depot if not specified
                is_depot = True
                
            loc = Location(
                id=loc_id,
                lat=lat,
                lng=lng,
                demand=demand,
                is_depot=is_depot
            )
            
            if is_depot:
                if depot is None:
                    depot = loc
                else:
                    # If multiple depots, treat others as 0-demand customers or ignore 'is_depot' flag for them
                    # For this implementation, we only support one depot.
                    # We'll just add them as locations.
                    loc.is_depot = False 
            
            locations.append(loc)

        except Exception as e:
            # Log or re-raise with context
            raise ValueError(f"Error parsing row {index}: {str(e)}")

    if not locations:
        raise ValueError("No valid locations found in CSV")

    # If no depot found, assume the first row is the depot
    if depot is None:
        locations[0].is_depot = True
        locations[0].demand = 0 # Enforce 0 demand for depot
        depot = locations[0]
        
    return locations, depot
