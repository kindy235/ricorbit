// The one script that runs. It asks what the player wants, moves the match on
// by a frame, and shows what came of it, always in that order.
class Game : Behaviour
{
    Prefab mine;                // a round of the player's
    Prefab theirs;
    Prefab machine;
    Prefab walker;
    int seed = 0;               // 0 for one that differs every run
    float firstPause = 3.0f;
    bool quiet = false;         // nobody comes: for the checks
    float target = 0.0f;        // and one machine stands this far ahead
    bool wakes = false;         // and does what machines do
    bool walks = false;         // and is a walker

    private Survival match;
    private Person person;
    private View view;
    private InputAction again = input::action("again");
    private InputAction fire = input::action("fire");

    void onCreate()
    {
        input::cursorMode = CursorMode::Locked;
        view.prepare(mine, theirs, machine, walker);
        Entity[] beacons = scene::findAll("Beacon");
        for (uint i = 0; i < beacons.length(); ++i)
            match.rounds.posts.insertLast(beacons[i].transform.worldPosition.normalized());
        begin();
    }

    void onUpdate(float dt)
    {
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

    private void begin()
    {
        match.quiet = quiet;
        match.begin(seed != 0 ? uint(seed) : uint(random::range(1, 1000000000)), firstPause);
        if (target > 0.0f)
            match.place(rolled(match.player.up, match.player.ahead, target / RADIUS) * match.player.up, !wakes, walks);
    }
}
