def parse_number(s):
    """
    Try to parse a string into an int or float.
    Returns:
        int if the string is an integer
        float if the string is a decimal number
    Raises:
        ValueError if the string cannot be converted
    """
    if not isinstance(s, str):
        raise TypeError("Input must be a string")

    s = s.strip()  # Remove leading/trailing spaces
    if not s:
        raise ValueError("Empty string cannot be converted to a number")

    try:
        # Try integer conversion first
        return int(s)
    except ValueError:
        try:
            # Try float conversion
            return float(s)
        except ValueError:
            raise ValueError(f"'{s}' is not a valid number")