# ============================================================
# ANALYTICS
# Manages anonymous game-session data stored in a local CSV.
# ============================================================

import os
import csv
import uuid


def get_analytics_file():

    project_folder = os.path.dirname(
        os.path.abspath(__file__)
    )

    data_folder = os.path.join(
        project_folder,
        "data"
    )

    # Create the data folder if it does not exist yet.
    os.makedirs(
        data_folder,
        exist_ok=True
    )

    return os.path.join(
        data_folder,
        "analytics.csv"
    )


def save_game_session(
    game_name,
    start_time,
    end_time,
    duration
):

    analytics_file = get_analytics_file()

    file_exists = os.path.isfile(
        analytics_file
    )

    # Give each session its own ID for editing or deletion later.
    session_id = str(uuid.uuid4())

    with open(
        analytics_file,
        "a",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        if not file_exists:
            writer.writerow([
                "Session ID",
                "Game Name",
                "Start Time",
                "End Time",
                "Duration Seconds"
            ])

        writer.writerow([
            session_id,
            game_name,
            start_time,
            end_time,
            duration
        ])

    print(
        "Analytics session saved:",
        game_name
    )


def load_sessions():

    analytics_file = get_analytics_file()

    if not os.path.isfile(analytics_file):
        return []

    sessions = []

    try:
        with open(
            analytics_file,
            "r",
            newline="",
            encoding="utf-8"
        ) as file:

            reader = csv.DictReader(file)

            for row in reader:
                sessions.append(row)

    except Exception as error:
        print(
            "Could not read analytics:",
            error
        )

    return sessions


def delete_session(session_id):

    analytics_file = get_analytics_file()

    if not os.path.isfile(analytics_file):
        return

    sessions = load_sessions()

    # Keep every session except the one being deleted.
    remaining_sessions = []

    for session in sessions:

        if session.get("Session ID") != session_id:
            remaining_sessions.append(session)

    write_sessions(remaining_sessions)

    print(
        "Analytics session deleted:",
        session_id
    )


def clear_all_sessions():

    analytics_file = get_analytics_file()

    # Keep the CSV and its headings, but remove all session rows.
    with open(
        analytics_file,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "Session ID",
            "Game Name",
            "Start Time",
            "End Time",
            "Duration Seconds"
        ])

    print("All analytics sessions cleared.")


def write_sessions(sessions):

    analytics_file = get_analytics_file()

    # Rewrite the CSV after an individual session is removed.
    with open(
        analytics_file,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        field_names = [
            "Session ID",
            "Game Name",
            "Start Time",
            "End Time",
            "Duration Seconds"
        ]

        writer = csv.DictWriter(
            file,
            fieldnames=field_names
        )

        writer.writeheader()

        for session in sessions:

            writer.writerow({
                "Session ID": session.get(
                    "Session ID",
                    ""
                ),
                "Game Name": session.get(
                    "Game Name",
                    ""
                ),
                "Start Time": session.get(
                    "Start Time",
                    ""
                ),
                "End Time": session.get(
                    "End Time",
                    ""
                ),
                "Duration Seconds": session.get(
                    "Duration Seconds",
                    "0"
                )
            })