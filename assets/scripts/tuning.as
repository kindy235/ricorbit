// Every number a playtest might change. Lengths are metres, times seconds.

// -- The moon -----------------------------------------------------------------
const float RADIUS = 50.0f;               // from its middle to the ground
const float GRAVITY = 14.0f;              // on bodies; rounds have their own
const float POST_GIRTH = 0.9f;            // a beacon's
const float POST_TALL = 14.0f;

// -- Rounds -------------------------------------------------------------------
const float LAP = 6.0f;                   // once round the moon, for a player's
const float ORBIT_HEIGHT = 1.35f;         // where a round settles: a standing chest
const float SETTLE = 1.2f;                // how firmly it is drawn there
const float ROUND_SIZE = 0.12f;
const float OWN_GRACE = 0.4f;             // before a round can hit who fired it
const int PLAYER_SLOTS = 24;              // of the slots below, the player's
const int ROUND_SLOTS = 64;
const float MACHINE_ROUND_SPEED = 30.0f;
const float MACHINE_ROUND_LASTS = 24.0f;  // about two laps and a quarter

// -- Bodies -------------------------------------------------------------------
const float RUN = 7.0f;
const float CROUCHED_RUN = 3.0f;
const float JUMP = 7.2f;                  // 1.85 up, half a second above a round
const float TALL = 1.8f;
const float CROUCHED = 1.0f;
const float GIRTH = 0.45f;
const float EYE_BELOW_TOP = 0.15f;

// -- The gun ------------------------------------------------------------------
const int MAGAZINE = 12;
const float HELPED = 0.5f;                // how much wider a machine is to one come the long way round
const int TIRES_AFTER = 3;                // laps, and then it falls where it is
const float BEAM_TALL = 7.0f;             // the light over a fallen round, seen past the horizon
const float LOADED_SIZE = 0.0085f;        // of a round seen in the drum
const float FIRE_EVERY = 0.18f;
const float CATCH_LASTS = 0.30f;          // how early a catch may be
const float CATCH_AGAIN = 0.75f;          // from one try to the next
const float CATCH_REACH = 2.4f;
const float CATCH_FACING = 0.2f;          // the cosine a round may be off the view
const float FETCH_REACH = 1.7f;
const float RADIANS_PER_PIXEL = 0.0021f;

// -- Being hit ----------------------------------------------------------------
const int PLAYER_HEALTH = 3;
const float SAFE_SECONDS = 1.0f;

// -- Machines -----------------------------------------------------------------
const float MACHINE_RUN = 4.2f;
const float MACHINE_NEAR = 10.0f;         // it backs away inside this
const float MACHINE_FAR = 16.0f;          // and closes in outside this
const float MACHINE_SEES = 24.0f;         // over the horizon, a standing player
const float MACHINE_TURNS = 3.0f;         // radians a second
const float MACHINE_CHARGE = 0.9f;        // the warning before it fires
const float MACHINE_RESTS = 2.4f;
const float MACHINE_STRAYS = 0.035f;      // radians its aim may be off

// A walker comes straight on behind a shield, so a round fired the other way
// goes round and finds its back.
const float WALKER_RUN = 2.4f;
const float WALKER_NEAR = 6.0f;           // it stops here
const float WALKER_TURNS = 1.1f;
const float SHIELD_FACING = 0.25f;        // the cosine a round has to come from ahead of it

// -- The feel -----------------------------------------------------------------
const float HELD_PACE = 0.05f;            // of time, for the moment a hit that matters holds it
const float KILL_HOLDS = 0.07f;
const float CATCH_HOLDS = 0.05f;
const float HURT_HOLDS = 0.11f;
const float KICK_DEGREES = 2.5f;          // how much wider the view is as the gun goes off
const float RUN_DEGREES = 3.0f;           // and at a run
const int WRECKS_KEPT = 14;               // machines, for the run; then the oldest goes
const float WRECK_GRAVITY = 7.0f;         // half a body's, so parts are seen to fall
const float HUM_LOUD = 1.0f;
const float HEARD = 110.0f;               // as far as a round is given a voice: the whole moon
const float WARNS = 1.5f;                 // before a round is here, when its voice starts to climb

// -- Waves --------------------------------------------------------------------
const int FIRST_WAVE = 2;
const int MOST_MACHINES = 9;
const float WAVE_PAUSE = 2.5f;
