// The match: who is on the moon, whose turn it is to come, and when it is over.
class Survival
{
    Body@ player;
    Body@[] bodies;
    Rounds rounds;
    Events events;
    int wave = 0;
    int broken = 0;
    bool over = false;
    float overFor = 0.0f;
    bool quiet = false;     // nobody comes, for the checks
    private Machine@[] machines;
    private float pause = 0.0f;
    private Random dice;

    uint machinesLeft() { return machines.length(); }

    void begin(uint seed, float firstPause)
    {
        dice = Random(seed);
        rounds.clear();
        machines.resize(0);
        bodies.resize(0);
        Body made;
        @player = made;
        player.person = true;
        player.health = PLAYER_HEALTH;
        player.gun = MAGAZINE;
        player.roundSpeed = 2.0f * math::PI * (RADIUS + ORBIT_HEIGHT) / LAP;
        player.pitch = -0.2f;
        bodies.insertLast(player);
        wave = 0;
        broken = 0;
        over = false;
        overFor = 0.0f;
        pause = firstPause;
        events.add(RUN_BEGAN, player.up, player);
        log("run: seed " + seed);
    }

    void step(Command@ asked, float dt)
    {
        if (over)
        {
            overFor += dt;
            @asked = Command();
        }
        act(player, asked, dt);
        for (uint i = 0; i < machines.length(); ++i)
        {
            Command c;
            machines[i].decide(c, player, dt, events);
            act(machines[i].body, c, dt);
        }
        rounds.step(dt, bodies, events);
        judge(dt);
    }

    private void act(Body@ b, Command@ c, float dt)
    {
        b.step(c, dt, events);
        for (uint i = 0; i < rounds.posts.length(); ++i)
            b.keepOff(rounds.posts[i], POST_GIRTH);
        if (c.grasp && b.sinceGrasp >= CATCH_AGAIN)
        {
            b.sinceGrasp = 0.0f;
            events.add(GRASPED, b.chest(), b);
        }
        if (!c.fire || b.sinceFired < FIRE_EVERY)
            return;
        if (b.person && b.gun <= 0)
        {
            events.add(EMPTY, b.eye(), b);
            return;
        }
        if (rounds.fire(b, b.look(), events))
        {
            b.sinceFired = 0.0f;
            if (b.person)
                b.gun -= 1;
        }
    }

    private void judge(float dt)
    {
        for (int i = int(machines.length()) - 1; i >= 0; --i)
        {
            Body@ gone = machines[i].body;
            if (gone.health > 0)
                continue;
            ++broken;
            log("broken: by " + (gone.brokenBy.person ? "the player" : gone.brokenBy is gone ? "its own round" : "another's"));
            machines.removeAt(uint(i));
            bodies.removeAt(uint(bodies.findByRef(gone)));
        }
        if (over)
            return;
        if (player.health <= 0)
        {
            over = true;
            events.add(RUN_LOST, player.up, player);
            log("run: lost in wave " + wave + ", " + broken + " machines broken");
            return;
        }
        if (machines.length() > 0 || quiet)
            return;
        if (pause <= 0.0f)
        {
            pause = WAVE_PAUSE;
            player.health = PLAYER_HEALTH;
            events.add(WAVE_GONE, player.up, player);
            log("wave " + wave + ": gone, gun " + player.gun);
        }
        pause -= dt;
        if (pause <= 0.0f)
            come();
    }

    private void come()
    {
        ++wave;
        int count = int(math::min(float(MOST_MACHINES), float(FIRST_WAVE + wave - 1)));
        int walkers = int(math::min(float(wave - 1), float(count / 2)));
        for (int i = 0; i < count; ++i)
        {
            // Beyond the horizon, so each is seen to come over it.
            float angle = dice.range(0.0f, 2.0f * math::PI);
            vec3 way = player.ahead * math::cos(angle) + player.right() * math::sin(angle);
            place(rolled(player.up, way, dice.range(34.0f, 70.0f) / RADIUS) * player.up, false, i < walkers);
        }
        events.add(WAVE_CAME, player.up, player, null, walkers);
        log("wave " + wave + ": " + count + " machines, " + walkers + " of them walkers");
    }

    // One machine, standing at `up` and facing the player.
    void place(const vec3 &in up, bool asleep = false, bool walker = false)
    {
        Body b;
        b.up = up.normalized();
        b.ahead = bearing(b.up, player.up);
        if (b.ahead.length() < 0.5f)
            b.ahead = anyWay(b.up);
        b.speed = walker ? WALKER_RUN : MACHINE_RUN;
        b.shielded = walker;
        b.roundSpeed = MACHINE_ROUND_SPEED;
        bodies.insertLast(b);
        Machine m(b, uint(dice.range(1, 1000000000)));
        m.asleep = asleep;
        machines.insertLast(m);
    }
}
