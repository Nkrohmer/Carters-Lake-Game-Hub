# 4. Testing and troubleshooting

Use a separate test copy and fictional player tags. Never experiment on the sponsor's real runtime data.

## Minimum acceptance checks

| Check | Expected result |
| --- | --- |
| Start → Home | Ripple stays centered; transition completes; taps still work |
| Open a game → Back | Expand/fade in and shrink/fade out; no swipe |
| Bubble content | Title and Play remain inside; image/text stay still |
| Player form | Exactly three letters; Child/Adult required; no fabricated exact age |
| Completed points run | Matching tag and actual score appear in the correct game's board |
| Completed timed run | Actual completion seconds rank in configured direction |
| Two sessions with different tags | Names stay with their own results, even as the watcher finishes |
| Same tag used twice | Separate session IDs; no assumed permanent account |
| Canceled result | Analytics session can exist, but no completed leaderboard row |
| Missing/invalid result | Yellow notice; existing scores and normal launch remain available |
| Missing EXE | Red health issue and no normal launch card |
| Missing picture | Yellow issue with repair link; valid game may still play |
| Quick health game selection | Full health opens with that game selected |
| Score deletion | Counts/scope visible before confirmation; Cancel keeps records |
| All games vs one game | Global deletion only appears in All games; single-game delete only in a selected game |
| Time-frame deletion | Check rolling 7/30 days and inclusive custom dates; another game's data stays untouched in a game scope |
| Named/unnamed sample scores | Some show a three-letter tag and others `---`; no real rows changed |
| Analytics | Shared session ID, Player Type and Player Code stored; category counts match the selected rows |
| Reports | On-screen overview works without a PDF; PDF previews and saves once with a dated name |
| Native dialogs | Browse/Save Location/artwork selection open native Windows dialogs |
| Offline/long run | No required network calls; many returns/scrolls do not accumulate animation timers |

## Common failures

**`ModuleNotFoundError: kivy`** — VS Code may be running a different Python. Select the project's `.venv` interpreter and install the documented requirements into it.

**PowerShell says `from` is unsupported** — Python source was pasted into the terminal. Paste code into the correct file's editor tab, save, and use the launch command in the terminal.

**Cannot import `SettingsScreen`, `GameDetailsScreen` or `KioskControlsPopup`** — confirm that each matching filename contains its named class. Do not paste Welcome code into the Details file. Save before restarting and include the final traceback line when reporting an issue.

**Card absent** — check the configured directory, `hidden`, manifest validity, executable existence and Library Health. Refresh Games after copying has finished.

**Leaderboard unavailable** — configuration alone is not result integration. Check `leaderboard.json`, then verify the game reads the environment and writes to the supplied destination before its monitored process exits. A result in the game folder at some hardcoded path is not automatically imported.

**Time result rejected** — use `completion_time_seconds`, a positive JSON number in seconds. Do not send a quoted time, `00:01:12`, or a zero placeholder. Match the configured metric and the launch IDs.

**Wrong/blank player** — current results use the Hub form's tag. Old/sample rows without a tag show `---`. Do not attribute those to whichever visitor happens to open Details later.

**Sample file added but nothing happens** — presentation setup scripts only run manually. They are not production features. Do not reintroduce a loading control for the Ranger; use a one-time setup in a test copy if needed.

**Date deletion finds nothing** — it uses score receipt timestamps, not process start times. Last month means 30 rolling days. Custom entries need `YYYY-MM-DD`, with start before/equal to end. Unknown dates are excluded from time-based removal.

**Preview fails** — check ReportLab, pypdfium2, Pillow and graphics support. The UI should display the rendering/save failure. Do not claim a file was saved unless the success message appears.

## Report a useful bug

Record the screen, action, expected result, actual result, final traceback and file versions. Use synthetic data. Avoid screenshots showing Ranger passwords, real visitor rows or private file contents. Tell the next developer what you actually tested; syntax checks are not real-game or touchscreen tests.
