// Plays a deathmatch as a person does, through the same Command. It goes by what it can
// see from where it stands, a shot it hears, and the lights that stand over the
// horizon: a round's, and that of whoever leads.
class Duellist : Rival
{
    private Body@ me;
    private float reacts;
    private float catches;          // how often it puts a hand out where it could duck
    private float keeps;
    private float clock = 0.0f;
    private float untilLook = 0.0f;
    private float untilTurn = 0.0f;
    private float side = 1.0f;
    private float[] watched;        // how long it has had each of the others in sight
    private int mark = -1;          // whom it fights
    private vec3 trail;             // where it last saw or heard somebody
    private float trailed = -100.0f;
    private Round@ lying;           // the nearest on the ground
    private vec3 goal;              // where it wanders to
    private float wandered = 1000.0f;
    // For each round: when it will be here, what it does about it, and how long before
    // that the hand goes out.
    private float[] due;
    private bool[] grabs;
    private float[] early;
    private uint beat = 0;

    Duellist(Body@ who, uint seed)
    {
        super(seed);
        @me = who;
        straysAside = FOE_STRAYS[me.seat];
        straysUp = 0.5f * straysAside;
        reacts = FOE_REACTS[me.seat];
        catches = FOE_CATCHES[me.seat];
        keeps = FOE_KEEPS[me.seat];
        watched.resize(FIGHTERS);
        due.resize(ROUND_SLOTS);
        grabs.resize(ROUND_SLOTS);
        early.resize(ROUND_SLOTS);
        beat = seed % HEEDS_EACH;
    }

    void decide(Command@ c, Deathmatch@ match, float dt)
    {
        Moon@ moon = match.rounds.moon;
        clock += dt;
        untilLook -= dt;
        if (untilLook <= 0.0f)
        {
            untilLook = LOOKS_EVERY;
            look(match);
        }
        untilTurn -= dt;
        if (untilTurn <= 0.0f)
        {
            untilTurn = dice.range(0.5f, 1.6f);
            side = -side;
        }
        vec3 way = mark >= 0 ? fight(c, match.fighters[mark].body, moon, dt) : seek(c, match, dt);
        way = moon.round(me.up, mind(c, match.rounds, way, dt));
        if (way.length() > 1.0f)
            way = way.normalized();
        c.move = vec2(dot(way, me.right()), dot(way, me.ahead));
    }

    // -- What it knows -----------------------------------------------------------

    private void look(Deathmatch@ match)
    {
        int was = mark;
        float least = 1000.0f;
        mark = -1;
        for (uint i = 0; i < match.fighters.length(); ++i)
        {
            Body@ b = match.fighters[i].body;
            if (b is me)
                continue;
            if (b.health <= 0 || !sees(b, match.rounds.moon))
            {
                watched[i] = 0.0f;
                if (b.health > 0 && b.sinceFired < LOOKS_EVERY && walk(me.up, b.up) < FOE_HEARS)
                    follow(b.up);
                continue;
            }
            watched[i] += LOOKS_EVERY;
            if (watched[i] < reacts)
                continue;
            float far = walk(me.up, b.up) * (int(i) == was ? 0.7f : 1.0f);
            if (far >= least)
                continue;
            least = far;
            mark = int(i);
        }
        if (mark >= 0)
            follow(match.fighters[mark].body.up);
        @lying = me.gun < me.holds ? match.rounds.lyingNear(me.up, me.up, 0.0f) : null;
    }

    private void follow(const vec3 &in at)
    {
        trail = at;
        trailed = clock;
    }

    // Before it, in the light or near enough, and with nothing between. Steps are heard
    // from any side.
    private bool sees(Body@ b, Moon@ moon)
    {
        return (walk(me.up, b.up) < 4.0f || dot((b.chest() - me.eye()).normalized(), me.look()) > 0.5f) && moon.shows(b, me, FOE_SEES);
    }

    // -- Where it goes, and what it fires at ---------------------------------------

    // Goes round whom it fights, as near as it likes to be, by way of what lies about.
    private vec3 fight(Command@ c, Body@ foe, Moon@ moon, float dt)
    {
        float far = walk(me.up, foe.up);
        vec3 toward = bearing(me.up, foe.up);
        engage(c, me, foe, far, moon, dt);
        if (c.fire)
            rests = dice.range(0.45f, 1.1f);
        float off = lying is null ? 1000.0f : walk(me.up, lying.at.normalized());
        if (me.gun < 3 && off < (me.gun == 0 ? 1000.0f : 12.0f))
            return bearing(me.up, lying.at.normalized()) + cross(toward, me.up) * (0.4f * side);
        return cross(toward, me.up) * side + toward * math::clamp((far - keeps) / 5.0f, -0.9f, 0.9f);
    }

    private vec3 seek(Command@ c, Deathmatch@ match, float dt)
    {
        Fighter@ lead = match.leader();
        Body@ lit = lead is null || lead.body is me || lead.body.health <= 0 ? null : lead.body;
        float high = lit is null ? 1000.0f : walk(me.up, lit.up);
        vec3 way;
        float gone = walk(me.up, trail);
        if (clock - trailed < FOE_RECALLS && me.gun > 0)
        {
            // Where a shot was heard over the horizon, one goes back along the ground.
            if (gone > 0.7f * FOE_SEES && me.gun > 3 && lob(c, trail, gone, match.rounds.moon, dt))
                return cross(bearing(me.up, trail), me.up) * (0.5f * side);
            way = bearing(me.up, trail);
        }
        else if (lying !is null && walk(me.up, lying.at.normalized()) < (me.gun < 4 ? 1000.0f : 15.0f))
            way = bearing(me.up, lying.at.normalized());
        else if (high < LEAD_SEEN && me.gun > 0)
        {
            if (high > 0.5f * FOE_SEES && me.gun > 2 && lob(c, (lit.up * RADIUS + lit.velocity * (high / me.roundSpeed)).normalized(), high, match.rounds.moon, dt))
                return cross(bearing(me.up, lit.up), me.up) * (0.5f * side);
            way = bearing(me.up, lit.up);
        }
        else
            way = wander(dt);
        if (way.length() > 0.5f)
            face(c, me, way, 0.0f, dt);
        return way;
    }

    // Level at a place over the horizon, and the ground bends the rest. False where
    // something stands in the way, or from down a hole.
    private bool lob(Command@ c, const vec3 &in at, float far, Moon@ moon, float dt)
    {
        vec3 way = bearing(me.up, at);
        if (me.height < IN_A_HOLE)
            return false;
        face(c, me, way, 0.0f, dt);
        if (me.sinceFired < rests || math::abs(math::atan2(dot(way, me.right()), dot(way, me.ahead))) > 0.02f || math::abs(me.pitch) > 0.02f)
            return true;
        Stone@ by;
        if (moon.ahead(me.up, way, far / RADIUS, by) < far / RADIUS)
            return false;
        c.turn += dice.range(-0.3f, 0.3f) * straysAside;
        c.fire = true;
        rests = dice.range(0.45f, 1.1f);
        return true;
    }

    // Somewhere ahead, and somewhere else once it is there.
    private vec3 wander(float dt)
    {
        wandered += dt;
        if (wandered > 10.0f || walk(me.up, goal) < 4.0f)
        {
            wandered = 0.0f;
            float angle = dice.range(-0.9f, 0.9f);
            goal = rolled(me.up, me.ahead * math::cos(angle) + me.right() * math::sin(angle), dice.range(30.0f, 60.0f) / RADIUS) * me.up;
        }
        return bearing(me.up, goal);
    }

    // -- What comes at it ----------------------------------------------------------

    // Ducks under a round, steps out of its way, or turns to it with a hand out.
    // Returns where to go, which is `way` when nothing comes.
    private vec3 mind(Command@ c, Rounds@ rounds, vec3 way, float dt)
    {
        beat = (beat + 1) % HEEDS_EACH;
        for (uint i = beat; i < rounds.all.length(); i += HEEDS_EACH)
            weigh(i, rounds.all[i], rounds);
        Round@ taken = null;
        float soonest = 100.0f, hand = 0.0f;
        for (uint i = 0; i < due.length(); ++i)
        {
            float left = due[i] - clock;
            if (left < 0.0f)
                continue;
            Round@ r = rounds.all[i];
            if (!r.flying())
            {
                due[i] = 0.0f;
                continue;
            }
            if (grabs[i])
            {
                if (left >= soonest)
                    continue;
                soonest = left;
                hand = early[i];
                @taken = r;
            }
            else if (r.flight == STRAIGHT)
            {
                vec3 aside = alongGround(me.chest() - r.at - r.way * dot(me.chest() - r.at, r.way), me.up);
                way = aside.length() > 0.05f ? aside.normalized() : me.right();
            }
            else if (left < 0.5f)
                c.crouch = true;
        }
        if (taken is null)
            return way;
        vec3 to = (taken.at - me.eye()).normalized();
        vec3 along = alongGround(to, me.up).normalized();
        if (along.length() > 0.5f)
            face(c, me, along, math::asin(math::clamp(dot(to, me.up), -1.0f, 1.0f)), dt);
        c.fire = false;
        bool facing = dot(to, me.look()) > CATCH_FACING + 0.1f;
        if (facing && soonest < hand)
            c.grasp = true;
        // Not round to it in time.
        else if (!facing && soonest < 0.15f && taken.flight == ORBITING)
            c.crouch = true;
        return vec3(0);
    }

    // When a round will be here, and once for each time it comes, what to do about it.
    private void weigh(uint i, Round@ r, Rounds@ rounds)
    {
        float in_ = -1.0f;
        if (r.flight == ORBITING && !me.under(r.height))
            in_ = rounds.passes(r, me.up, 1.1f, FOE_WARNED);
        else if (r.flight == STRAIGHT && !(r.owner is me))
        {
            vec3 to = me.chest() - r.at;
            float ahead = dot(to, r.way);
            if (ahead > 0.0f && ahead < 0.45f * r.speed && (to - r.way * ahead).length() < 1.2f)
                in_ = ahead / r.speed;
        }
        if (in_ < 0.0f)
        {
            due[i] = 0.0f;
            return;
        }
        float before = judged[i];
        heed(i, r, me);
        if (judged[i] != before)
        {
            // Too late to do anything about, or not noticed for whom it fights.
            if (in_ < FOE_STARTS || (mark >= 0 && r.flight == ORBITING && !dice.chance(FOE_BUSY)))
                heeds[i] = false;
            grabs[i] = me.gun < me.holds && dice.chance(catches);
            early[i] = dice.range(0.04f, 0.36f);
        }
        due[i] = heeds[i] ? clock + in_ : 0.0f;
    }
}
