"""One-time presentation setup. These scores are fictional, not visitor results.

Run with the Hub closed. This script is not imported or run by the application.
"""
import uuid
from datetime import datetime, timezone, timedelta
from core.hub_config import get_games_directory
from SECTIONS.library.game_loader import game_folder
from SECTIONS.leaderboard.leaderboard import (
    LOCK, storage, saved_scores, atomic_json, read_json, load_config,
    validate_result, set_status, game_id,
)


def setup_samples():
    folder = game_folder(get_games_directory() / 'Boating Safety')
    root = storage()
    marker = root / 'boating-presentation-setup.json'
    if marker.exists():
        data = read_json(marker)
        if data.get('complete') is True:
            return 'Presentation scores were already set up. No scores were added or restored.'
        raise ValueError('Presentation setup marker needs developer review. Nothing was changed.')
    config = {'version': 1, 'enabled': True, 'metric': 'score', 'direction': 'higher'}
    config_path = folder / 'leaderboard.json'
    if config_path.exists():
        current = load_config(folder)
        if any(current.get(key) != config[key] for key in ('enabled', 'metric', 'direction')):
            raise ValueError('Existing leaderboard rules differ. Existing settings and scores were kept.')
    # Match the IDs of the earlier demo importer so existing sample rows are reused.
    points = [2480, 2310, 2195, 2050, 1990, 1875, 1760, 1690, 1580,
              1490, 1370, 1265, 1180, 1050, 920, 810, 700, 590]
    now = datetime.now(timezone.utc)
    samples = []
    for index, score in enumerate(points):
        session = 'demo-' + uuid.uuid5(uuid.NAMESPACE_URL, game_id(folder) + ':' + str(index)).hex
        context = {'session_id': session, 'game_id': game_id(folder), 'config': config}
        result = dict(version=1, completed=True, session_id=session, game_id=game_id(folder),
                      score=score, completion_time_seconds=round(64.5 + index * 3.71, 2))
        row = validate_result(result, context)
        row.update(sample=True, received_at=(now - timedelta(days=index if index < 14 else 45 + index)).isoformat())
        samples.append(row)
    with LOCK:
        existing = saved_scores()
        sample_ids = {row['session_id'] for row in samples}
        known = set()
        cleaned = []
        for row in existing:
            copy = dict(row)
            if row.get('session_id') in sample_ids and row.get('game_id') == game_id(folder):
                copy.pop('demo', None)
                copy['sample'] = True
            cleaned.append(copy)
            known.add(row.get('session_id'))
        added = [row for row in samples if row['session_id'] not in known]
        if not config_path.exists():
            atomic_json(config_path, config)
        atomic_json(root / 'scores.json', cleaned + added)
        set_status(folder, 'Live score submission has not been verified. Presentation entries do not connect this game executable to result reporting.')
        atomic_json(marker, {'complete': True, 'sample_data': True, 'game_id': game_id(folder),
                             'description': 'Fictional presentation results; not collected visitor data.'})
    return f'Prepared 18 presentation entries; {len(added)} were newly added. Existing real scores were kept.'


if __name__ == '__main__':
    try:
        print(setup_samples())
    except (OSError, ValueError, TypeError) as error:
        print('Could not set up presentation scores: ' + str(error))
        raise SystemExit(1)
