"""Optional, offline game results. Contains no visitor names or analytics data."""

import json
import math
import os
import threading
import uuid
from datetime import datetime, timezone, timedelta, time
from pathlib import Path

HUB_DIR = Path(__file__).resolve().parent
DATA_DIR = HUB_DIR / 'data' / 'leaderboards'
LOCK = threading.RLock()
MAX_FILE_BYTES = 256 * 1024


def read_json(path, max_bytes=MAX_FILE_BYTES):
    path = Path(path)
    if path.is_symlink() or path.stat().st_size > max_bytes:
        raise ValueError('Result or configuration file is linked or too large.')
    with path.open(encoding='utf-8') as stream:
        return json.load(stream)


def atomic_json(path, data):
    """Replace only hub-owned JSON files, never game artwork or manifests."""
    path = Path(path)
    if path.is_symlink():
        raise ValueError('Cannot write through a linked file.')
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with temporary.open('x', encoding='utf-8') as stream:
            json.dump(data, stream, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def storage():
    """Keep result storage inside Hub, including when folders contain links."""
    root = DATA_DIR
    if not root.resolve().is_relative_to(HUB_DIR.resolve()):
        raise ValueError('Leaderboard storage points outside Hub.')
    root.mkdir(parents=True, exist_ok=True)
    return root


def game_id(folder):
    # Folder names remain stable when the displayed game name changes.
    return Path(folder).resolve().name


def load_config(folder):
    folder = Path(folder).resolve()
    path = folder / 'leaderboard.json'
    if path.is_symlink() or path.resolve().parent != folder:
        raise ValueError('Leaderboard configuration must stay in the game folder.')
    config = read_json(path)
    if not isinstance(config, dict) or type(config.get('enabled')) is not bool:
        raise ValueError('leaderboard.json needs enabled: true or false.')
    if not config['enabled']:
        return config
    if type(config.get('version')) is not int or config['version'] != 1:
        raise ValueError('Leaderboard version must be 1.')
    if config.get('metric') not in ('score', 'completion_time_seconds'):
        raise ValueError('Metric must be score or completion_time_seconds.')
    if config.get('direction') not in ('higher', 'lower'):
        raise ValueError('Direction must be higher or lower.')
    return config


def set_status(folder, message):
    """Record an integration warning for Ranger Settings, without personal data."""
    with LOCK:
        root = storage()
        path = root / 'status.json'
        statuses = read_json(path) if path.exists() else {}
        if not isinstance(statuses, dict):
            raise ValueError('Leaderboard status file is invalid.')
        statuses[game_id(folder)] = message
        atomic_json(path, statuses)


def health_issues(folder):
    """Optional features always produce warnings, never block game loading."""
    try:
        config = load_config(folder)
    except FileNotFoundError:
        return ['Leaderboard: optional leaderboard.json is missing. Scores and finish times are not connected.']
    except (OSError, ValueError, TypeError) as error:
        return ['Leaderboard: setup needs attention. ' + str(error)]
    if not config['enabled']:
        return []
    try:
        if not DATA_DIR.resolve().is_relative_to(HUB_DIR.resolve()):
            raise ValueError('Leaderboard storage points outside Hub.')
        path = DATA_DIR / 'status.json'
        if not path.exists():
            return ['Leaderboard: awaiting the first game result. No score or completion time has been received yet.']
        statuses = read_json(path)
        message = statuses.get(game_id(folder))
        if message is None:
            return ['Leaderboard: awaiting the first game result. No score or completion time has been received yet.']
        return ['Leaderboard: ' + message] if message else []
    except (OSError, ValueError, TypeError, AttributeError):
        return ['Leaderboard: saved integration status could not be read. Ask the developer to check Hub/data/leaderboards.']


def prepare_session(folder, player_code="", player_type="", session_id=None):
    """Return a fresh result path; never reuse a prior session's score file."""
    try:
        config = load_config(folder)
        if not config['enabled']:
            return None
        session = session_id or uuid.uuid4().hex
        root = storage()
        return {
            'folder': str(Path(folder).resolve()),
            'game_id': game_id(folder),
            'session_id': session,
            'result_path': str(root / (session + '.result.json')),
            'config': config,
            'player_code': player_code,
            'player_type': player_type,
        }
    except FileNotFoundError:
        return None
    except (OSError, ValueError, TypeError) as error:
        # Optional integration must not stop the underlying game from starting.
        try:
            set_status(folder, 'Result collection unavailable: ' + str(error))
        except (OSError, ValueError, TypeError):
            pass
        return None


def session_environment(context):
    env = os.environ.copy()
    # Do not accidentally reuse a parent launcher's stale integration values.
    for key in ('GAME_HUB_SESSION_ID', 'GAME_HUB_GAME_ID', 'GAME_HUB_RESULT_PATH'):
        env.pop(key, None)
    if context:
        env.update({
            'GAME_HUB_SESSION_ID': context['session_id'],
            'GAME_HUB_GAME_ID': context['game_id'],
            'GAME_HUB_RESULT_PATH': context['result_path'],
        })
    return env


def valid_number(value, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError('Score and completion time must be JSON numbers.')
    if abs(value) > 10**12 or not math.isfinite(value):
        raise ValueError('Score or completion time is outside the supported range.')
    if positive and value <= 0:
        raise ValueError('Completion time must be greater than zero seconds.')
    return value


def validate_result(data, context):
    if not isinstance(data, dict):
        raise ValueError('Game result must be a JSON object.')
    if type(data.get('version')) is not int or data['version'] != 1:
        raise ValueError('Game result version must be 1.')
    if data.get('session_id') != context['session_id'] or data.get('game_id') != context['game_id']:
        raise ValueError('Game result belongs to a different game or play session.')
    if type(data.get('completed')) is not bool:
        raise ValueError('Game result needs completed: true or false.')
    if not data['completed']:
        return None
    metric = context['config']['metric']
    if data.get(metric) is None:
        raise ValueError('Game result is missing ' + metric + '.')
    clean = {
        'session_id': context['session_id'],
        'game_id': context['game_id'],
        'received_at': datetime.now(timezone.utc).isoformat(),
    }
    # The Hub supplies the player tag from its own form. Ignore any name a game returns.
    code = str(context.get('player_code') or '').strip().upper()
    category = str(context.get('player_type') or '').strip().lower()
    if len(code) == 3 and code.isascii() and code.isalpha():
        clean['player_code'] = code
    if category in ('child', 'adult'):
        clean['player_type'] = category
    for key in ('score', 'completion_time_seconds'):
        if data.get(key) is not None:
            clean[key] = valid_number(data[key], positive=key == 'completion_time_seconds')
    return clean


def collect_result(context):
    if context is None:
        return
    try:
        path = Path(context['result_path'])
        root = storage()
        if path.parent != root or path.name != context['session_id'] + '.result.json':
            raise ValueError('Unexpected result file location.')
        if not path.exists():
            raise ValueError('No result file was received after the game closed. The game may not support results yet, or it was closed before finishing.')
        clean = validate_result(read_json(path), context)
        if clean is not None:
            with LOCK:
                history = root / 'scores.json'
                rows = read_json(history, 16 * 1024 * 1024) if history.exists() else []
                if not isinstance(rows, list):
                    raise ValueError('Saved leaderboard data is invalid.')
                if not any(row.get('session_id') == clean['session_id'] for row in rows):
                    rows.append(clean)
                    atomic_json(history, rows)
        set_status(context['folder'], '')
        # Only delete the one result file owned by this session after success.
        path.unlink()
    except (OSError, ValueError, TypeError, AttributeError) as error:
        try:
            set_status(context['folder'], str(error))
        except (OSError, ValueError, TypeError):
            pass


def rankings(folder, limit=10):
    config = load_config(folder)
    if not config['enabled']:
        return config, []
    path = storage() / 'scores.json'
    rows = read_json(path, 16 * 1024 * 1024) if path.exists() else []
    if not isinstance(rows, list):
        raise ValueError('Saved leaderboard data is invalid.')
    metric = config['metric']
    selected = []
    for row in rows:
        if isinstance(row, dict) and row.get('game_id') == game_id(folder) and metric in row:
            valid_number(row[metric], positive=metric == 'completion_time_seconds')
            selected.append(row)
    selected.sort(key=lambda row: (
        -row[metric] if config['direction'] == 'higher' else row[metric],
        row.get('received_at', ''), row.get('session_id', ''),
    ))
    return config, selected if limit is None else selected[:limit]


def saved_scores():
    """Read all records for Ranger review, even for disabled or removed games."""
    path = storage() / 'scores.json'
    rows = read_json(path, 16 * 1024 * 1024) if path.exists() else []
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError('Saved leaderboard data is invalid. Nothing was changed.')
    return rows


def deletion_window(period, start_date='', end_date='', now=None, local_tz=None):
    """Return UTC bounds; custom dates include both local calendar days."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    if period == 'week':
        return now - timedelta(days=7), now
    if period == 'month':
        return now - timedelta(days=30), now
    if period != 'custom':
        raise ValueError('Choose last week, last month, or custom dates.')
    try:
        start = datetime.strptime(start_date.strip(), '%Y-%m-%d').date()
        end = datetime.strptime(end_date.strip(), '%Y-%m-%d').date()
    except (ValueError, AttributeError):
        raise ValueError('Enter both dates as YYYY-MM-DD, for example 2026-10-01.') from None
    if start > end:
        raise ValueError('The start date must be on or before the end date.')
    first = datetime.combine(start, time.min)
    try:
        after_last = datetime.combine(end + timedelta(days=1), time.min)
    except OverflowError:
        raise ValueError('Choose an end date within the supported calendar range.') from None
    # A naive local datetime uses the kiosk OS timezone, including that day's DST.
    if local_tz is not None:
        first = first.replace(tzinfo=local_tz)
        after_last = after_last.replace(tzinfo=local_tz)
    first = first.astimezone(timezone.utc)
    last = after_last.astimezone(timezone.utc) - timedelta(microseconds=1)
    if first > now:
        raise ValueError('The selected time frame starts in the future.')
    return first, min(last, now)


def scores_to_delete(selected_game=None, recent=False, now=None, since=None, until=None):
    """Return a confirmation snapshot; keep the former 30-day API compatible."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    if (since is None) != (until is None):
        raise ValueError('Both time bounds are required.')
    if recent and since is None:
        since, until = deletion_window('month', now=now)
    if since is not None:
        if since.tzinfo is None or until.tzinfo is None:
            raise ValueError('Time bounds must include a timezone.')
        if since > until:
            raise ValueError('The start must not be after the end.')
    selected = []
    for row in saved_scores():
        if selected_game is not None and row.get('game_id') != selected_game:
            continue
        if since is not None:
            try:
                received = datetime.fromisoformat(row['received_at'])
                if received.tzinfo is None:
                    received = received.replace(tzinfo=timezone.utc)
                if not since <= received <= min(until, now):
                    continue
            except (ValueError, TypeError, KeyError):
                continue
        if isinstance(row.get('session_id'), str) and row['session_id']:
            selected.append(row)
    return selected


def delete_score_ids(session_ids):
    """Delete only IDs shown in the confirmation, not newly arriving results."""
    identifiers = set(session_ids)
    if not identifiers or any(not isinstance(value, str) or not value for value in identifiers):
        return 0
    with LOCK:
        rows = saved_scores()
        retained = [row for row in rows if row.get('session_id') not in identifiers]
        removed = len(rows) - len(retained)
        if removed:
            atomic_json(storage() / 'scores.json', retained)
        return removed


def load_demo_scores(folder):
    """Import clearly tagged fictional data after a Ranger confirms the action."""
    from game_loader import game_folder
    folder = game_folder(folder)
    data = read_json(folder / 'leaderboard_demo.json')
    if not isinstance(data, dict) or data.get('demo') is not True or data.get('version') != 1:
        raise ValueError('This file is not a version 1 demonstration dataset.')
    if data.get('game_id') != game_id(folder) or not isinstance(data.get('scores'), list):
        raise ValueError('Demo data does not match this game folder.')
    config = {'version': 1, 'enabled': True, 'metric': data.get('metric'), 'direction': data.get('direction')}
    if config['metric'] not in ('score', 'completion_time_seconds') or config['direction'] not in ('higher', 'lower'):
        raise ValueError('Demo ranking rules are invalid.')
    config_path = folder / 'leaderboard.json'
    if config_path.exists():
        existing = load_config(folder)
        if any(existing.get(key) != config[key] for key in ('enabled', 'metric', 'direction')):
            raise ValueError('Demo rules differ from the existing leaderboard setup. Existing settings were kept.')
    cleaned = []
    for index, item in enumerate(data['scores']):
        if not isinstance(item, dict):
            raise ValueError('Invalid demo score record.')
        session = 'demo-' + uuid.uuid5(uuid.NAMESPACE_URL, game_id(folder) + ':' + str(index)).hex
        result = dict(item, version=1, completed=True, session_id=session, game_id=game_id(folder))
        clean = validate_result(result, {'config': config, 'session_id': session, 'game_id': game_id(folder)})
        received = datetime.fromisoformat(str(item.get('received_at', '')))
        if received.tzinfo is None:
            received = received.replace(tzinfo=timezone.utc)
        clean.update(demo=True, received_at=received.isoformat())
        cleaned.append(clean)
    with LOCK:
        rows = saved_scores()
        existing_ids = {row.get('session_id') for row in rows}
        added = [row for row in cleaned if row['session_id'] not in existing_ids]
        if not config_path.exists():
            atomic_json(config_path, config)
        if added:
            atomic_json(storage() / 'scores.json', rows + added)
        set_status(folder, 'Fictional demo scores are loaded. A live game result has not been verified by this demo.')
        return len(added)
