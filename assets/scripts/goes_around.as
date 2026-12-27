// The whole game is this one module: the scene's one Script component names this
// file, and classes call each other only within one file.
//
// brains.as decides, body.as, rounds.as and survival.as rule, and view.as shows,
// with the gun, the machines, the lights and the voices each in a file of its own.
// The rules name no input, sound, sprite or particle, which tools/check_layers.py
// holds them to.
#include "tuning.as"
#include "globe.as"
#include "events.as"
#include "body.as"
#include "rounds.as"
#include "brains.as"
#include "survival.as"
#include "pool.as"
#include "lights.as"
#include "voices.as"
#include "gun.as"
#include "machines.as"
#include "view.as"
#include "game.as"
