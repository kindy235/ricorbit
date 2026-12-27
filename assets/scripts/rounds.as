enum Flight { SPARE, STRAIGHT, ORBITING, LYING, CARRIED }

// A round is where and how it was fired; everything after follows from that.
// It flies dead straight while it nears the moon, so it goes where the gun was
// pointed, and from its nearest point on it follows the ground round, drawn
// little by little to one height.
class Round
{
    Flight flight = SPARE;
    Body@ owner;
    Body@ carrier;          // the magpie that has it
    bool low = false;       // at the knee, all the way round
    vec3 at;
    vec3 way;               // unit: through space while straight, then along the ground
    float speed = 0.0f;
    float run = 0.0f;       // along the ground, once orbiting
    float height = 0.0f;
    float rise = 0.0f;
    float age = 0.0f;
    float turned = 0.0f;    // radians round the moon so far
    int laps = 0;
    vec3 firedFrom;         // the place on the ground
    float firedAt = 0.0f;

    bool flying() { return flight == STRAIGHT || flight == ORBITING; }

    void fire(Body@ by, const vec3 &in from, const vec3 &in along, float pace)
    {
        @owner = by;
        at = from;
        way = along.normalized();
        speed = pace;
        low = by.low;
        age = 0.0f;
        turned = 0.0f;
        laps = 0;
        firedFrom = from.normalized();
        flight = STRAIGHT;
        if (dot(way, firedFrom) >= 0.0f)
            settle(by.ahead);
    }

    // Past its nearest point: from here on it goes round.
    private void settle(const vec3 &in otherwise)
    {
        vec3 up = at.normalized();
        height = at.length() - RADIUS;
        rise = speed * dot(way, up);
        vec3 flat = alongGround(way, up);
        run = speed * flat.length();
        way = flat.length() > 0.01f ? flat.normalized() : alongGround(otherwise, up).normalized();
        flight = ORBITING;
    }

    // Off a stone, with this much of the frame's way still to go.
    void glance(const vec3 &in off, float left)
    {
        way = way - off * (2.0f * dot(way, off));
        at = at + way * left + off * 0.01f;
        if (flight != ORBITING)
            return;
        vec3 up = at.normalized();
        way = alongGround(way, up).normalized();
        at = up * (RADIUS + height);
    }

    void land()
    {
        lie(at.normalized());
        age = 0.0f;
    }

    void lie(const vec3 &in up)
    {
        at = up * (RADIUS + ground(up) + ROUND_SIZE);
        flight = LYING;
    }

    void step(float dt)
    {
        age += dt;
        vec3 before = at.normalized();
        if (flight == STRAIGHT)
        {
            at = at + way * (speed * dt);
            if (dot(way, at.normalized()) >= 0.0f)
                settle(way);
        }
        else if (flight == ORBITING)
        {
            rise += (-SETTLE * SETTLE * (height - (low ? KNEE : ORBIT_HEIGHT)) - 2.0f * SETTLE * rise) * dt;
            height += rise * dt;
            run += (speed - run) * ease(1.0f, dt);
            quat turn = rolled(before, way, run * dt / (RADIUS + height));
            vec3 up = (turn * before).normalized();
            way = alongGround(turn * way, up).normalized();
            at = up * (RADIUS + height);
        }
        turned += math::asin(math::clamp(cross(before, at.normalized()).length(), 0.0f, 1.0f));
    }
}

// Every round there is. The player's are never destroyed: each is in the gun,
// in the air or on the ground.
class Rounds
{
    Round@[] all;
    Moon moon;
    private float clock = 0.0f;

    Rounds()
    {
        for (int i = 0; i < ROUND_SLOTS; ++i)
            all.insertLast(Round());
    }

    void clear()
    {
        for (uint i = 0; i < all.length(); ++i)
            all[i].flight = SPARE;
    }

    bool fire(Body@ by, const vec3 &in along, Events@ events)
    {
        int from = by.person ? 0 : PLAYER_SLOTS;
        int to = by.person ? PLAYER_SLOTS : ROUND_SLOTS;
        int slot = -1;
        for (int i = from; i < to; ++i)
        {
            if (all[i].flight == SPARE)
            {
                slot = i;
                break;
            }
            // With the sky full, a machine's oldest gives way to its newest: one
            // that warned and did not fire would look broken.
            if (!by.person && (slot < 0 || all[i].age > all[slot].age))
                slot = i;
        }
        if (slot < 0)
            return false;
        all[slot].fire(by, by.muzzle(), along, by.roundSpeed);
        all[slot].firedAt = clock;
        events.add(FIRED, all[slot].at, by, by);
        return true;
    }

    void step(float dt, Body@[]@ bodies, Events@ events)
    {
        clock += dt;
        for (uint i = 0; i < all.length(); ++i)
        {
            Round@ r = all[i];
            if (r.flight == LYING)
            {
                fetch(r, bodies, events);
                // Craters gather what falls in them.
                vec3 up = r.at.normalized();
                if (r.flight == LYING && craterAt(up) >= 0)
                    r.lie(rolledDown(up, ROLL * dt));
            }
            if (!r.flying())
                continue;
            vec3 from = r.at, off;
            r.step(dt);
            float far = moon.meets(from, r.at, ROUND_SIZE, off);
            if (far <= 1.0f)
            {
                vec3 whole = r.at - from;
                r.at = from + whole * far;
                if (meet(r, from, bodies, events))
                    continue;
                from = r.at;
                events.add(TURNED, r.at, null, r.owner);
                if (r.owner.person)
                    log("turned: by a stone after " + (clock - r.firedAt) + " s");
                r.glance(off, whole.length() * (1.0f - far));
            }
            // Up to the ground, and no further: what is behind a wall is not hit.
            float down = grounded(from, r.at);
            r.at = from + (r.at - from) * math::min(1.0f, down);
            if (meet(r, from, bodies, events))
                continue;
            if (down <= 1.0f || stopped(from, r.at))
            {
                events.add(LANDED, r.at, null, r.owner);
                spend(r);
            }
            else if (r.turned >= 2.0f * math::PI * (r.laps + 1))
            {
                r.laps += 1;
                events.add(LAPPED, r.at, null, r.owner, walk(r.at.normalized(), r.firedFrom));
                if (r.owner.person)
                    log("lap " + r.laps + ": after " + (clock - r.firedAt) + " s, " +
                        walk(r.at.normalized(), r.firedFrom) + " from where it was fired, at " + r.height);
                // Or a gun emptied at the sky leaves nothing to do but wait.
                if (r.owner.person && r.laps >= TIRES_AFTER)
                {
                    events.add(LANDED, r.at, null, r.owner);
                    r.land();
                }
            }
            else if (!r.owner.person && r.age > MACHINE_ROUND_LASTS)
                r.flight = SPARE;
        }
    }

    // How far along from -> to the ground is met, from 0 to 1, or 2 where it is not.
    // In short pieces, since a slow frame's flight is longer than a crater's wall.
    private float grounded(const vec3 &in from, const vec3 &in to)
    {
        const float over = RADIUS + ROUND_SIZE;
        if (math::min(from.length(), to.length()) > over + RIM)
            return 2.0f;
        int pieces = 1 + int((to - from).length() / 0.3f);
        float before = math::max(0.0f, from.length() - over - ground(from.normalized()));
        for (int i = 1; i <= pieces; ++i)
        {
            vec3 p = from + (to - from) * (float(i) / pieces);
            float high = p.length() - over - ground(p.normalized());
            if (high <= 0.0f)
                return (i - 1 + (before > 0.0f ? before / (before - high) : 0.0f)) / pieces;
            before = high;
        }
        return 2.0f;
    }

    private bool stopped(const vec3 &in from, const vec3 &in to)
    {
        if (to.length() > RADIUS + POST_TALL)
            return false;
        int[]@ near = moon.postsNear.to(to.normalized());
        for (uint i = 0; i < near.length(); ++i)
        {
            vec3 p = moon.posts[near[i]] * to.length();
            if ((from + (to - from) * nearestOn(p, from, to) - p).length() < POST_GIRTH)
                return true;
        }
        return false;
    }

    // The nearest to `from` that lies where a player at `off` is not within `shy` of it.
    Round@ lyingNear(const vec3 &in from, const vec3 &in off, float shy)
    {
        Round@ found = null;
        float most = -1.0f;
        for (uint i = 0; i < all.length(); ++i)
        {
            if (all[i].flight != LYING)
                continue;
            vec3 up = all[i].at.normalized();
            float near = dot(up, from);
            if (near <= most || walk(up, off) < shy)
                continue;
            most = near;
            @found = all[i];
        }
        return found;
    }

    // When `r` will pass within `reach` of a place on the ground, in seconds, or
    // -1 if not within `soon`. An orbit is a circle about the middle, and a stone
    // turns it as a mirror would, so this is exact.
    float passes(Round@ r, const vec3 &in place, float reach, float soon)
    {
        if (r.flight != ORBITING || r.run <= 0.0f)
            return -1.0f;
        float pace = r.run / (RADIUS + r.height), gone = 0.0f, most = soon * pace;
        vec3 up = r.at.normalized(), way = r.way;
        if (dot(up, place) < math::cos(math::min(math::PI, most + reach / RADIUS)))
            return -1.0f;           // too far off, whichever way it goes
        for (int leg = 0; leg < 3; ++leg)
        {
            Stone@ by;
            float wall = moon.ahead(up, way, most - gone, by);
            if (math::abs(dot(place, cross(up, way))) * RADIUS <= reach)
            {
                float angle = math::atan2(dot(place, way), dot(place, up));
                if (angle >= 0.0f && angle <= wall && gone + angle <= most)
                    return (gone + angle) / pace;
            }
            if (by is null || gone + wall > most)
                return -1.0f;
            vec3 there = up * math::cos(wall) + way * math::sin(wall);
            way = way * math::cos(wall) - up * math::sin(wall);
            way = way - by.face * (2.0f * dot(way, by.face));
            up = there;
            gone += wall;
        }
        return -1.0f;
    }

    // A round has done what it will do: the player's waits on the ground.
    private void spend(Round@ r)
    {
        if (r.owner.person)
            r.land();
        else
            r.flight = SPARE;
    }

    private bool meet(Round@ r, const vec3 &in from, Body@[]@ bodies, Events@ events)
    {
        for (uint i = 0; i < bodies.length(); ++i)
        {
            Body@ b = bodies[i];
            if (b.health <= 0 || (r.owner is b && r.age < OWN_GRACE))
                continue;
            vec3 chest = b.chest();
            float t = nearestOn(chest, from, r.at);
            vec3 nearest = from + (r.at - from) * t;
            if (b.reachesFor(nearest, from))
            {
                if (b.gun < b.holds)
                    b.gun += 1;
                b.sinceGrasp = CATCH_AGAIN;     // a catch that lands may be followed at once
                events.add(CAUGHT, nearest, b, r.owner);
                r.flight = SPARE;
                if (b.person)
                    log("caught: " + (r.owner is b ? "their own" : "a machine's") + " after " + r.age + " s, gun " + b.gun);
                return true;
            }
            float missed = b.missedBy(from, r.at);
            // Six seconds after it was aimed, and at something that walks: a shot
            // the game is about should not miss by a hand. What is lower than an
            // orbit it still passes over.
            if (r.owner.person && !b.person && r.turned > math::PI && b.stands > ORBIT_HEIGHT)
                missed -= HELPED;
            if (missed <= 0.0f && b.safe <= 0.0f)
            {
                if (b.shielded && dot(r.way, b.ahead) < -SHIELD_FACING)
                {
                    events.add(STOPPED, nearest, b, r.owner);
                    if (r.owner.person)
                        log("stopped: by a shield after " + r.age + " s");
                    spend(r);
                    return true;
                }
                b.hurt(r.owner, r.way * r.speed);
                if (b.person)
                    log("hurt: by " + (r.owner is b ? "their own" : "a " + KIND_NAMES[r.owner.kind] + "'s") + " after " + r.age + " s, health " + b.health);
                events.add(b.health > 0 ? STRUCK : DIED, nearest, b, r.owner);
                spend(r);
                return true;
            }
            if (b.person && t > 0.0f && t < 1.0f && missed < 2.5f)
                events.add(PASSED, nearest, b, r.owner, missed);
        }
        return false;
    }

    private void fetch(Round@ r, Body@[]@ bodies, Events@ events)
    {
        for (uint i = 0; i < bodies.length(); ++i)
        {
            Body@ b = bodies[i];
            if (b.health <= 0 || b.gun >= b.holds || (r.at - b.at(0.0f)).length() > FETCH_REACH)
                continue;
            b.gun += 1;
            if (b.person)
            {
                r.flight = SPARE;
                events.add(FETCHED, r.at, b, b);
                return;
            }
            r.flight = CARRIED;
            @r.carrier = b;
            b.speed = MAGPIE_RUN - MAGPIE_LADEN * b.gun;
            events.add(TAKEN, r.at, b, r.owner);
            log("taken: a magpie has " + b.gun);
            return;
        }
    }

    // What `of` was carrying: into the gun of whoever took it by hand, as far as
    // there is room, and the rest on the ground round where it broke.
    void spill(Body@ of, Body@ hand, Events@ events)
    {
        int fell = 0;
        vec3 first = anyWay(of.up);
        for (uint i = 0; i < all.length(); ++i)
        {
            Round@ r = all[i];
            if (r.flight != CARRIED || !(r.carrier is of))
                continue;
            @r.carrier = null;
            if (hand !is null && hand.gun < hand.holds)
            {
                hand.gun += 1;
                r.flight = SPARE;
                events.add(FETCHED, of.chest(), hand, hand);
                continue;
            }
            vec3 way = quat(2.4f * fell, of.up) * first;
            r.at = rolled(of.up, way, (0.5f + 0.25f * fell) / RADIUS) * of.up;
            r.land();
            ++fell;
        }
    }
}
