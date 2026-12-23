# Cave-Console-Game

[![Play in your browser](https://img.shields.io/badge/Play-in%20your%20browser-2ea44f)](https://danielstephenson.dev/play/cave-console-game)

A short console text adventure, written to try out text adventure creation and saving/loading.

## Requirements

Python 3, standard library only. (It was written for Python 2 and ported to Python 3 when it was put in the browser.)

## How to Run

```bash
python3 maincode.py
```

The game may be started from any working directory; the save path is resolved relative to `maincode.py` itself.

## How to Play

Answers are typed at the `>` prompt; case and surrounding spaces do not matter (`yes`, `YES` and ` Yes ` are the same answer).

- `YES` or `NO` — whether a save file exists, whether to enter the cave, and whether to open the chest
- `DOWN` or `LEAVE` — at the hole in the chest
- `SAVE` — at any decision after the opening question, to save progress and quit

Any other answer ends the game with `That wasn't an option!`. A save made earlier is kept, so answering `YES` to the opening question next time resumes from it.

Ending input (Ctrl-D, or Ctrl-Z then Enter on Windows) or pressing Ctrl-C quits the game without saving. So does input Python can't decode as text; depending on the terminal's locale, the same bytes may instead be read as an unlisted answer. Started with its input or output closed (for example `python3 maincode.py <&-` in a shell), the game quits straight away, because there's no way to answer.

## Saving

Progress is written to `savefile.txt` beside `maincode.py` — the copy tracked in this repository. Typing `SAVE` records the name of the decision the player stopped at, and answering `YES` to the opening question resumes from it. Answering `YES` when that file is empty or absent is not an error; the game reports that no save was found and starts from the beginning. Answering `NO` starts a new game and clears the save file straight away, without a warning, so an existing save is lost even if the new game is quit before typing `SAVE`. Whitespace around the saved decision name is ignored; any other contents, or a save file that can't be opened or isn't text, are reported as an unreadable save file, and answering `NO` next time starts a new game. That clears a save file with other contents or one that isn't text; a save file that can't be opened is cleared only if it can still be written, and is otherwise left in place while the new game warns that saving won't work. If the save file can't be written (for example, the game is in a read-only directory), a new game still starts with a warning that saving won't work, and typing `SAVE` reports that the game couldn't be saved instead of crashing. Because the file is tracked, playing the game leaves a modification in the working tree; `git checkout -- savefile.txt` discards it.

## Tests

The tests in `tests/` play the game with scripted answers and check every ending, saving and loading. They use only the standard library and save to a temporary file, so `savefile.txt` is left untouched:

```bash
python3 -m unittest discover -s tests -t .
```

## Play in your browser
The same game runs in a browser tab under [tak](https://github.com/Stephenson-Software/tak)'s console runtime (Python via Pyodide): https://cave.play.danielstephenson.dev, listed with the rest at [danielstephenson.dev/play](https://danielstephenson.dev/play). On arcade, the game also tells the page how far a player got, which arcade counts without saying who: `entered-cave`, `opened-chest` and `escaped`. To build and serve it locally (needs `tak` installed):
```
python3 web/build_zip.py
python3 -c "from tak.web.serve import main; main(root='.', title='Cave')"
```
Pushes to `master` deploy it to [arcade](https://github.com/Stephenson-Software/arcade) (`.github/workflows/browser.yml`).

## License

Licensed under the Stephenson Software Non-Commercial License (Stephenson-NC). See [LICENSE](LICENSE).
