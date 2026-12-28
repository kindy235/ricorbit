// Six on one moon, and forty-eight rounds between them that nobody can add to.
//
// Two rules are there for the rounds that go round. One that comes from beyond the
// horizon is worth two, or whoever shoots straight has no use for the moon; and
// whoever leads stands under a light seen from there, so there is somewhere to send it.

const array<string> NAMES = {"YOU", "VESTA", "PALLAS", "JUNO", "CERES", "HYGIEA"};

// What a hit is worth, with a round that flew so far along the ground.
int worth(bool own, float flown) { return own ? -1 : flown > BEYOND ? FAR_POINTS : NEAR_POINTS; }

class Fighter
{
    Body@ body;
    Duellist@ brain;        // none for whoever plays from the keys
    int points = 0;
    int hits = 0;           // of somebody else
    int far = 0;            // of those, from beyond the horizon
    int own = 0;            // of oneself
    int caught = 0;
    int downs = 0;
    float farthest = 0.0f;  // that a round of theirs flew to a hit
    float away = 0.0f;      // until it is back, once down

    string name { get const { return NAMES[body.seat]; } }
}

class Deathmatch : Match
{
    Fighter@[] fighters;    // by seat, the player first
    Fighter@[] order;       // by points, and of two with as many whoever had them first
    float left = MATCH_LASTS;
    bool still = false;     // nobody but the player moves, for the checks
    private Fighter@ lit;   // who had the light last
    private Random dice;

    // `byItself` when nobody plays, and the player's seat has a brain too.
    void begin(uint seed, bool byItself, float hour = 0.0f)
    {
        rounds.closed = true;
        rounds.clear();
        rounds.moon.begin(hour);
        dice = Random(seed);
        for (int i = 0; i < FIGHTERS; ++i)
        {
            Fighter f;
            @f.body = made(PERSON, vec3(0, -1, 0), vec3(0, 0, 1));
            f.body.seat = i;
            f.body.gun = ROUNDS_EACH;
            if (i > 0)
                stand(f.body);
            if (i > 0 || byItself)
                @f.brain = Duellist(f.body, uint(dice.range(1, 1000000000)));
            fighters.insertLast(f);
            order.insertLast(f);
            bodies.insertLast(f.body);
        }
        @player = bodies[0];
        player.pitch = -0.2f;
        events.add(RUN_BEGAN, player.up, player);
        log("match: seed " + seed + ", " + FIGHTERS + " with " + ROUNDS_EACH + " rounds each, to " + POINTS_TO_WIN + " points or " + MATCH_LASTS + " s");
    }

    // Who has the light over them: nobody before the first point.
    Fighter@ leader() { return order[0].points > 0 ? order[0] : null; }

    void step(Command@ asked, float dt) override
    {
        if (over)
            overFor += dt;
        else
            left -= dt;
        uint first = events.list.length();
        rounds.moon.shine(dt);
        for (uint i = 0; i < fighters.length(); ++i)
        {
            Fighter@ f = fighters[i];
            if (f.body.health <= 0)
            {
                f.away -= dt;
                if (f.away <= 0.0f && !over)
                    comeBack(f);
                continue;
            }
            Command c;
            if (over || (still && i > 0))
                act(f.body, c, dt);
            else if (f.brain is null)
                act(f.body, asked, dt);
            else
            {
                f.brain.decide(c, this, dt);
                act(f.body, c, dt);
            }
            for (uint k = 0; k < i; ++k)
                if (fighters[k].body.health > 0)
                    f.body.keepOff(fighters[k].body.up, GIRTH);
            rounds.moon.keepOut(f.body);
        }
        rounds.step(dt, bodies, events);
        if (over)
            return;
        for (uint i = first, last = events.list.length(); i < last && !over; ++i)
            count(events.list[i]);
        if (!over && left <= 0.0f)
            end();
    }

    private void count(Event@ e)
    {
        if (e.what == CAUGHT)
        {
            fighters[e.who.seat].caught += 1;
            log("caught: " + NAMES[e.who.seat] + " has " + (e.who is e.by ? "their own" : NAMES[e.by.seat] + "'s") + ", gun " + e.who.gun);
        }
        if (e.what != STRUCK && e.what != DIED)
            return;
        Fighter@ hit = fighters[e.who.seat];
        Fighter@ by = fighters[e.by.seat];
        int won = worth(hit is by, e.amount);
        if (hit is by)
            by.own += 1;
        else
        {
            by.hits += 1;
            by.far += won == FAR_POINTS ? 1 : 0;
            by.farthest = math::max(by.farthest, e.amount);
        }
        by.points += won;
        log("hit: " + hit.name + " by " + by.name + " from " + e.amount + " m, " + won + " to make " + by.points + ", health " + e.who.health);
        events.add(SCORED, e.at, by.body, hit.body, e.amount);
        rank(by);
        if (e.what == DIED)
            fall(hit);
        if (by.points >= POINTS_TO_WIN)
            end();
    }

    // Past those with fewer points, or behind those with more, and no further: whoever
    // had as many first stays ahead.
    private void rank(Fighter@ f)
    {
        int i = order.findByRef(f);
        for (; i > 0 && order[i - 1].points < f.points; --i)
            swap(i, i - 1);
        for (; i + 1 < int(order.length()) && order[i + 1].points > f.points; ++i)
            swap(i, i + 1);
        if (leader() is lit)
            return;
        @lit = leader();
        if (lit is null)
            return;
        events.add(LED, lit.body.up, lit.body);
        log("leads: " + lit.name + " with " + lit.points);
    }

    private void swap(int a, int b)
    {
        Fighter@ one = order[a];
        @order[a] = order[b];
        @order[b] = one;
    }

    private void fall(Fighter@ f)
    {
        f.downs += 1;
        f.away = DOWN_FOR;
        int fell = rounds.drop(f.body, KEPT_WHEN_DOWN);
        bodies.removeAt(uint(bodies.findByRef(f.body)));
        log("down: " + f.name + ", and " + fell + " rounds fell");
        tally();
    }

    private void comeBack(Fighter@ f)
    {
        f.body.gun += rounds.recall(ROUNDS_EACH - f.body.gun, bodies);
        float off = stand(f.body);
        bodies.insertLast(f.body);
        events.add(RETURNED, f.body.up, f.body);
        log("back: " + f.name + " with " + f.body.gun + ", " + off + " m from anybody");
        tally();
    }

    // The furthest from everybody of a few places, out of any hole, and facing whoever is
    // nearest, over the horizon: how far off that is.
    private float stand(Body@ b)
    {
        vec3 best = -b.up;
        float most = -1.0f;
        Body@ near = null;
        for (int i = 0; i < 12; ++i)
        {
            vec3 up = vec3(dice.range(-1.0f, 1.0f), dice.range(-1.0f, 1.0f), dice.range(-1.0f, 1.0f)).normalized();
            if (up.length() < 0.5f || ground(up) < IN_A_HOLE)
                continue;
            Body@ nearest = null;
            float least = 1000.0f;
            for (uint k = 0; k < bodies.length(); ++k)
            {
                float far = walk(up, bodies[k].up);
                if (bodies[k] is b || far >= least)
                    continue;
                least = far;
                @nearest = bodies[k];
            }
            if (least <= most)
                continue;
            most = least;
            best = up;
            @near = nearest;
        }
        vec3 way = near is null ? anyWay(best) : bearing(best, near.up);
        b.appear(best, way.length() > 0.5f ? way : anyWay(best));
        rounds.moon.keepOut(b);
        return most;
    }

    // There are as many rounds as there were, wherever they are.
    private void tally()
    {
        int there = rounds.abroad();
        for (uint i = 0; i < fighters.length(); ++i)
            there += fighters[i].body.gun;
        if (there != FIGHTERS * ROUNDS_EACH)
            log("rounds: " + there + ", where there were " + FIGHTERS * ROUNDS_EACH);
    }

    private void end()
    {
        over = true;
        tally();
        events.add(MATCH_OVER, player.up, order[0].body);
        log("match: over after " + (MATCH_LASTS - math::max(0.0f, left)) + " s, won by " + order[0].name + " with " + order[0].points);
        for (uint i = 0; i < order.length(); ++i)
        {
            Fighter@ f = order[i];
            log("stood: " + f.name + " " + f.points + " points, " + f.hits + " hits, " + f.far + " far, " + f.own + " own, " + f.caught + " caught, " +
                f.downs + " down, farthest " + f.farthest);
        }
    }
}
