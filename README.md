# Secret Santa steal game

A party game for a gift exchange where gifts can be stolen. Everyone plays on their phone, a big screen shows the
gifts and plays a takeover animation when someone tries to steal, and the host runs the duels from an admin page.
Made for about 20 people and an hour of play.

It runs on one laptop on the same Wi-Fi as the phones. Python 3.11 or newer, no packages to install.

## Start a game

```sh
python3 server.py
```

The terminal prints four lines:

```
Phones:      http://192.168.1.20:8080/play
Big screen:  http://192.168.1.20:8080/screen
Host:        http://192.168.1.20:8080/host#<key>
Host key:    <key>
```

1. Open **Big screen** on the TV or projector. Click once to turn the sound on, and press F for fullscreen.
2. Open **Host** on your own phone or laptop. Keep the key to yourself: it is the admin page.
3. Players scan the QR code on the big screen, type a name and take a selfie.
4. When everyone is in, press **Start** on the admin page.

For a clean game, `./fresh-start.sh` moves the previous game to a `backup-<date>-data/` folder and starts an empty
one. Nothing is deleted.

Settings, all optional, as environment variables:

| Variable | What it does | Default |
|---|---|---|
| `SANTA_PORT` | The port to serve on | `8080` |
| `SANTA_HOST_KEY` | The admin key | random each start |
| `SANTA_PUBLIC_URL` | The address phones use, if the guessed Wi-Fi address is wrong | `http://<wifi address>:<port>` |
| `SANTA_DATA` | Where the game and the photos are saved | `data/` |

## How the game goes

1. **Turns.** The turn order is shuffled when the game starts. The big screen shows who is on stage and who is next.
   On your turn you take a wrapped gift, unwrap it and photograph it with your phone. The photo is the gift from then on.
2. **Steals.** Everyone has one steal attempt for the whole game. You can use it at any time, on any gift someone
   holds, also after the last gift is unwrapped and during last call. The attempt is spent when the steal starts,
   win or lose. One steal runs at a time, and turns wait until it is over.
3. **Duels.** The defender picks the duel and tells the host, who enters it:
   - **Maths, trivia, 50/50:** best of three questions, played out loud. The host sees the answer and taps who took
     each round.
   - **Guesstimate:** best of three. The host types in both guesses, the big screen counts up from zero to the
     answer past both guesses, and the closest guess takes the round.
   - **Stage:** both players perform the same task (dance-off, song, catwalk or an animal). The room raises hands
     and the host enters the winner.

   Ties always go to the defender: equally close guesses, and a duel that ends level.
4. **A won steal** swaps the two gifts. If the stealer had no gift yet, the defender takes the stealer's place in line.
5. **The end.** After the last gift, the host gives a last call for steals, then ends the game. The big screen shows
   who goes home with what.

Nothing that decides a duel happens on a phone, so a locked phone or a slow connection cannot cost anyone a gift.

## When something goes wrong

- **A phone was closed or locked:** open the page again. The phone remembers who it is.
- **A new phone, or a private tab:** on the admin page, tap the player and show their rejoin QR code.
- **A mistake:** every change is saved as its own file in `data/states/`. The admin page lists them, and
  **Back to here** returns the game to any earlier point.
- **The laptop restarts:** start the server again. The game goes on from the last change.

The admin page can also rename players, add a player without a phone, move or delete gifts, give back a steal
attempt, cancel a duel or declare its winner by hand.

## Change the questions

The questions are plain JSON files in `game/banks/`. Only the admin page can see them.

| File | What it holds |
|---|---|
| `trivia.json` | `{"id", "question", "answer"}` |
| `guesstimates.json` | `{"id", "question", "unit", "answer"}`, the answer a number |
| `fifty_fifty.json` | `{"id", "wins", "opposite"}`, a trait and its opposite; one of the two is drawn |
| `tasks.json` | the stage tasks and the animals |

Every id must be unique within its file. A question is not asked again until its whole file has been used.

The guesstimate answers and most trivia answers were written from memory. Check the ones you use before the party.

## Tests

```sh
uv run pytest
```

## Notes

- The fonts come from Google Fonts. Without internet the pages fall back to system fonts and still work.
- Photos and selfies stay on the laptop, in `data/photos/`. They are not in this repository and never leave the
  local network.

## Licence

MIT. See `LICENSE`.
