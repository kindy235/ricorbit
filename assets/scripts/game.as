// The one script that runs. It asks what the player wants, moves the match on
// by a frame, and shows what came of it, always in that order.
class Game : Behaviour
{
    Prefab mine;                // a round of the player's
    Prefab theirs;
    Prefab low;                 // a scythe's
    Prefab lantern;
    Prefab walker;
    Prefab tick;
    Prefab scythe;
    Prefab magpie;
    int seed = 0;               // 0 for one that differs every run
    float firstPause = 3.0f;
    int firstWave = 1;
    float hour = 0.0f;          // seconds into the day as a run begins
    // For the checks:
    bool quiet = false;         // nobody comes
    float target = 0.0f;        // but one machine, which stands this far ahead
    int targetKind = 1;         // of this kind
    bool wakes = false;         // and does what its kind does
    float trial = 0.0f;         // the game plays itself, this many times as fast

    private Survival match;
    private Person person;
    private Rival rival;
    private Watch watch;
    private float owed = 0.0f;
    private View view;
    private InputAction again = input::action("again");
    private InputAction fire = input::action("fire");

    void onCreate()
    {
        input::cursorMode = CursorMode::Locked;
        Prefab[] machines = {Prefab(), lantern, walker, tick, scythe, magpie};
        view.prepare(mine, theirs, low, machines);
        Entity[] beacons = scene::findAll("Beacon");
        for (uint i = 0; i < beacons.length(); ++i)
            match.rounds.moon.standPost(beacons[i].transform.worldPosition);
        Entity[] stones = scene::findAll("Monolith");
        for (uint i = 0; i < stones.length(); ++i)
            match.rounds.moon.standStone(stones[i].transform.worldPosition, stones[i].transform.rotation * vec3(0, 0, 1));
        begin();
    }

    void onUpdate(float dt)
    {
        if (trial > 0.0f)
        {
            play(dt);
            return;
        }
        bool begins = again.wasPressed() || (match.over && match.overFor > 1.0f && fire.wasPressed());
        if (begins)
            begin();
        Command c;
        person.decide(c);
        c.fire = c.fire && !begins;     // the press that begins a run is not its first shot
        float slow = view.slowed(math::min(dt, 0.1f));
        match.step(c, slow);
        view.show(match, dt, slow);
        match.events.clear();
    }

    // Always in steps of the same length, so one seed gives one game however
    // fast the frames come.
    private void play(float dt)
    {
        // No more in one frame than the engine lets a script run: a million
        // statements, and a step of a late wave is some 14 thousand.
        owed = math::min(owed + dt * trial, TRIAL_STEPS * TRIAL_STEP);
        for (; owed >= TRIAL_STEP; owed -= TRIAL_STEP)
        {
            Command c;
            rival.decide(c, match, TRIAL_STEP);
            match.step(c, TRIAL_STEP);
            watch.look(match, TRIAL_STEP);
        }
        view.show(match, dt, dt);
        match.events.clear();
    }

    private void begin()
    {
        match.quiet = quiet;
        match.spared = trial > 0.0f;
        uint chosen = seed != 0 ? uint(seed) : uint(random::range(1, 1000000000));
        rival = Rival(chosen);
        match.begin(chosen, firstPause, firstWave, hour);
        if (target > 0.0f)
            match.place(Kind(targetKind), rolled(match.player.up, match.player.ahead, target / RADIUS) * match.player.up, !wakes);
    }
}
