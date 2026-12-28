// Every number a playtest might change. Lengths are metres, times seconds.

// -- The moon -----------------------------------------------------------------
const float RADIUS = 50.0f;               // from its middle to the ground
const float GRAVITY = 14.0f;              // on bodies; rounds have their own
const float POST_GIRTH = 0.9f;            // a beacon's
const float POST_TALL = 14.0f;
const float RIM = 0.22f;                  // how far a crater's stands above the ball
const float RIM_ENDS = 1.4f;              // of its reach, where that has sloped away again
const float IN_A_HOLE = -0.2f;            // so far down, what is fired level meets the wall
const float ROLL = 2.5f;                  // of a round that fell on a crater's wall, to its floor
const float STONE_WIDE = 3.6f;            // a monolith's
const float STONE_THICK = 0.5f;           // it turns a round at its middle, so one that comes back does so exactly
const float STONE_TALL = 9.0f;

// -- Day and night ------------------------------------------------------------
const float DAY = 360.0f;                 // night goes over the ground at a walk, 0.9 m/s
const float DUSK = 0.05f;                 // the sine of how far down the sun is before it is dark
const float NIGHT_SIGHT = 0.5f;           // of how far a machine sees, what is left in the dark
const float SHOWN_FOR = 2.0f;             // after a shot, somebody in the dark is seen as by day
const float POST_LIGHTS = 8.0f;           // round a beacon it is never dark

// -- Rounds -------------------------------------------------------------------
const float LAP = 6.0f;                   // once round the moon, for a player's
const float ORBIT_HEIGHT = 1.35f;         // where a round settles: a standing chest
const float KNEE = 0.5f;                  // where a scythe's settles: into somebody crouching, and under a jump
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
const float CROUCHED = 0.9f;              // under a shot aimed at a standing chest, by a hand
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

// -- Deathmatch ---------------------------------------------------------------
const int FIGHTERS = 6;
const int ROUNDS_EACH = 8;                // as it begins; a gun holds twelve
const int KEPT_WHEN_DOWN = 3;             // and not left lying, or there may be none to come back with
const int POINTS_TO_WIN = 25;
const float MATCH_LASTS = 300.0f;
const float BEYOND = 26.0f;               // along the ground: nobody standing sees anybody standing further off
const int NEAR_POINTS = 1;                // for a hit
const int FAR_POINTS = 2;                 // for one with a round that came from beyond that
const float DOWN_FOR = 2.5f;
const float SAFE_AT_FIRST = 2.0f;         // after coming back
const float RECALL_APART = 15.0f;         // a round nearer than this to somebody is not taken from under them
const float LEAD_TALL = 14.0f;            // the light over whoever leads
const float LEAD_SEEN = 50.0f;            // which is how far off it is seen

// -- Behind the title ---------------------------------------------------------
const float TITLE_FROM = 2.3f;            // times the moon's size, from its middle
const float TITLE_ASIDE = 0.75f;          // so far left of it the camera looks, for the words
const float TITLE_WIDE = 50.0f;
const float TITLE_TURNS = 0.05f;          // radians a second

// -- Those who play it --------------------------------------------------------
const float LOOKS_EVERY = 0.15f;
const float FOE_SEES = 26.0f;
const float FOE_HEARS = 45.0f;            // a shot
const float FOE_RECALLS = 4.0f;           // seconds, where somebody was
const float FOE_STARTS = 0.22f;           // nobody does anything about what is here sooner than this
const float FOE_BUSY = 0.55f;             // of what comes round while it fights, how much it minds
const float FOE_WARNED = 1.2f;            // before a round is here, when it makes up its mind about it
const uint HEEDS_EACH = 6;                // steps from one look at a round to the next at the same one
// One of each for whoever sits there, the player's seat first.
const array<float> FOE_STRAYS = {0.040f, 0.030f, 0.045f, 0.055f, 0.040f, 0.035f};   // radians its aim may be off
const array<float> FOE_REACTS = {0.35f, 0.45f, 0.35f, 0.25f, 0.40f, 0.35f};         // seconds
const array<float> FOE_CATCHES = {0.5f, 0.3f, 0.8f, 0.4f, 0.5f, 0.6f};              // rather than ducks
const array<float> FOE_KEEPS = {15.0f, 20.0f, 14.0f, 10.0f, 17.0f, 15.0f};          // metres from whom it fights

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

// A tick is lower than anything in orbit. It runs at you, gathers itself, and
// leaps.
const float TICK_RUN = 5.6f;              // slower than you, or there is no leaving it
const float TICK_TALL = 0.6f;
const float TICK_NEAR = 3.6f;             // where it gathers
const float TICK_GATHERS = 0.5f;
const float TICK_SPRING = 3.8f;           // up, and over half a second in the air
const float TICK_LUNGE = 8.5f;            // along the ground: about four metres
const float TICK_RESTS = 1.5f;            // after a leap, which is when to shoot it

// A scythe stays over the horizon and fires along the ground, at the knee.
const float SCYTHE_NEAR = 17.0f;
const float SCYTHE_FAR = 24.0f;
const float SCYTHE_SEES = 32.0f;
const float SCYTHE_CHARGE = 1.1f;
const float SCYTHE_ROUND_SPEED = 24.0f;

// A magpie runs off with rounds that lie about, and is slower for each.
const float MAGPIE_RUN = 5.6f;
const int MAGPIE_HOLDS = 6;
const float MAGPIE_LADEN = 0.5f;          // of its speed, for each it holds
const float MAGPIE_SHY = 7.0f;            // from you: what lies nearer than this is safe
const float MAGPIE_NEAR = 13.0f;
const float MAGPIE_FAR = 19.0f;
const float MAGPIE_AWAY = 24.0f;          // as far as it takes what it has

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
const float TICK_WARNS = 9.0f;            // how near one is when an arrowhead points to it
const float WARNS = 1.5f;                 // before a round is here, when its voice starts to climb

// -- Waves --------------------------------------------------------------------
const int MOST_MACHINES = 12;
const float WAVE_SIX_WEIGHS = 7.0f;       // in lanterns: kinds.as has what each kind counts for
const float WAVE_GAINS = 0.8f;            // with each wave after it
const int KEEN_FROM = 5;                  // the last wave whose machines aim at where you are
const float KEEN_OVER = 10.0f;            // waves later they aim where you will be, and rest half as long
const float WAVE_PAUSE = 2.5f;

// -- The trials, which tools/play.py runs ---------------------------------------
const float TRIAL_STEP = 1.0f / 60.0f;
const float TRIAL_STEPS = 36.0f;          // in one frame, at most
const float STUCK_AFTER = 15.0f;          // of a machine that neither moves a metre nor fires
