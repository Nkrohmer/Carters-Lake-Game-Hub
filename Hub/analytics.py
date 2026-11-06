# ============================================================
# ANALYTICS
# Manages anonymous game-session data stored in a local CSV.
# ============================================================

import os
import csv
import uuid


FIELDNAMES = [
    "Session ID",
    "Game Name",
    "Player Type",
    "Age",  # Legacy column retained so rewriting the CSV preserves old records.
    "Player Code",
    "Start Time",
    "End Time",
    "Duration Seconds",
]


def get_analytics_file():
    project_folder = os.path.dirname(os.path.abspath(__file__))
    data_folder = os.path.join(project_folder, "data")
    os.makedirs(data_folder, exist_ok=True)
    return os.path.join(data_folder, "analytics.csv")


def _rewrite_sessions(sessions):
    """Write all sessions using the current schema."""
    analytics_file = get_analytics_file()
    with open(analytics_file, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
        writer.writeheader()
        for session in sessions:
            writer.writerow({
                field: session.get(field, "")
                for field in FIELDNAMES
            })


def _migrate_csv_if_needed():
    """Preserve older sessions while adding any newly introduced columns."""
    analytics_file = get_analytics_file()
    if not os.path.isfile(analytics_file):
        return

    try:
        with open(analytics_file, "r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            existing_fields = reader.fieldnames or []
            sessions = list(reader)

        if existing_fields != FIELDNAMES:
            _rewrite_sessions(sessions)
    except (OSError, csv.Error) as error:
        raise RuntimeError(f"Could not prepare analytics CSV: {error}") from error


def save_game_session(
    game_name,
    start_time,
    end_time,
    duration,
    player_type="",
    player_code="",
    session_id=None,
):
    """Append one completed session, including optional visitor attributes."""
    analytics_file = get_analytics_file()
    _migrate_csv_if_needed()

    session = {
        "Session ID": session_id or str(uuid.uuid4()),
        "Game Name": game_name,
        "Player Type": player_type,
        "Player Code": player_code,
        "Start Time": start_time,
        "End Time": end_time,
        "Duration Seconds": duration,
    }

    file_exists = os.path.isfile(analytics_file) and os.path.getsize(analytics_file) > 0
    with open(analytics_file, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
        if not file_exists:
            writer.writeheader()
        writer.writerow(session)

    print("Analytics session saved:", game_name)


def load_sessions():
    analytics_file = get_analytics_file()
    if not os.path.isfile(analytics_file):
        return []

    sessions = []
    try:
        with open(analytics_file, "r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            for row in reader:
                sessions.append(row)
    except Exception as error:
        print("Could not read analytics:", error)

    return sessions


def delete_session(session_id):
    analytics_file = get_analytics_file()
    if not os.path.isfile(analytics_file):
        return

    remaining_sessions = [
        session for session in load_sessions()
        if session.get("Session ID") != session_id
    ]
    _rewrite_sessions(remaining_sessions)
    print("Analytics session deleted:", session_id)


def clear_all_sessions():
    """Keep the current CSV schema but remove all session rows."""
    _rewrite_sessions([])
    print("All analytics sessions cleared.")


def write_sessions(sessions):
    """Rewrite sessions without dropping the visitor fields."""
    _rewrite_sessions(sessions)


def category_counts(sessions):
    """Count recorded categories without guessing ages or changing older records."""
    counts = {'child': 0, 'adult': 0, 'unknown': 0}
    for session in sessions:
        category = str(session.get('Player Type') or '').strip().lower()
        counts[category if category in ('child', 'adult') else 'unknown'] += 1
    return counts


def player_session_label(session):
    code = str(session.get('Player Code') or '').strip().upper()
    category = str(session.get('Player Type') or '').strip().lower()
    name = code if len(code) == 3 and code.isascii() and code.isalpha() else '---'
    return name + ' / ' + (category.title() if category in ('child', 'adult') else 'Not recorded')
