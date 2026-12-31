"""Ask the user until the input is valid."""


def ask_text(prompt):
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("  This cannot be empty")


def ask_int(prompt, minimum=1, default=None):
    """Whole number of at least `minimum`. Enter gives `default` if set."""
    while True:
        value = input(prompt).strip()
        if not value and default is not None:
            return default
        if value.isdecimal() and int(value) >= minimum:
            return int(value)
        print(f"  Please enter a whole number, {minimum} or more")


def ask_location(prompt):
    """Latitude and longitude on one line, separated by space or comma."""
    while True:
        parts = input(prompt).replace(",", " ").split()
        try:
            lat, lon = map(float, parts)
        except ValueError:
            print("  Enter latitude and longitude, e.g. 23.107635 72.596646")
            continue
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return lat, lon
        print("  Latitude must be -90 to 90, longitude -180 to 180")
