// The one script that runs. It asks what the player wants, of the screens and then of
// the keys, moves the match on by a frame, and shows what came of it, always in that order.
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
    Prefab rival;               // whom a deathmatch is against
    bool deathmatch = false;    // rather than against waves of machines
    bool straight = false;      // into a run, with no title, for the checks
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

    private Match@ match;
    private Moon moon;
    private Person person;
    private Rival bot;
    private Watch watch;
    private float owed = 0.0f;
    private View view;
    private Settings settings;
    private Controls controls;
    private Screens screens;

    void onCreate()
    {
        settings.load();
        controls.prepare();
        screens.prepare(settings, controls);
        Prefab[] machines = {rival, lantern, walker, tick, scythe, magpie};
        view.prepare(mine, theirs, low, machines, settings);
        Entity[] beacons = scene::findAll("Beacon");
        for (uint i = 0; i < beacons.length(); ++i)
            moon.standPost(beacons[i].transform.worldPosition);
        Entity[] stones = scene::findAll("Monolith");
        for (uint i = 0; i < stones.length(); ++i)
            moon.standStone(stones[i].transform.worldPosition, stones[i].transform.rotation * vec3(0, 0, 1));
        if (straight || trial > 0.0f)
            begin();
        else
        {
            rest();
            screens.showTitle();
        }
    }

    void onUpdate(float dt)
    {
        if (trial > 0.0f)
        {
            play(dt);
            return;
        }
        answer(screens.asked());
        // Held still, and scripts go on, or nothing could end it.
        time::scale = screens.paused ? 0.0f : 1.0f;
        audio::setGroupVolume("moon", screens.paused ? 0.0f : 1.0f);
        if (screens.paused)
        {
            if (screens.setting)
                view.widen();
            return;
        }
        Command c;
        person.decide(c, settings);
        float slow = view.slowed(math::min(dt, 0.1f));
        match.step(c, slow);
        view.show(match, dt, slow, screens.atTitle);
        if (!screens.atTitle)
            controls.remind(match);
        match.events.clear();
        if (!screens.atTitle)
            finish();
        else if (match.over && match.overFor > 6.0f)
            rest();
    }

    // How it ended is seen before it is read.
    private void finish()
    {
        if (match.over && match.overFor > 1.6f)
            screens.end(match);
    }

    private void answer(Wish wish)
    {
        switch (wish)
        {
        case WAVES:
        case DEATHMATCH:
            deathmatch = wish == Wish::DEATHMATCH;
            begin();
            screens.play();
            break;
        case AGAIN:
            begin();
            screens.play();
            break;
        case TITLE:
            rest();
            screens.showTitle();
            break;
        case LEAVE: game::quit(); break;
        }
    }

    // Behind the title, the six of a deathmatch play one by themselves.
    private void rest()
    {
        Deathmatch run;
        @run.rounds.moon = moon;
        run.begin(uint(random::range(1, 1000000000)), true, hour);
        @match = run;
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
            if (!deathmatch)
                bot.decide(c, cast<Survival>(match), TRIAL_STEP);
            match.step(c, TRIAL_STEP);
            watch.look(match, TRIAL_STEP);
        }
        view.show(match, dt, dt);
        match.events.clear();
        finish();
    }

    private void begin()
    {
        uint chosen = seed != 0 ? uint(seed) : uint(random::range(1, 1000000000));
        if (deathmatch)
            @match = duel(chosen);
        else
            @match = waves(chosen);
    }

    private Match@ waves(uint chosen)
    {
        Survival run;
        @run.rounds.moon = moon;
        run.quiet = quiet;
        run.spared = trial > 0.0f;
        bot = Rival(chosen);
        run.begin(chosen, firstPause, firstWave, hour);
        if (target > 0.0f)
            run.place(Kind(targetKind), rolled(run.player.up, run.player.ahead, target / RADIUS) * run.player.up, !wakes);
        return run;
    }

    private Match@ duel(uint chosen)
    {
        Deathmatch run;
        @run.rounds.moon = moon;
        run.still = quiet;
        run.begin(chosen, trial > 0.0f, hour);
        if (target > 0.0f)
            run.bodies[1].appear(rolled(run.player.up, run.player.ahead, target / RADIUS) * run.player.up, -run.player.ahead);
        return run;
    }
}
