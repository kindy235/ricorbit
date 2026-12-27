# Design

## The idea

The moon is 100 m across. The ground bends away so fast that the horizon is
about 13 m off for your eyes, and a round fired level goes all the way round and
comes back to where it was fired from, six seconds later.

Three things follow, and the game is made of them:

1. **Ammunition and danger are the same thing.** You have twelve rounds. One
   that misses is a round that will pass this way again, and one that has fallen
   has to be fetched.
2. **Every direction is a shot.** What cannot be hit from the front can be hit
   from behind, by firing the other way.
3. **Where you stand is where you fired from.** Stand still after a shot and it
   finds you.

## A round

- It flies dead straight until its nearest point to the moon, so it goes where
  the crosshair was. From there it follows the ground, settling to 1.35 m.
- At that height it hits somebody standing, passes over somebody crouching, and
  under somebody at the top of a jump.
- Yours lap in 6 s, and fall after three laps. Machines' lap in about 11 s, and
  fade after 24.
- One that has fallen lies under a beam of light 7 m tall, so it can be seen from
  beyond the horizon.
- What it hits, it hits: a machine, another machine's back, or you.

## Living through one

| | How | What it costs |
|---|---|---|
| Crouch | At any time | You are slow, and a machine aims at you all the same |
| Jump | From about 0.7 s to 0.3 s before it arrives | You cannot steer |
| Catch | Facing it, up to 0.3 s early | A try that misses takes 0.75 s |
| Beacon | Stand behind one | Yours lands there too |

A hit costs one of three lives. The lives come back when a wave is gone.

## Machines

| | What it does | What it asks of you |
|---|---|---|
| **Lantern** | Keeps 10 to 16 m away, circles, whines for 0.9 s and fires | Hit it as it steadies itself to fire |
| **Walker** | Comes straight on behind a shield, from the second wave | Turn your back on it and fire |

The walker was not in the first plan. Bots that played the version without it
broke 35 of 37 machines by shooting straight at them, so the round that goes
round was scenery. The walker is there to make it the answer.

## What a hit is made of

A shot that lands stops time for 70 ms: the match runs at a twentieth of its
pace, the round, the machines and what flies off them included, while the light,
the shake and your own aim go on. With it come a flash that lights the ground,
four ticks round the crosshair, and the view a little wider as the gun goes off.
Catching holds for 50 ms and being hit for 110.

**A machine breaks into the parts it was made of**: its hull, its three legs, its
eye and its shield. They are thrown the way the round was going, though not far,
since the horizon is 13 m away. They fall under half the gravity a body has,
bounce, come to lie flat, and stay for the run. The last 14 machines are kept.
They land on the ground as it is drawn, craters and all, which the rules know
nothing of: to them the moon is a ball.

## A round, heard

Speakers place a sound to the left or the right, and near or far. They cannot say
ahead from behind, and behind is where a round comes from. So a round has **two
voices** that go round together, one as it is and one dull, and how much there is
of each says which way it is. Its voice climbs for the last second and a half
before it is here, and falls away as it goes by. Yours are higher than theirs.

The five nearest rounds have voices. `tools/play.py --only ears` records the game
and nothing else, tells from the sound alone which side a round is on, whether it
is ahead or behind and how far, and holds that against where it was.

## How it is built

| Part | Files | What it may do |
|---|---|---|
| Who decides | `brains.as` | Fills in a `Command`: a person's from the keys, a machine's from what it sees |
| The rules | `body.as`, `rounds.as`, `survival.as`, over `globe.as` and `tuning.as` | Take commands and a time step, and write down what happened in `events.as` |
| What is shown | `view.as`, over `gun.as`, `machines.as`, `lights.as`, `voices.as` and `pool.as` | Reads the match and its events. Never changes it, but asks for a slower moment as a hit lands |
| What joins them | `game.as` | The one script that runs: decide, step, show |

`tools/check_layers.py` holds the rules to it. Three things come of it. A
machine can do nothing a person cannot. A second player is a second `Command`.
And a round is only where, when and how it was fired, which is all another
machine would have to be told.

## What a script cannot do yet

Worked round here, and listed for the engine in its roadmap's T4.25:

- Ask how large the picture is. The crosshair, the arrowheads and the messages
  are sprites and text a metre in front of the camera, and are brought nearer as
  the view widens, so they stay the size they are.
- Change a material. A broken machine's eye goes out by being hidden.
- Pause, or leave.

## What comes next

Only if the first version is worth it: more moons, more machines, a menu and
settings, then a second player.
