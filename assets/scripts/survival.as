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
    bool spared = false;    // the player is hurt and never lost, for the trials
    Machine@[] machines;
    private Kind without = LANTERN;
    private float pause = 0.0f;
    private Random dice;

    // `hour` is how long ago the sun was where a run finds it, in seconds.
    void begin(uint seed, float firstPause, int firstWave = 1, float hour = 0.0f)
    {
        rounds.moon.begin(hour);
        dice = Random(seed);
        rounds.clear();
        machines.resize(0);
        bodies.resize(0);
        @player = made(PERSON, vec3(0, -1, 0), vec3(0, 0, 1));
        player.pitch = -0.2f;
        bodies.insertLast(player);
        wave = firstWave - 1;
        without = LANTERN;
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
        rounds.moon.shine(dt);
        act(player, asked, dt);
        float keen = math::clamp((wave - KEEN_FROM) / KEEN_OVER, 0.0f, 1.0f);
        for (uint i = 0; i < machines.length(); ++i)
        {
            Command c;
            machines[i].decide(c, player, rounds, keen, dt, events);
            act(machines[i].body, c, dt);
            // Or the ones that come straight on would stand in each other.
            for (uint k = 0; k < i; ++k)
                machines[i].body.keepOff(machines[k].body.up, GIRTH);
            rounds.moon.keepOut(machines[i].body);
        }
        touch();
        rounds.step(dt, bodies, events);
        judge(dt);
    }

    private void act(Body@ b, Command@ c, float dt)
    {
        b.step(c, dt, events);
        rounds.moon.keepOut(b);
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

    // What bodies do to each other without a round. One that leaps hurts whom it
    // meets, and one small enough is broken by being caught.
    private void touch()
    {
        for (uint i = 0; i < machines.length() && player.health > 0; ++i)
        {
            Body@ b = machines[i].body;
            if (b.frail && player.reachesFor(b.chest(), b.chest()))
            {
                player.sinceGrasp = CATCH_AGAIN;
                b.seized = b.hurt(player, player.look() * 15.0f);
                events.add(SEIZED, b.chest(), b, player);
                events.add(DIED, b.chest(), b, player);
                log("seized: a " + KIND_NAMES[b.kind]);
                continue;
            }
            if (b.lunge <= 0.0f || b.standing() || !b.meets(player) || !player.hurt(b, b.velocity))
                continue;
            log("hurt: by a " + KIND_NAMES[b.kind] + "'s leap, health " + player.health);
            events.add(player.health > 0 ? STRUCK : DIED, player.chest(), player, b);
            b.velocity = b.velocity * -0.4f;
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
            if (gone.gun > 0)
                rounds.spill(gone, gone.seized ? gone.brokenBy : null, events);
            log("broken: a " + KIND_NAMES[gone.kind] + " by " + (gone.brokenBy.person ? "the player" : gone.brokenBy is gone ? "its own round" : "another's"));
            machines.removeAt(uint(i));
            bodies.removeAt(uint(bodies.findByRef(gone)));
        }
        if (over)
            return;
        if (spared && player.health <= 1)
            player.health = PLAYER_HEALTH;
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

    // Who comes. The first five waves bring one new kind each. After them a wave is
    // as strong as its number says, and made of whatever comes up but one kind, so
    // that no two ask for the same thing.
    private Kind[] muster()
    {
        switch (wave)
        {
        case 1: { Kind[] who = {LANTERN, LANTERN}; return who; }
        case 2: { Kind[] who = {LANTERN, LANTERN, WALKER}; return who; }
        case 3: { Kind[] who = {LANTERN, LANTERN, TICK, TICK, TICK}; return who; }
        case 4: { Kind[] who = {LANTERN, WALKER, SCYTHE, TICK, TICK}; return who; }
        case 5: { Kind[] who = {LANTERN, LANTERN, WALKER, SCYTHE, MAGPIE}; return who; }
        }
        Kind[] who;
        int[] count(KINDS);
        without = Kind(1 + (int(without) - 1 + dice.range(1, KINDS - 2)) % (KINDS - 1));
        float left = WAVE_SIX_WEIGHS + WAVE_GAINS * (wave - 6);
        while (left > 0.0f && int(who.length()) < MOST_MACHINES)
        {
            Kind kind = Kind(dice.range(1, KINDS - 1));
            if (kind == without || count[kind] >= KIND_MOST[kind])
                continue;
            count[kind] += 1;
            left -= KIND_WEIGHS[kind];
            who.insertLast(kind);
        }
        return who;
    }

    private void come()
    {
        ++wave;
        Kind[] who = muster();
        float pack = dice.range(0.0f, 2.0f * math::PI);
        string names;
        for (uint i = 0; i < who.length(); ++i)
        {
            // Beyond the horizon, so each is seen to come over it, and ticks together.
            float angle = who[i] == TICK ? pack + dice.range(-0.2f, 0.2f) : dice.range(0.0f, 2.0f * math::PI);
            vec3 way = player.ahead * math::cos(angle) + player.right() * math::sin(angle);
            place(who[i], rolled(player.up, way, dice.range(34.0f, who[i] == TICK ? 44.0f : 70.0f) / RADIUS) * player.up);
            names += " " + KIND_NAMES[who[i]];
        }
        events.add(WAVE_CAME, player.up, player, null, wave < KINDS ? wave : 0);
        log("wave " + wave + ": " + who.length() + " machines," + names);
    }

    // One machine, standing at `up` and facing the player.
    void place(Kind kind, const vec3 &in up, bool asleep = false)
    {
        vec3 there = up.normalized();
        vec3 ahead = bearing(there, player.up);
        Machine m(made(kind, there, ahead.length() > 0.5f ? ahead : anyWay(there)), uint(dice.range(1, 1000000000)));
        m.asleep = asleep;
        bodies.insertLast(m.body);
        machines.insertLast(m);
    }
}
