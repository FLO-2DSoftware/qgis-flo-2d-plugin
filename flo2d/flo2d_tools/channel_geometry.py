import numpy as np


def find_channel_banks(xiyi):
    """Identify the controlling banks and thalweg."""

    elevations = [row[2] for row in xiyi]

    jmin = min(range(len(elevations)), key=lambda i: elevations[i])
    jleft = max(range(jmin + 1), key=lambda i: elevations[i])
    jright = max(range(jmin, len(elevations)), key=lambda i: elevations[i])

    return jleft, jmin, jright


def calculate_channel_geometry(xiyi):
    """Calculate natural cross section hydraulic geometry
    using the controlling banks and thalweg.
    """

    jleft, jmin, jright = find_channel_banks(xiyi)

    # Bank and bed elevations.
    left_bank_elev = xiyi[jleft][2]
    right_bank_elev = xiyi[jright][2]
    bed_elev = xiyi[jmin][2]

    # Full cross section width.
    full_width = xiyi[-1][1] - xiyi[0][1]

    # Width between the controlling banks.
    bank_width = xiyi[jright][1] - xiyi[jleft][1]

    # Maximum channel depth.
    bankfull = max(left_bank_elev, right_bank_elev)
    max_depth = bankfull - bed_elev

    # Maximum cross-sectional flow area.
    xs_area = 0.0

    for j in range(jleft + 1, jright + 1):
        x1, y1 = xiyi[j - 1][1:]
        x2, y2 = xiyi[j][1:]

        d1 = bankfull - y1
        d2 = bankfull - y2

        xs_area += 0.5 * (d1 + d2) * (x2 - x1)

    return {
        "full_width": full_width,
        "bank_width": bank_width,
        "max_depth": max_depth,
        "xs_area": xs_area,
        "bed_elev": bed_elev,
        "left_bank_elev": left_bank_elev,
        "right_bank_elev": right_bank_elev,
    }


def reduce_cross_section(xiyi, max_stations=300):
    """
    Reduce the station count while preserving the endpoints,
    controlling banks, thalweg and significant terrain features.
    """

    if len(xiyi) <= max_stations:
        return xiyi

    stations = np.array([row[1] for row in xiyi], dtype=float)
    elevations = np.array([row[2] for row in xiyi], dtype=float)

    if not np.all(np.isfinite(stations)) or not np.all(np.isfinite(elevations)):
        raise ValueError("Invalid station or elevation data.")

    if np.any(np.diff(stations) <= 0):
        raise ValueError("Station distances must be strictly increasing.")

    jleft, jmin, jright = find_channel_banks(xiyi)

    # Protect endpoints, controlling banks and thalweg.
    keep = {0, len(xiyi) - 1, jleft, jmin, jright}

    # Retain the entire effective channel if possible.
    effective = set(range(jleft, jright + 1))

    if len(keep | effective) <= max_stations:
        keep.update(effective)

    # Identify stations within the controlling banks.
    inside = np.zeros(len(xiyi), dtype=bool)
    inside[jleft:jright + 1] = True

    while len(keep) < max_stations:

        indices = sorted(keep)

        interpolated = np.interp(
            stations,
            stations[indices],
            elevations[indices]
        )

        errors = np.abs(elevations - interpolated)
        errors[indices] = -1.0

        # Prioritize geometry within the controlling banks.
        inside_errors = np.where(inside, errors, -1.0)

        if np.max(inside_errors) > 1e-9:
            next_index = int(np.argmax(inside_errors))
        else:
            next_index = int(np.argmax(errors))

        if errors[next_index] <= 1e-9:
            if len(keep) >= 6:
                break

        keep.add(next_index)

    return [xiyi[i] for i in sorted(keep)]