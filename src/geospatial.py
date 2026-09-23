"""Validate pharmacy locations and find nearby pharmacies."""

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from config import EARTH_RADIUS, NEIGHBOR_RADIUS_KM


# Report the share of active pharmacies with missing coordinates.
def print_geospatial_summary(merged_data):
    total_pharmacies = merged_data["MainAccount_ID"].nunique()
    missing_location = merged_data[
        merged_data["LatitudePoint"].isna() | merged_data["LongitudePoint"].isna()
    ]["MainAccount_ID"].nunique()

    print(f"Total Pharmacies: {total_pharmacies}")
    print(f"Pharmacies without coordinates: {missing_location}")
    print(f"Missing Location Ratio: {missing_location / total_pharmacies:.2%}")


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


# Print one pharmacy and its neighbors when locations are available.
def print_neighbor_example(neighbor_dict):
    if not neighbor_dict:
        return
    example_pharmacy = next(iter(neighbor_dict))
    print("Pharmacy:", example_pharmacy)
    print("Nearby Pharmacies:", neighbor_dict[example_pharmacy])


# Convert the neighbor mapping into one row per pharmacy-neighbor pair.
def build_neighbor_df(neighbor_dict):
    neighbor_rows = []
    for pharmacy, neighbors in neighbor_dict.items():
        for neighbor in neighbors:
            neighbor_rows.append([pharmacy, neighbor])

    return pd.DataFrame(
        neighbor_rows,
        columns=["Pharmacy_ID", "Neighbor_ID"],
    )


# Summarize neighbor counts and report pharmacies without neighbors.
def print_neighbor_summary(neighbor_dict, neighbor_df):
    neighbor_counts = neighbor_df.groupby("Pharmacy_ID").size()
    no_neighbor = sum(len(v) == 0 for v in neighbor_dict.values())

    print("No Neighbours Pharmacies", no_neighbor)
    print("Neighbour Count", neighbor_counts.describe())
