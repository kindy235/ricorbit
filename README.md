# Ricorbit

A first-person shooter on a moon so small that your bullets orbit it. Fire
straight ahead, and six seconds later the shot arrives behind you.

**Download it for Windows or Linux [on itch.io](https://kindy235.itch.io/ricorbit) or [here on
GitHub](https://github.com/kindy235/ricorbit/releases/latest)**. It is free.

![A rival up close in a deathmatch, with rounds lying under beams of light](docs/pictures/deathmatch.jpg)

| | | |
|---|---|---|
| ![A walker breaks apart behind its shield](docs/pictures/walker.jpg) | ![A scythe's violet round goes by at the knee](docs/pictures/scythe.jpg) | ![A monolith that turns rounds, and one on its way](docs/pictures/monolith.jpg) |

You have twelve rounds and there are no others. A miss is still out there, going
round, or lies where it fell under a beam of light. Play it against waves of machines,
or in a deathmatch against five rivals. Made in the
editor of Orbitus, a game engine, with its rules in AngelScript and no C++ of its own.

**It is free, and it was made by AI**, using Orbitus's automation API: programs an AI wrote
drive the running editor to build the moon and the screens, and play the game to test it.
The scripts, models, textures, sounds and words are an AI's too. It is a game by Aboubacar BAH.

[docs/DESIGN.md](docs/DESIGN.md) is the design, and what exists so far: waves of
five kinds of machine and a deathmatch against bots, on one moon with craters,
monoliths, a day and a night.

## Playing

It runs on 64-bit Windows 10 and 11, and on Linux with glibc 2.39 or newer, which is
Ubuntu 24.04's. Either needs a graphics driver with Vulkan, and Linux needs SDL 2 from
its own packages (`libsdl2-2.0-0` on Ubuntu). Nothing is installed: unpack it and start
`Ricorbit`.

Windows may say that it protected your PC, since the game is not signed: choose *More info*,
then *Run anyway*. On Linux it has only been tried without a graphics card, so please
[say](https://github.com/kindy235/ricorbit/issues) how it runs on yours.

| Input | What it does |
|---|---|
| W A S D | Walk, at any time all the way round |
| Mouse | Look |
| Left button | Fire |
| Right button, or E | Catch a round that is about to hit you, facing it: it is yours |
| Space | Jump. A round in orbit passes under |
| Ctrl, or C | Crouch. A round in orbit passes over |
| Escape | Stop, for the settings, to begin again or to leave |

A gamepad works too: sticks, right trigger to fire, left trigger to catch, A to
jump, B to crouch, Start to stop. In a menu it is the D-pad or the left stick, A to
choose and B to go back, and on the keyboard the arrows, Enter and Escape.

The game says all this itself, under *Controls* on its title and its pause, and calls a key
what is printed on yours: W A S D is Z Q S D on a French keyboard. A corner of the screen
names what you have not done yet, until you have.

The settings are how loud it is, how fast you look, how much you see at once,
whether up is down, and whether the view and the gamepad shake. They are kept, and
so is your best run.

- An arrowhead round the crosshair is a round about to arrive: at the top it
  comes from ahead, at the bottom from behind. Gold is yours, red is theirs.
- Walk over a round on the ground to have it back.
- With headphones on, a round tells you which side it is on. One behind you
  sounds dull, one ahead clear, and its voice climbs when it is about to arrive.
- Machines whine before they fire. Their rounds go round too, and hit anyone.
- A walker's shield stops what comes at its face. Turn your back on it, and fire.
- Ticks run under what is in orbit. Aim low, and step out of the leap, or catch it.
- A scythe's rounds are violet and come at the knee: jump them. Their arrowhead has
  a bar under it.
- A magpie runs off with rounds that lie about, and the light goes with them. Run it
  down and catch it, and they are yours again.

- Down in a crater, what orbits passes over you, and machines have to come near to
  hit you. Nothing you fire level gets out, and what falls in rolls to the bottom.
- A monolith turns a round, as a mirror does light. Every way round this moon comes
  back to where it set off, so the round is at the stone's other side a lap later,
  is turned again, and is with you after two.
- Machines have to see you. Stone hides you, and so does the night: they see half as
  far in it, until you fire. The crosshair goes blue while you are hidden. Round a
  beacon it is never dark.

### Deathmatch

Six of you have eight rounds each, and there are no more: whoever picks one up has it.

- A hit is one point. From beyond the horizon it is two. Hit yourself and you lose one.
- Whoever leads stands under a tall light. Fire level at it.
- Three hits and you are down, and most of what you held lies there. You are back in a moment,
  somewhere else.
- The first to 25 wins, or whoever has most after five minutes.

## Building

**Orbitus is not public, so for now only its author can build the game.** The scripts and the
tools are here to be read.

It needs an Orbitus source tree built in Release, next to this folder or named
by `ORBITUS_HOME`, and Python 3 with nothing installed.

```bash
python tools/play.py                                # export the game, then test and play it by itself, about 5 min
packages/Ricorbit/Ricorbit.exe                      # what that left: a folder that runs on its own
python tools/pack.py                                # and that folder as one file, to give to somebody
```

A package is for the system it was made on, so on Linux the same is done again there. With
no GPU, as in a virtual machine, `play.py --software` plays it on the processor, in about 11 min.

To change it, open `ricorbit.orbproj` in the editor. A script saved
while the game is playing there starts its module again with empty globals, so
stop and press Play after an edit.

| Tool | What it does |
|---|---|
| [tools/play.py](tools/play.py) | Exports the game, smoke-tests it, and plays it: the shot that comes back, each way to live through it, each machine, what a crater, a monolith and the night do, a deathmatch's rules and three of them played to their end by nobody, losing, every screen by the keyboard, the mouse and a gamepad, what a new player is told to press, a bot that has to see the third wave gone, four games that play themselves for ten minutes each to show that no machine gets stuck and that waves get harder, how long a frame takes at 1920 x 1080 in a full wave and in a deathmatch, and, on Windows with `g++`, a recording from which a round has to be placed by ear alone |
| [tools/pack.py](tools/pack.py) | Puts the package in one file, a `.zip` or on Linux a `.tar.gz`, unpacks that again and verifies what came out |
| [tools/check_layers.py](tools/check_layers.py) | Fails when the rules name something of the screen, the speakers or the keys |
| [tools/moon_map.py](tools/moon_map.py) | Where everything on the moon is, which the next two and `play.py` read. Run by itself, it says how often a shot comes back |
| [tools/make_assets.py](tools/make_assets.py) | Writes the models, textures, sky, sounds and icon again, byte for byte, and `assets/scripts/map.as`, which tells the rules where the craters are |
| [tools/make_scene.py](tools/make_scene.py) | Builds the materials, prefabs, the moon and the screens again, through a running editor's automation API. The screens are [tools/make_screens.py](tools/make_screens.py)'s |

`make_scene.py` replaces the scene, so an edit made to it by hand in the editor
is lost if the script is run again. A monolith or a beacon may be moved in the
editor, and the rules follow. A crater is part of the ground's model: change
`moon_map.py`, then run `make_assets.py moon` and `make_scene.py`.

## Licences

© 2026 Aboubacar BAH. The game is free: anybody may play it and give whole, unchanged copies
away, and nobody may sell it or use its parts in something else. That is
[assets/LICENSE.txt](assets/LICENSE.txt), which an export puts beside the game.

The interface's font is Inter, under the SIL Open Font License
([assets/fonts/OFL.txt](assets/fonts/OFL.txt)). The models, textures, sky, sounds and icon are
made by `tools/make_assets.py`. Orbitus is under the MIT licence, and what it is built on is in
`THIRD_PARTY_NOTICES.md` beside the game. All of them let the game be given away, and ask that
their texts go with it, as they do.
