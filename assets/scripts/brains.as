// Who decides. Each fills in a Command, and none touches a rule.
class Person
{
    private InputAction move = input::action("move");
    private InputAction look = input::action("look");
    private InputAction jump = input::action("jump");
    private InputAction crouch = input::action("crouch");
    private InputAction fire = input::action("fire");
    private InputAction grasp = input::action("catch");

    void decide(Command@ c, Settings@ settings)
    {
        float by = RADIANS_PER_PIXEL * settings.look;
        c.move = vec2(move.vector.x, -move.vector.y);
        c.turn = look.vector.x * by;
        c.tilt = look.vector.y * (settings.upsideDown ? by : -by);
        c.jump = jump.wasPressed();
        c.crouch = crouch.isDown();
        c.fire = fire.wasPressed();
        c.grasp = grasp.wasPressed();
    }
}

// A machine's. Each kind has a way of its own, and asks for an answer that the
// others do not: docs/DESIGN.md has which.
class Machine
{
    Body@ body;
    bool asleep = false;            // stands where it was put, for the checks
    private float side = 1.0f;
    private float untilTurn = 0.0f;
    private float rests = 0.0f;
    private float charged = 0.0f;
    private float age = 0.0f;
    private Random dice;
    // Where the player is from here, this frame.
    private float far = 0.0f;
    private vec3 toward;
    private float off = 0.0f;       // radians to the right
    private float sees = 0.0f;      // as far as this, of the way it could in the light: 0 behind something
    private float untilLook = 0.0f;

    Machine(Body@ of, uint seed)
    {
        @body = of;
        dice = Random(seed);
        side = dice.chance(0.5f) ? -1.0f : 1.0f;
        rests = dice.range(0.4f, MACHINE_RESTS);
    }

    // `keen` is 0 in the first waves and grows to 1.
    void decide(Command@ c, Body@ prey, Rounds@ rounds, float keen, float dt, Events@ events)
    {
        if (asleep)
            return;
        age += dt;
        rests -= dt;
        far = walk(body.up, prey.up);
        toward = bearing(body.up, prey.up);
        if (toward.length() < 0.5f)
            toward = body.ahead;
        untilTurn -= dt;
        if (untilTurn <= 0.0f)
        {
            side = -side;
            untilTurn = dice.range(1.5f, 4.0f);
        }
        untilLook -= dt;
        if (untilLook <= 0.0f)
        {
            untilLook = 0.2f;
            seek(prey, rounds.moon);
        }
        switch (body.kind)
        {
        case WALKER: comeOn(c, prey, rounds, keen, dt, events); break;
        case TICK: pounce(c, prey, rounds, dt, events); break;
        case SCYTHE: mow(c, prey, rounds, keen, dt, events); break;
        case MAGPIE: steal(c, prey, rounds, dt); break;
        default: circle(c, prey, rounds, keen, dt, events);
        }
    }

    // A stone or a rim between hides somebody, and the dark half does, until they
    // fire. A scythe needs no sight of whom it fires at, but to be out of a hole.
    private void seek(Body@ prey, Moon@ moon)
    {
        sees = prey.sinceFired > SHOWN_FOR && moon.dark(prey.up) ? NIGHT_SIGHT : 1.0f;
        if (body.low ? body.height < IN_A_HOLE : far < MACHINE_SEES && !moon.clear(body.muzzle(), prey.mark()))
            sees = 0.0f;
    }

    // Keeps its distance, goes round, and warns before it fires.
    private void circle(Command@ c, Body@ prey, Rounds@ rounds, float keen, float dt, Events@ events)
    {
        aim(c, prey, keen, MACHINE_TURNS, dt);
        keepBetween(c, rounds, MACHINE_NEAR, MACHINE_FAR, MACHINE_SEES);
        shoot(c, prey, far < MACHINE_SEES * sees, MACHINE_CHARGE, keen, dt, events);
    }

    // Straight on, behind its shield.
    private void comeOn(Command@ c, Body@ prey, Rounds@ rounds, float keen, float dt, Events@ events)
    {
        aim(c, prey, keen, WALKER_TURNS, dt);
        if (far > WALKER_NEAR)
            go(c, toward, rounds);
        shoot(c, prey, far < MACHINE_SEES * sees, MACHINE_CHARGE, keen, dt, events);
    }

    // From over the horizon, along the ground.
    private void mow(Command@ c, Body@ prey, Rounds@ rounds, float keen, float dt, Events@ events)
    {
        aim(c, prey, keen, MACHINE_TURNS, dt);
        c.tilt = -body.pitch;
        keepBetween(c, rounds, SCYTHE_NEAR, SCYTHE_FAR, SCYTHE_SEES);
        shoot(c, prey, far < SCYTHE_SEES * sees, SCYTHE_CHARGE, keen, dt, events);
    }

    // Runs at the player, this way and that, gathers itself and leaps.
    private void pounce(Command@ c, Body@ prey, Rounds@ rounds, float dt, Events@ events)
    {
        if (!body.standing())
        {
            c.move = vec2(0.0f, 1.0f);
            return;
        }
        turn(c, toward, MACHINE_TURNS * 2.0f * dt);
        if (charged > 0.0f)
        {
            charged += dt;
            body.warning = math::min(1.0f, charged / TICK_GATHERS);
            if (charged < TICK_GATHERS)
                return;
            charged = 0.0f;
            body.warning = 0.0f;
            rests = TICK_RESTS;
            c.jump = true;
            return;
        }
        if (rests > 0.0f && body.sinceLeapt < TICK_RESTS + 1.0f)
            return;
        if (far < TICK_NEAR && math::abs(off) < 0.2f && prey.health > 0)
        {
            charged = dt;
            events.add(CHARGING, body.eye(), body);
            return;
        }
        if (far > 1.5f)
            go(c, toward + cross(toward, body.up) * (side * 0.5f * math::sin(age * 3.0f)), rounds);
    }

    // Goes for the nearest round on the ground that is not at the player's feet,
    // and away with what it has.
    private void steal(Command@ c, Body@ prey, Rounds@ rounds, float dt)
    {
        vec3 way = vec3(0);
        Round@ found = body.gun < body.holds ? rounds.lyingNear(body.up, prey.up, MAGPIE_SHY) : null;
        if (found !is null)
        {
            // Past the player, not through.
            way = bearing(body.up, found.at.normalized());
            if (far < MAGPIE_NEAR && dot(way, toward) > 0.0f)
                way = way - toward * (1.6f * (1.0f - far / MAGPIE_NEAR));
        }
        else if (body.gun > 0)
            way = far < MAGPIE_AWAY ? -toward : cross(toward, body.up) * (0.5f * side);
        else
        {
            keepBetween(c, rounds, MAGPIE_NEAR, MAGPIE_FAR, MACHINE_SEES);
            turn(c, toward, MACHINE_TURNS * dt);
            return;
        }
        if (way.length() > 0.1f)
        {
            turn(c, way, 2.0f * MACHINE_TURNS * dt);
            go(c, way.length() > 1.0f ? way.normalized() : way, rounds);
        }
    }

    // -- What they share --------------------------------------------------------

    private void turn(Command@ c, const vec3 &in to, float most)
    {
        off = math::atan2(dot(to, body.right()), dot(to, body.ahead));
        c.turn = math::clamp(off, -most, most);
    }

    // At the chest, or as much of somebody down a hole as shows, along the straight
    // line its round will fly. A keen one aims at where that will be by then.
    private void aim(Command@ c, Body@ prey, float keen, float turns, float dt)
    {
        vec3 at = prey.mark() + prey.velocity * (keen * far / body.roundSpeed);
        turn(c, keen > 0.0f ? bearing(body.up, at.normalized()) : toward, turns * dt);
        float want = math::asin(math::clamp(dot((at - body.eye()).normalized(), body.up), -1.0f, 1.0f));
        c.tilt = math::clamp(want - body.pitch, -MACHINE_TURNS * dt, MACHINE_TURNS * dt);
    }

    // Between `near` and `reach` of the player, and nearer if it has to be to see.
    private void keepBetween(Command@ c, Rounds@ rounds, float near, float reach, float sight)
    {
        reach = math::min(reach, 0.9f * sight * sees);
        near = math::min(near, 0.7f * reach);
        vec3 way = far > reach ? toward : far < near ? -toward : vec3(0);
        if (far < sight)
            way = way + cross(toward, body.up) * (side * 0.8f);
        go(c, way * (charged > 0.0f ? 0.35f : 1.0f), rounds);     // it steadies itself, which is when to shoot it
    }

    // Sets off along `way`, and round anything that stands in it.
    private void go(Command@ c, vec3 way, Rounds@ rounds)
    {
        way = rounds.moon.round(body.up, way);
        c.move = vec2(dot(way, body.right()), dot(way, body.ahead));
    }

    private void shoot(Command@ c, Body@ prey, bool seen, float charge, float keen, float dt, Events@ events)
    {
        seen = seen && math::abs(off) < 0.15f && prey.health > 0;
        if (charged <= 0.0f && (!seen || rests > 0.0f))
        {
            body.warning = 0.0f;
            return;
        }
        if (charged <= 0.0f)
            events.add(CHARGING, body.eye(), body);
        charged += dt;
        body.warning = math::min(1.0f, charged / charge);
        if (charged < charge)
            return;
        charged = 0.0f;
        body.warning = 0.0f;
        rests = MACHINE_RESTS * dice.range(0.8f, 1.3f) * (1.0f - 0.5f * keen);
        c.turn += dice.range(-MACHINE_STRAYS, MACHINE_STRAYS);
        if (!body.low)
            c.tilt += dice.range(-MACHINE_STRAYS, MACHINE_STRAYS) * 0.5f;
        c.fire = true;
    }
}
