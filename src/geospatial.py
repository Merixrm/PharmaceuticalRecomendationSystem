"""Validate pharmacy locations and find nearby pharmacies."""

import numpy as np
from sklearn.neighbors import BallTree

from config import EARTH_RADIUS, NEIGHBOR_RADIUS_KM


# Extract distinct pharmacy locations and remove missing, zero or out-of-range coordinates.
def build_pharmacy_locations(merged_data):
    pharmacy_locations = merged_data[
        ["MainAccount_ID", "LatitudePoint", "LongitudePoint"]
    ].drop_duplicates()

    print("All Pharmacy Locations\n\n", pharmacy_locations.head(), end="\n\n")
    print(f"Number Of All pharmacy locations: {len(pharmacy_locations)}")

    invalid_coordinates = pharmacy_locations[
        (~pharmacy_locations["LatitudePoint"].between(-90, 90)) |
        (~pharmacy_locations["LongitudePoint"].between(-180, 180))
    ]
    zero_coordinates = pharmacy_locations[
        (pharmacy_locations["LatitudePoint"] == 0) &
        (pharmacy_locations["LongitudePoint"] == 0)
    ]

    # Remove missing coordinates
    pharmacy_locations = pharmacy_locations.dropna(
        subset=["LatitudePoint", "LongitudePoint"]
    )

    pharmacy_locations = pharmacy_locations[
        ~((pharmacy_locations["LatitudePoint"] == 0) & (pharmacy_locations["LongitudePoint"] == 0))
    ]
    # Keep only valid Earth coordinates
    pharmacy_locations = pharmacy_locations[
        pharmacy_locations["LatitudePoint"].between(-90, 90) &
        pharmacy_locations["LongitudePoint"].between(-180, 180)
    ]

    print("Zero Coordinates:", len(zero_coordinates))
    print("Invalid Coordinates:", len(invalid_coordinates))
    print(f"Valid pharmacy locations: {len(pharmacy_locations)}")
    return pharmacy_locations


# Find nearby pharmacies with a haversine BallTree and exclude the pharmacy itself.
def build_neighbor_dict(pharmacy_locations, radius_km=NEIGHBOR_RADIUS_KM):
    if pharmacy_locations.empty:
        return {}
    coords = np.radians(
        pharmacy_locations[["LatitudePoint", "LongitudePoint"]].values
    )
    tree = BallTree(coords, metric="haversine")
    radius = radius_km / EARTH_RADIUS
    indices = tree.query_radius(coords, r=radius)

    neighbor_dict = {}
    for idx, neighbors in enumerate(indices):
        pharmacy = pharmacy_locations.iloc[idx]["MainAccount_ID"]
        neighbor_ids = pharmacy_locations.iloc[neighbors]["MainAccount_ID"].tolist()
        if pharmacy in neighbor_ids:
            neighbor_ids.remove(pharmacy)
        neighbor_dict[pharmacy] = neighbor_ids

    return neighbor_dict

