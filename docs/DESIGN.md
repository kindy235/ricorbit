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

## The moon

`tools/moon_map.py` says where everything is, and the ground's model, the rules, the
scene and the checks are all made from it.

**Craters are ground.** There are 34, up to 9 m to the rim and 1.9 m deep, a seventh of
the surface. A round keeps its height above the ball and not above the ground, so it
passes over whoever is down in one. What that costs is sight, and the way out for your
own shots: fired level, they meet the wall. A walker comes in after you, and there
nothing can be sent round into its back. What falls in rolls to the floor, so
craters are where rounds gather. The flight is held against the ground in pieces of
0.3 m, or a slow frame, at 20 a second 2.6 m long, would carry a round through the wall.

**A monolith turns a round.** There are ten, and one stands in sight of where a run
begins. Its two faces are mirrors, and the rest follows from the moon being round:
every great circle through a point comes back to that point. So a round it turned
is at its other side a lap later, is turned back to the way it had, and reaches
whoever fired it after two laps where it would have been one. The rules turn it at the
stone's middle plane, or it would come back beside where it was fired from by up
to four times half the stone's thickness. A shot off a stone is also a second way
into a walker's back, in half a second instead of six.

**The sun goes round in six minutes**, so night crosses the ground at 0.9 m/s, a
slow walk. It is up as a run begins, and is down over the start after 2 min 40 s.

- **Machines have to see you.** By day a lantern or a walker sees 24 m. In the dark
  it is half of that, until you fire, and for 2 s after. A monolith or a crater's rim
  between hides you at any hour. One that does not see you comes closer until it does, so
  nights are fought at 8 to 11 m where days are fought at 10 to 16.
- **A scythe needs no sight of you**, but the dark brings it in from over the horizon
  all the same.
- **A beacon lights 8 m round it**, and there it is never dark.
- The crosshair goes blue while the dark hides you, and your lamp comes on by itself.

Of level shots fired from anywhere, 69 % come straight back, 19 % meet a monolith
first and 11 % end at a beacon. Before there were monoliths, 12 beacons ended 22 %.

## A round

- It flies dead straight until its nearest point to the moon, so it goes where
  the crosshair was. From there it follows the ground, settling to 1.35 m.
- At that height it hits somebody standing, passes over somebody crouching, and
  under somebody at the top of a jump.
- A scythe's settles to 0.5 m instead, and hits somebody crouching.
- Yours lap in 6 s, and fall after three laps. Machines' lap in about 11 s, and
  fade after 24.
- One that has fallen lies under a beam of light 7 m tall, so it can be seen from
  beyond the horizon.
- What it hits, it hits: a machine, another machine's back, or you.
- It falls where it hit, and flies the same at 20 frames a second as at 144. `play.py`'s
  `level`, `feet` and `wall` step it at both, since a slow frame is 2.6 m of its way.

## Living through one

| | How | What it costs |
|---|---|---|
| Crouch | At any time, but not under a scythe's round | You are slow, and a machine aims at you all the same |
| Jump | From about 0.7 s to 0.3 s before it arrives, or 0.9 s to 0.1 s for a scythe's | You cannot steer |
| Catch | Facing it, up to 0.3 s early. A leaping tick and a magpie can be caught too | A try that misses takes 0.75 s |
| Keep moving | As a machine's whine ends: it aims at where you are | You leave the line your own round comes back along |
| Crater | Stand at the bottom of one | You see little, and nothing fired level gets out |
| Monolith | Stand behind one, for one pass | What it turned is at its other side a lap later |
| Beacon | Stand behind one | Yours lands there too |

A hit costs one of three lives. The lives come back when a wave is gone.

## Machines

Each asks for an answer that none of the others does.

| | From wave | What it does | What it asks of you |
|---|---|---|---|
| **Lantern** | 1 | Keeps 10 to 16 m away, circles, whines for 0.9 s and fires | Hit it as it steadies itself to fire |
| **Walker** | 2 | Comes straight on behind a shield, and fires too | Turn your back on it and fire |
| **Tick** | 3 | Lower than anything in orbit. Runs at you in a pack, gathers itself for half a second and leaps | Aim low, step out of the leap, or catch it in the air |
| **Scythe** | 4 | Stays over the horizon and fires along the ground, at the knee | Do not duck: jump. Then fire back the way it came |
| **Magpie** | 5 | Runs off with rounds that lie about, up to six, slower with each. Hurts nobody | Fetch yours before it does, or run it down. The light over a round goes with it |

- **What gives each away is seen from afar**: a colour of its own, red for a
  lantern and a walker, green, violet and white for the rest. A scythe's rounds are
  violet, sound lower, and have an arrowhead with a bar under it.
- **A magpie never touches what lies within 7 m of you.** Break it and all it had
  falls there. Catch it, and it is back in the gun.
- **Everybody's rounds hit anybody**, so a scythe's cut down ticks.

The walker was not in the first plan. Bots that played the version without it
broke 35 of 37 machines by shooting straight at them, so the round that goes
round was scenery. The walker is there to make it the answer. The other three
came of looking for what nothing asked for yet: crouching beat every round there
was, an orbit reached every machine, and nothing threatened what lay on the ground.

## Waves

The first five bring one new kind each, and say once what it asks for. After them a
wave is as strong as its number says (`KIND_WEIGHS` in `kinds.as` has what each kind
counts for) and made of whatever comes up but one kind, a different one each time,
so no two ask for the same thing. There are never more than twelve machines. From
the sixth on they also aim better at where you will be, and rest less.

**`tools/play.py --only soak` measures it.** The game plays itself through
`rival.as`, which fills in a `Command` as a person does, turns no faster than a hand
and misses some of what comes. Four games go at up to twelve times their pace, in
steps of a fixed length, so a seed gives the same game every time. It fails when a
machine goes 15 s without moving a metre or firing, or when waves 11 to 15 do not
hurt more than 6 to 10, and those more than 1 to 5.

## Deathmatch

Six on the same moon: you and five others, with the same body, the same gun and the same
hands.

- **There are 48 rounds, and nobody can add to them.** Each begins with eight, and a gun
  holds twelve. Whoever fetches or catches a round has it, so what you miss with is what
  you are shot with.
- **A hit is one point, and two if the round flew more than 26 m**, which is further than
  anybody standing can see anybody else standing. Your own round costs you one.
- **Whoever leads stands under a light 14 m tall**, seen from 50 m off. So there is always
  somebody to send a round to over the horizon, and leading is dangerous.
- **Three hits and you are down.** All you held but three falls there. You are back after
  2.5 s, in the most out of the way of a dozen places, with up to eight: the rest are
  those that have lain longest with nobody near.
- **It ends at 25 points or after five minutes**, in a table of how everybody stood.

A round that hits somebody falls at their feet, and is usually theirs a moment later.

### Those who play it

`duellist.as` fills in a `Command`, as a person's keys do, and is held to what a person has:

- It sees what is before it, in the light or near, with nothing between: 26 m, and half
  that in the dark until somebody fires. It notices after 0.25 to 0.45 s.
- Of what is over the horizon it knows the lights, and where it heard a shot.
- It turns no faster than a hand and its aim is off by a little. It can do nothing about a
  round that is less than 0.22 s away when it sees it, and in a fight more than half of
  those that come round go unnoticed.

The five differ in how straight they shoot, how near they like to be, and whether they
catch or duck. Pallas catches most, Juno comes closest, Vesta stays furthest off and aims best.

**The first ones made the orbit scenery.** They fought at 12 m and one hit in twenty came
from over the horizon. Three things changed that: they fight from further off, they send
rounds at the light and at shots they hear, and what comes round is not always noticed in a
fight. About a third of the points come from there now, and `play.py` fails under a fifth.

**And they ran out.** With six rounds each, somebody came back with one on average, the rest
lying about or in other guns. With eight each, and three kept by whoever goes down, it is
five or six.

**Nobody is best.** Over six matches they had 98 to 110 points each, and five of the six won
one. A match lasts about three minutes, and each of them is hit every 13 s in it.

A name is over a rival only while you could see them. Text here is drawn over whatever
stands before it, and would give everybody away through the moon.

## What a hit is made of

A shot that lands stops time for 70 ms: the match runs at a twentieth of its
pace, the round, the machines and what flies off them included, while the light,
the shake and your own aim go on. With it come a flash that lights the ground,
four ticks round the crosshair, and the view a little wider as the gun goes off.
Catching holds for 50 ms and being hit for 110.

**A machine breaks into the parts it was made of**: its hull, its three legs, its
eye, and its shield or its blade. They are thrown the way the round was going, though not far,
since the horizon is 13 m away. They fall under half the gravity a body has,
bounce, come to lie flat, and stay for the run. The last 14 machines are kept.
They land on the ground as it is drawn, dents and all. The rules know its craters and
not its dents, which are under 25 cm.

## A round, heard

Speakers place a sound to the left or the right, and near or far. They cannot say
ahead from behind, and behind is where a round comes from. So a round has **two
voices** that go round together, one as it is and one dull, and how much there is
of each says which way it is. Its voice climbs for the last second and a half
before it is here, and falls away as it goes by. Yours are higher than theirs, and a scythe's the lowest.

The five nearest rounds have voices. `tools/play.py --only ears` records the game
and nothing else, tells from the sound alone which side a round is on, whether it
is ahead or behind and how far, and holds that against where it was.

## How it is built

| Part | Files | What it may do |
|---|---|---|
| Who decides | `brains.as`, `duellist.as` in a deathmatch, and `rival.as` for the trials | Fills in a `Command`: a person's from the keys, a machine's from what it sees |
| The rules | `survival.as` and `deathmatch.as`, each a `match.as`, over `moon.as`, `body.as`, `kinds.as`, `rounds.as`, `globe.as`, `tuning.as` and `map.as` | Take commands and a time step, and write down what happened in `events.as` |
| What is asked | `screens.as`, `settings.as` and `controls.as` | Which screen is up, what was chosen on it, and what to press for what |
| What is shown | `view.as`, over `gun.as`, `machines.as`, `figures.as`, `standings.as`, `lights.as`, `voices.as` and `pool.as` | Reads the match and its events. Never changes it, but asks for a slower moment as a hit lands |
| What joins them | `game.as` | The one script that runs: ask, decide, step, show |

`tools/check_layers.py` holds the rules to it. Three things come of it. A
machine is told to do nothing a person cannot be told. A second player is a second
`Command`, and a deathmatch is six of them.
And a round is only where, when and how it was fired, which is all another
machine would have to be told.

## What a script cannot do yet

Worked round here, and listed for the engine in its roadmap's T4.25:

- Change a material. A broken machine's eye goes out by being hidden.
- Put text in the world behind what stands before it, or line up a column of it on one side.

## The screens

**A title, a pause, the controls, the settings and an end, and nothing between the title and
the first shot but one press.** They are words and no boxes. Gold is where the player is,
as it is their colour everywhere else.

- **Behind the title the game plays itself**: six bots in a deathmatch, seen from above
  the moon as it turns, so the first thing anybody sees is rounds going round it.
- **A pause holds the moon still**, what flies and what is heard with it, and begins
  again where it was.
- **A setting is heard or seen as it is moved**, so there is nothing to accept.
- **What to press is said twice**, since nobody guesses that a round can be caught. The
  controls are a screen, from the title and from the pause. And a corner of the game names
  what a player has not done yet, each until it is done once, in any run: walking, firing,
  jumping, crouching, and catching, which goes when something was caught and not when a hand
  was put out.
- **No key is named in the game.** The engine says what is printed on the player's own, and
  what their gamepad calls its buttons, and the corner names those of what is in hand.
- **The credits are two names**: whose the game is, and what it was made with. Under them is how:
  by AI, using Orbitus's automation API, and that the game is free. They come up
  over the match, in place of the title, as the settings do.
- **An end says how far you came**, whether that is further than ever, and offers to go
  again first.

`screens.as` knows which is up and what was asked there, `settings.as` keeps what was
chosen, and `game.as` does it. The HUD is a screen as well. The crosshair, the arrowheads
round it and the mark of a hit are older than the interface and still hang a metre
before the eye. They are brought nearer as the view widens, so they stay the size they
are.

## The name

Ricochet, and orbit: what a round does here, off a monolith and round the moon. It was *What
Goes Around* until 2026-12-28, which other games are called too, and which nobody could have
found by searching. The game's saves are in a folder of its name.

## The icon

The moon, and a round that has gone nearly all the way round it: gold, as yours are, and
brighter and wider toward where it is now. Each of the six sizes is drawn for itself, so
at 16 pixels there are no craters and the trail is still a line.

## On Linux

It is the same content and the same scripts, exported by the Linux build of the engine.
Its window is the system's SDL's, where Windows has the game bring its own.

`play.py --software` is for a machine that draws on its processor, where a frame lasts a
tenth of a second. The match and the script that plays it both go by a clock eight times
as slow, so a frame is as long to the rules as one on a GPU that is a little busy, and
every check is the same check.
