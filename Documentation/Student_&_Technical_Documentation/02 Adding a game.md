# 2. Adding a game

## Package the complete build

Create one folder directly inside the configured games directory. By default that is `Games`, beside `Hub`. A Ranger can choose a different directory, so do not hardcode a developer's Desktop path.

```text
Games/LakeChallenge/
  game.json
  leaderboard.json       # optional
  LakeChallenge.exe
  LakeChallenge_Data/    # if your engine supplies it
  required DLLs/files
  thumbnail.png
  details.gif
```

The Hub runs the EXE with this folder as its working directory. Keep all engine-generated supporting files in place. A build must run locally without downloading missing content for the kiosk to work offline.

## Describe the game

Copy [game.example.json](Examples/game.example.json) as `game.json` and replace its values with actual filenames. JSON needs double quotes, correct commas and no trailing comma.

| Field | What to supply |
| --- | --- |
| `name` | Nonempty visitor-facing title |
| `description` | Short, clear text; the Ranger editor allows up to 4,000 characters |
| `executable` | Relative path to the real executable |
| `thumbnail` | Relative path to a PNG/JPG or another supported image |
| `details_image` | Optional details picture/GIF; omission uses the thumbnail |
| `hidden` | Boolean `false` to show a valid installed game, `true` to hide |
| `order` | Optional nonnegative integer; Rangers can arrange games visually |
| `needsExitOverlay` | Optional boolean for the Hub's delayed Windows exit overlay |

Use relative paths inside your folder. Do not use absolute paths or `..`. Do not rename some unrelated file to `.exe` to make a missing-build warning disappear. A missing EXE is a real blocker.

Missing artwork does not necessarily stop play, but it needs a yellow warning. Unsafe paths or invalid core metadata can prevent loading. The full health checker explains the issue and routes the Ranger to the right editor/folder.

## Artwork

Use readable landscape thumbnails with the important subject centered. Details images may be still images or GIFs. Ranger replacement controls accept PNG, JPG, JPEG, GIF and BMP, validate the image and limit it to 50 MB. They save a uniquely named copy in the game folder and retain the original. Put team-approved default images in `Hub/Default Images`; no automatic image creation is implied.

## See your game

Open Ranger Settings and Refresh Games. Review Library Health, then open the game from Home. Test title, image, centered description, Play, real game exit and Hub return. Games hidden in settings or missing an executable do not appear as ordinary public cards. The Broken Test Game is intentionally a health-warning example.

## Keep it in source control correctly

Game builds are normally shared through approved team storage, not this repository. Commit the manifest, images and optional `leaderboard.json`. The updated `.gitignore` permits that configuration. Do not commit generated result files, runtime score history or real session analytics. Verify the actual staged files before pushing.
