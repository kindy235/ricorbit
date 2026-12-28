// The whole game is this one module: the scene's one Script component names this
// file, and classes call each other only within one file.
//
// brains.as and duellist.as decide, moon.as, body.as, kinds.as, rounds.as and match.as rule,
// with survival.as or deathmatch.as over them, and view.as shows, with the gun, the
// machines, the figures, the standings, the lights and the voices each in a file of its
// own. screens.as is what is chosen in the menus, settings.as what is kept of it, and
// controls.as which key does what. rival.as plays the waves by itself, for the trials.
// The rules name no input, sound, sprite or particle, which tools/check_layers.py
// holds them to.
#include "tuning.as"
#include "globe.as"
#include "map.as"
#include "moon.as"
#include "events.as"
#include "body.as"
#include "kinds.as"
#include "rounds.as"
#include "brains.as"
#include "match.as"
#include "survival.as"
#include "rival.as"
#include "duellist.as"
#include "deathmatch.as"
#include "pool.as"
#include "lights.as"
#include "voices.as"
#include "gun.as"
#include "machines.as"
#include "figures.as"
#include "standings.as"
#include "view.as"
#include "settings.as"
#include "controls.as"
#include "screens.as"
#include "game.as"
