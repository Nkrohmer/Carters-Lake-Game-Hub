# 3. Make your game submit a leaderboard result

## The two JSON roles

**You supply `leaderboard.json` once** to describe ranking rules. **Your game code creates a separate result JSON after play.** A JSON file cannot extract scores on its own. The Hub cannot read a score hidden inside an old executable.

You do not manually create a result for each visitor. Once you implement the write, the game does that automatically. The configuration stays unchanged during play.

## Step 1 — choose the ranking rules

For highest points, copy [leaderboard.score.json](Examples/leaderboard.score.json) into the game folder and rename it `leaderboard.json`:

```json
{
  "version": 1,
  "enabled": true,
  "metric": "score",
  "direction": "higher"
}
```

For the fastest finish, use [leaderboard.time.json](Examples/leaderboard.time.json):

```json
{
  "version": 1,
  "enabled": true,
  "metric": "completion_time_seconds",
  "direction": "lower"
}
```

Higher/lower can be selected for either metric if your game's rules require it. One primary metric ranks each game. A result can contain both points and time, but the current Hub does not combine them into a custom formula or use the other metric as a tie-breaker. Decide your rules before collecting results; changing them later can change existing rankings.

If an old game cannot submit results, use [leaderboard.disabled.json](Examples/leaderboard.disabled.json). It will still play and record analytics. Missing configuration produces an optional yellow notice; it does not block launch.

## Step 2 — read the launch information

The game inherits these process environment variables:

| Variable | Use |
| --- | --- |
| `GAME_HUB_SESSION_ID` | Copy into the result's `session_id` |
| `GAME_HUB_GAME_ID` | Copy into the result's `game_id` |
| `GAME_HUB_RESULT_PATH` | Write the result to this exact full path |

Do not invent/hardcode these IDs or a filename such as `result.json` inside your game folder. Every launch has a fresh destination. Do not write scores into `game.json` or `leaderboard.json`.

The Hub already captured the player's three-letter tag and Child/Adult category. It attaches these from the session context after validating the result. Your game does not need to send a name or age. A returned player name is not used to override the Hub form.

## Step 3 — write the completed result before exit

```json
{
  "version": 1,
  "session_id": "VALUE_FROM_GAME_HUB_SESSION_ID",
  "game_id": "VALUE_FROM_GAME_HUB_GAME_ID",
  "completed": true,
  "score": 1250,
  "completion_time_seconds": 72.4
}
```

The example IDs are placeholders. The field matching `metric` is required for a completed run. Omit the other field if your game does not have it. Times are seconds, with decimals allowed. Do not put a time into `score` when the configuration expects `completion_time_seconds`, and do not send an unused time as zero.

Both metrics must be finite JSON numbers, not quoted strings, booleans, NaN or Infinity. Magnitude must not exceed 10^12; completion time must be greater than zero. Maximum result size is 256 KiB. The game must measure its own completion time according to documented start/finish and pause rules. Hub analytics measures the external process lifetime and is not a substitute.

For an unfinished/canceled run, write version, matching IDs and `completed:false`. No metric fields are needed and no leaderboard row is added. If no result is written, the Hub shows a yellow integration warning after exit; that might mean unsupported integration or an early quit.

## Step 4 — write safely

1. Write a new temporary file in the destination's folder.
2. Flush and close it.
3. Atomically rename/replace it to `GAME_HUB_RESULT_PATH`.
4. Only then exit the process launched by the Hub.

This prevents the Hub from reading half a JSON object. A launcher/bootstrap program must wait for the actual game instead of exiting immediately. Only one final result is read per launch: for multiple rounds, choose the final/best completed run according to your game's documented rules.

## Python example

Copy [write_hub_result.py](Examples/write_hub_result.py) into a future Python game and call its helper at your finish/cancel point:

```python
from write_hub_result import submit_result

# A points game:
submit_result(score=1250)

# OR a timed game:
submit_result(completion_time_seconds=72.4)

# OR an unfinished run:
submit_result(completed=False)
```

These are alternatives, not three calls for the same round. Outside a Hub launch, the helper returns False without writing a file. In Unity/C#, Godot or another engine, implement the same environment lookup, JSON fields and atomic-write sequence using that engine's supported APIs. The examples do not require a specific game engine or additional Hub arguments.

## Step 5 — verify end to end

Run your game through the Hub. Complete a run with a known score/time. Close normally. Reopen Details and check the result, player tag and ranking. Verify the same session ID exists in local analytics and the score record, using only test data. Try a lower/faster result, higher score, early quit and malformed result. An invalid submission must not stop games from launching or contaminate rankings.

Ties use received time and session ID. Each game folder has its own identity. Editing the display name does not reset its leaderboard; renaming the folder creates a different identity. Folder names must be coordinated across library replacements.

## What you should not supply

Do not ship a real `scores.json`, visitor analytics CSV or a password. `leaderboard_demo.json` and one-time sample scripts were presentation aids; they are not required for live integration. The public board highlights the top ten and scrolls all results. The Ranger manager handles deletion with scope/date confirmation; games should not modify its storage themselves.

This is an offline local result protocol, not tamper-proof online competition or a user-account system.
