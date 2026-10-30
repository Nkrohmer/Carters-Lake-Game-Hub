"""Game-side example: call once at finish/cancel, before the game process exits."""
import json
import os
import math
import uuid
from pathlib import Path


def submit_result(score=None, completion_time_seconds=None, completed=True):
    destination = os.environ.get('GAME_HUB_RESULT_PATH')
    session = os.environ.get('GAME_HUB_SESSION_ID')
    game = os.environ.get('GAME_HUB_GAME_ID')
    if not all((destination, session, game)):
        return False  # Running directly rather than through an integrated Hub launch.
    if type(completed) is not bool:
        raise ValueError('completed must be True or False.')
    result = dict(version=1, session_id=session, game_id=game, completed=completed)
    if completed:
        if score is None and completion_time_seconds is None:
            raise ValueError('A completed run needs a score or completion time.')
        for key, value in (('score', score), ('completion_time_seconds', completion_time_seconds)):
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError('Result metrics must be numbers.')
            if abs(value) > 10**12 or not math.isfinite(value):
                raise ValueError('Result metric is outside the supported range.')
            if key == 'completion_time_seconds' and value <= 0:
                raise ValueError('Completion time must be positive seconds.')
            result[key] = value
    path = Path(destination)
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with temporary.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()
    return True
