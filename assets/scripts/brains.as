// Who decides. Each fills in a Command, and none touches a rule.
class Person
{
    private InputAction move = input::action("move");
    private InputAction look = input::action("look");
    private InputAction jump = input::action("jump");
    private InputAction crouch = input::action("crouch");
    private InputAction fire = input::action("fire");
    private InputAction grasp = input::action("catch");

    void decide(Command@ c)
    {
        c.move = vec2(move.vector.x, -move.vector.y);
        c.turn = look.vector.x * RADIANS_PER_PIXEL;
        c.tilt = -look.vector.y * RADIANS_PER_PIXEL;
        c.jump = jump.wasPressed();
        c.crouch = crouch.isDown();
        c.fire = fire.wasPressed();
        c.grasp = grasp.wasPressed();
    }
}

// Keeps its distance, circles, and warns before it fires. A walker comes straight
// on instead.
class Machine
{
    Body@ body;
    bool asleep = false;            // stands where it was put, for the checks
    private float side = 1.0f;
    private float untilTurn = 0.0f;
    private float rests = 0.0f;
    private float charged = 0.0f;
    private Random dice;

    Machine(Body@ of, uint seed)
    {
        @body = of;
        dice = Random(seed);
        side = dice.chance(0.5f) ? -1.0f : 1.0f;
        rests = dice.range(0.4f, MACHINE_RESTS);
    }

    void decide(Command@ c, Body@ prey, float dt, Events@ events)
    {
        if (asleep)
            return;
        float far = walk(body.up, prey.up);
        vec3 toward = bearing(body.up, prey.up);
        if (toward.length() < 0.5f)
            toward = body.ahead;
        float off = math::atan2(dot(toward, body.right()), dot(toward, body.ahead));
        float turns = (body.shielded ? WALKER_TURNS : MACHINE_TURNS) * dt;
        c.turn = math::clamp(off, -turns, turns);

        // It looks at the chest, along the straight line its round will fly.
        vec3 line = (prey.chest() - body.eye()).normalized();
        float want = math::asin(math::clamp(dot(line, body.up), -1.0f, 1.0f));
        c.tilt = math::clamp(want - body.pitch, -MACHINE_TURNS * dt, MACHINE_TURNS * dt);

        untilTurn -= dt;
        if (untilTurn <= 0.0f)
        {
            side = -side;
            untilTurn = dice.range(1.5f, 4.0f);
        }
        c.move = vec2(far < MACHINE_SEES ? side * 0.8f : 0.0f,
                      far > MACHINE_FAR ? 1.0f : far < MACHINE_NEAR ? -1.0f : 0.0f);
        if (body.shielded)
            c.move = vec2(0.0f, far > WALKER_NEAR ? 1.0f : 0.0f);
        else if (charged > 0.0f)
            c.move = c.move * 0.35f;        // it steadies itself, which is when to shoot it

        rests -= dt;
        bool sees = far < MACHINE_SEES && math::abs(off) < 0.15f && prey.health > 0;
        if (charged <= 0.0f && (!sees || rests > 0.0f))
        {
            body.warning = 0.0f;
            return;
        }
        if (charged <= 0.0f)
            events.add(CHARGING, body.eye(), body);
        charged += dt;
        body.warning = math::min(1.0f, charged / MACHINE_CHARGE);
        if (charged < MACHINE_CHARGE)
            return;
        charged = 0.0f;
        body.warning = 0.0f;
        rests = MACHINE_RESTS * dice.range(0.8f, 1.3f);
        c.turn += dice.range(-MACHINE_STRAYS, MACHINE_STRAYS);
        c.tilt += dice.range(-MACHINE_STRAYS, MACHINE_STRAYS) * 0.5f;
        c.fire = true;
    }
}
