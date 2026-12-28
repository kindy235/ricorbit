// Plays as a person would, for the trials: through the same Command, with a hand
// that turns no faster and errs a little, and without heeding everything that
// comes. How often it is hurt says how hard a wave is.
class Rival
{
    protected Random dice;
    protected float[] judged;       // the pass of each round it has made up its mind about
    protected bool[] heeds;
    protected float straysAside = 0.015f;   // radians its aim may be off
    protected float straysUp = 0.010f;
    protected float rests = 0.45f;  // from one shot to the next
    private Body@[] whining;        // the machines about to fire that it has made up its mind about
    private bool[] steps;           // and whether it will step aside
    private Body@ sentAt;           // the walker a round is on its way round to
    private float sent = 100.0f;    // since then
    private vec3 sentFrom;          // which is the line it comes back along

    Rival() {}
    Rival(uint seed)
    {
        dice = Random(seed);
        judged.resize(ROUND_SLOTS);
        heeds.resize(ROUND_SLOTS);
    }

    void decide(Command@ c, Survival@ match, float dt)
    {
        Body@ me = match.player;
        sent += dt;
        bool waits = sentAt !is null && sentAt.health > 0 && sent < LAP + 0.5f;
        vec3 way = vec3(0);
        Body@ mark = choose(match, waits);
        Round@ fetch = me.gun < me.holds && !waits ? match.rounds.lyingNear(me.up, me.up, 0.0f) : null;
        float far = mark is null ? 1000.0f : walk(me.up, mark.up);
        if (fetch !is null && (me.gun < 4 || far > 22.0f))
            way = bearing(me.up, fetch.at.normalized());
        else if (mark !is null && !waits && (far > 18.0f || (me.gun == 0 && mark.frail) ||
                                             (far > 3.0f && !match.rounds.moon.clear(me.muzzle(), mark.mark()))))
            way = bearing(me.up, mark.up);
        if (waits && walk(me.up, sentFrom) > 0.3f)
            way = bearing(me.up, sentFrom);
        // What orbits passes over a walker in a hole, and none is sent round from
        // one: out of it, and the walker comes after.
        if (mark !is null && mark.kind == WALKER && far < 14.0f && (me.height < IN_A_HOLE || mark.height < IN_A_HOLE))
            way = -bearing(me.up, mark.up);
        if (mark !is null && (me.gun > 0 || mark.frail))
            engage(c, me, mark, far, match.rounds.moon, dt);
        else if (way.length() > 0.5f)
            face(c, me, way, 0.0f, dt);
        way = sidestep(me, match, way);
        way = match.rounds.moon.round(me.up, dodge(c, me, match.rounds, way));
        if (way.length() > 1.0f)
            way = way.normalized();
        c.move = vec2(dot(way, me.right()), dot(way, me.ahead));
    }

    // The nearest, but a tick before anything it is nearer than half as far as,
    // and a thief sooner than one that has nothing.
    private Body@ choose(Survival@ match, bool waits)
    {
        Body@ mark = null;
        float least = 1000.0f;
        for (uint i = 0; i < match.machines.length(); ++i)
        {
            Body@ b = match.machines[i].body;
            if (waits && b.kind == WALKER)
                continue;
            float far = walk(match.player.up, b.up);
            if (b.kind == TICK)
                far *= 0.5f;
            if (b.kind == MAGPIE)
                far *= match.player.gun == 0 ? 0.1f : b.gun > 0 ? 0.7f : 1.3f;
            if (far >= least)
                continue;
            least = far;
            @mark = b;
        }
        return mark;
    }

    protected void face(Command@ c, Body@ me, const vec3 &in way, float pitch, float dt)
    {
        const float most = 7.0f * dt;
        c.turn = math::clamp(math::atan2(dot(way, me.right()), dot(way, me.ahead)), -most, most);
        c.tilt = math::clamp(pitch - me.pitch, -most, most);
    }

    protected void engage(Command@ c, Body@ me, Body@ mark, float far, Moon@ moon, float dt)
    {
        bool round = mark.kind == WALKER;       // the long way
        vec3 at = mark.mark() + mark.velocity * (far / me.roundSpeed);
        vec3 way = bearing(me.up, at.normalized());
        if (round)
            way = -way;
        // Further than a straight line goes before the ground is in it, level.
        float pitch = round || far > 14.0f ? 0.0f : math::asin(math::clamp(dot((at - me.muzzle()).normalized(), me.up), -1.0f, 1.0f));
        face(c, me, way, pitch, dt);
        if (mark.frail && (mark.chest() - me.chest()).length() < CATCH_REACH && (mark.kind == MAGPIE || !mark.standing()))
            c.grasp = dice.chance(0.5f);
        float off = math::abs(math::atan2(dot(way, me.right()), dot(way, me.ahead)));
        if (me.gun <= 0 || me.sinceFired < rests || off > 0.02f || math::abs(pitch - me.pitch) > 0.02f || far > (round ? 20.0f : 24.0f))
            return;
        // Not into a stone, a rim, or the wall of a hole it is in.
        bool level = round || far > 14.0f;
        if ((level && (me.height < IN_A_HOLE || mark.height < IN_A_HOLE)) ||
            !moon.clear(me.muzzle(), level ? me.muzzle() + me.look() * 8.0f : mark.mark()))
            return;
        c.turn += dice.range(-straysAside, straysAside);
        c.tilt += dice.range(-straysUp, straysUp);
        c.fire = true;
        if (round)
        {
            @sentAt = mark;
            sent = 0.0f;
            sentFrom = me.up;
        }
    }

    // Out of the way of what is about to fire from near, as its whine tells anybody.
    private vec3 sidestep(Body@ me, Survival@ match, vec3 way)
    {
        for (uint i = 0; i < match.machines.length(); ++i)
        {
            Body@ b = match.machines[i].body;
            int k = whining.findByRef(b);
            if (b.warning < 0.6f || walk(b.up, me.up) > 14.0f)
            {
                if (k >= 0)
                {
                    whining.removeAt(uint(k));
                    steps.removeAt(uint(k));
                }
                continue;
            }
            if (k < 0)
            {
                k = int(whining.length());
                whining.insertLast(b);
                steps.insertLast(dice.chance(dot(b.up - me.up, me.look()) > 0.0f ? 0.90f : 0.75f));
            }
            if (steps[k])
                way = cross(bearing(me.up, b.up), me.up);
        }
        return way;
    }

    // Crouches under what orbits, jumps what comes at the knee, and steps out of
    // the way of what comes straight. Returns where to go, which is `way` if not.
    private vec3 dodge(Command@ c, Body@ me, Rounds@ rounds, vec3 way)
    {
        for (uint i = 0; i < rounds.all.length(); ++i)
        {
            Round@ r = rounds.all[i];
            if (r.flight == STRAIGHT)
            {
                vec3 to = me.chest() - r.at;
                float ahead = dot(to, r.way);
                vec3 aside = to - r.way * ahead;
                if (ahead < 0.0f || ahead > 0.45f * r.speed || aside.length() > 1.2f || !heed(i, r, me))
                    continue;
                aside = alongGround(aside, me.up);
                way = aside.length() > 0.05f ? aside.normalized() : me.right();
                continue;
            }
            float due = me.under(r.height) ? -1.0f : rounds.passes(r, me.up, 1.1f, 0.5f);
            if (due < 0.0f || !heed(i, r, me))
                continue;
            if (r.low)
                c.jump = true;
            else
                c.crouch = true;
        }
        return way;
    }

    // Made up its mind once for each time a round comes: more often about one it
    // could see.
    protected bool heed(uint i, Round@ r, Body@ me)
    {
        float pass = r.firedAt + 1000.0f * r.laps + 1.0f;
        if (judged[i] != pass)
        {
            judged[i] = pass;
            heeds[i] = dice.chance(dot(r.at - me.eye(), me.look()) > 0.0f ? 0.90f : 0.75f);
        }
        return heeds[i];
    }
}

// Watches a trial, and logs what tools/play.py asks of it: how long each wave
// took, how often the player was hurt in it, and anybody that got nowhere.
class Watch
{
    private Body@[] whom;
    private vec3[] was;
    private float[] since;
    private int wave = 0;
    private float lasted = 0.0f;
    private int hurts = 0;
    float clock = 0.0f;

    void look(Match@ match, float dt)
    {
        clock += dt;
        Survival@ waves = cast<Survival>(match);
        if (waves !is null)
            time(waves, dt);
        else if (match.over)
            return;             // everybody stands still, and may
        for (int i = int(whom.length()) - 1; i >= 0; --i)
        {
            if (whom[i].health > 0)
                continue;
            whom.removeAt(uint(i));
            was.removeAt(uint(i));
            since.removeAt(uint(i));
        }
        for (uint i = 0; i < match.bodies.length(); ++i)
        {
            Body@ b = match.bodies[i];
            if (waves !is null && b.person)
                continue;
            int k = whom.findByRef(b);
            if (k < 0)
            {
                whom.insertLast(b);
                was.insertLast(b.up);
                since.insertLast(0.0f);
                continue;
            }
            // Getting somewhere is a metre, or a shot.
            since[k] += dt;
            if (walk(was[k], b.up) > 1.0f || b.sinceFired < dt * 1.5f)
            {
                was[k] = b.up;
                since[k] = 0.0f;
            }
            if (since[k] < STUCK_AFTER)
                continue;
            since[k] = 0.0f;
            log("stuck: " + (b.person ? NAMES[b.seat] : "a " + KIND_NAMES[b.kind] + " in wave " + wave) + ", " +
                walk(b.up, match.player.up) + " m away, at " + clock);
        }
    }

    private void time(Survival@ match, float dt)
    {
        if (match.wave != wave)
        {
            wave = match.wave;
            lasted = 0.0f;
            hurts = match.player.hurts;
        }
        bool fighting = match.machines.length() > 0;
        if (!fighting && whom.length() > 0)
            log("trial: wave " + wave + " took " + lasted + " s and hurt " + (match.player.hurts - hurts) + ", at " + clock);
        if (fighting)
            lasted += dt;
    }
}
