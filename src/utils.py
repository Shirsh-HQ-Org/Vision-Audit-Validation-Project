import json
from datetime import datetime


def save_json(data, filename, indent=4, ensure_ascii=False):
    """
    Save data to a JSON file.
    """
    try:
        with open(filename, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=indent, ensure_ascii=ensure_ascii)
        print(f"Data successfully saved to {filename}")
        return True
    except Exception as e:
        print(f"Error saving JSON file: {e}")
        return False


def load_json(filename):
    """
    Load data from a JSON file.
    """
    try:
        with open(filename, encoding="utf-8") as file:
            data = json.load(file)
        print(f"Data successfully loaded from {filename}")
        return data
    except FileNotFoundError:
        print(f"Error: File '{filename}' not found")
        return None
    except json.JSONDecodeError as e:
        print(f"Error decoding JSON from {filename}: {e}")
        return None
    except Exception as e:
        print(f"Error loading JSON file: {e}")
        return None


POSSIBLE_FORMATS = [
    "%d/%m/%Y",  # 24/02/2012
    "%m/%d/%Y",  # 02/24/2012
    "%d.%m.%Y",  # 29.04.2023
    "%Y-%m-%d",  # 2012-02-24
]


def parse_date(date_str):
    for fmt in POSSIBLE_FORMATS:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    return None
