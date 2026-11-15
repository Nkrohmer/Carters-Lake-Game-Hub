"""Assign a mix of fictional three-letter names to existing presentation scores.

Run manually with the Hub closed. Never creates scores or changes visitor results.
"""
from SECTIONS.leaderboard.leaderboard import LOCK, storage, saved_scores, atomic_json


def name_samples():
    names = ['ACE', 'KAY', 'MAX', 'SAM', 'FIN', 'ZOE', 'RYN', 'LIA', 'JAY', 'SKY', 'LEO', 'BOB']
    with LOCK:
        rows = saved_scores()
        samples = [row for row in rows if row.get('game_id') == 'Boating Safety'
                   and (row.get('sample') is True or row.get('demo') is True)]
        samples.sort(key=lambda row: str(row.get('session_id', '')))
        if not samples:
            return 'No Boating sample records found. No scores were created or changed.'
        changed = 0
        for index, row in enumerate(samples):
            if index % 3 != 2 and not row.get('player_code'):
                row['player_code'] = names[index % len(names)]
                row['sample_name'] = True
                changed += 1
        if changed:
            atomic_json(storage() / 'scores.json', rows)
        unnamed = sum(not row.get('player_code') for row in samples)
        return (f'Added {changed} temporary sample names. {unnamed} sample records remain unnamed. '
                'Scores, dates, categories and real visitor names were kept.')


if __name__ == '__main__':
    try:
        print(name_samples())
    except (OSError, ValueError, TypeError) as error:
        print('Could not name sample records: ' + str(error))
        raise SystemExit(1)
