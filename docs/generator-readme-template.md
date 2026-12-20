# <Generator name> (v<version>)

One or two sentences: what it makes, in plain words.

## What it makes
Shape, typical sizes, what it is for. What is deliberately **not** covered.

## Parts and print box
How many parts it has, how they are laid out or selected, which print box (`build_volume`) it uses by default and why,
and the largest object that can be made.

## Parameters
| Parameter | Range | Meaning |
|---|---|---|
| `name_mm` | 10 to 90 | What it controls, in the units shown; what else it limits |

Group the parameters (shape, structure, effects, print options). Say which ones only apply to some choices (`show_when`).
Say which combinations are refused and with what message.

## How it is built
The geometry in a few lines: the formula or the steps, what is a closed shell, how the wall or clearance is made.
Anything a person changing the code must not break (for example "the inner surface is offset square to the wall").

## Presets (`presets.json`)
The list, one line on what each is for. State whether each has been test-printed.

## Print tips
Nozzle, layer height, walls, supports, material, orientation, what usually goes wrong.

## Tests
What the tests cover and which hand-calculated values they check.

## Status and ideas
What is done, what is known to be rough, and ideas that were not built (so they are not lost).
