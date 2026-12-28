// How high the ground is as it is drawn, dents and all, which the rules know
// nothing of. Nothing is found on the first frame, before it is there to meet.
float drawnAt(const vec3 &in up)
{
    RayHit hit;
    return physics::raycast(up * (RADIUS + 3.0f), -up, 6.0f, hit) ? hit.point.length() - RADIUS : 0.0f;
}

// One part of a broken machine: thrown, falling, and then lying there.
class Piece
{
    Entity what;
    vec3 middle;            // of its weight, in its own space
    vec3 flat;              // which of its ways is up when it lies still
    float rests = 0.1f;     // how high its middle is then
    float light = 1.0f;     // how far it is thrown: a hull drops, a lens flies
    vec3 at;
    vec3 way;
    quat turn;
    vec3 axis = vec3(1, 0, 0);
    float spin = 0.0f;
    float settled = 0.0f;
    float ground = 0.0f;
    bool still = false;

    Piece(const Entity &in what_, const vec3 &in middle_, const vec3 &in flat_, float rests_, float light_)
    {
        what = what_;
        middle = middle_;
        flat = flat_;
        rests = rests_;
        light = light_;
    }

    // From the pose it had in the machine. Its machine is at the middle of the
    // moon by now and turned no way, so its own place is its place in the world.
    void fling(const vec3 &in whole, const quat &in facing, const vec3 &in blow)
    {
        Transform t = what.transform;
        turn = facing * t.rotation;
        at = whole + facing * t.position + turn * middle;
        vec3 up = whole.normalized();
        vec3 off = at - (whole + up);
        // Not far: the horizon is 13 m away, and a wreck beyond it is no wreck.
        way = up * random::range(2.0f, 4.5f) + (blow * random::range(0.03f, 0.07f) + off * random::range(1.5f, 4.5f)) * light;
        axis = vec3(random::range(-1.0f, 1.0f), random::range(-1.0f, 1.0f), random::range(-1.0f, 1.0f) + 0.01f).normalized();
        spin = random::range(5.0f, 14.0f) * math::min(1.0f, light);
    }

    // How hard it came down this frame, or 0.
    float step(float dt)
    {
        float struck = 0.0f;
        vec3 up = at.normalized();
        way = way - up * (WRECK_GRAVITY * dt);
        at = at + way * dt;
        float height = at.length() - RADIUS;
        if (height < 1.2f)
            ground = drawnAt(up);
        if (height < ground + rests)
        {
            at = up * (RADIUS + ground + rests);
            float down = -dot(way, up);
            vec3 along = alongGround(way, up);
            if (down > 1.0f)
            {
                struck = down;
                way = along * 0.6f + up * (down * 0.36f);
                axis = (cross(up, along) + axis * 0.6f + vec3(0.001f, 0, 0)).normalized();
                spin *= 0.55f;
            }
            else
            {
                way = along * (1.0f - ease(7.0f, dt));
                spin *= 1.0f - ease(9.0f, dt);
                settled += dt;
            }
            // It comes to lie on its flat side, whichever way up is nearer.
            vec3 side = turn * flat;
            vec3 to = dot(side, up) < 0.0f ? -up : up;
            vec3 over = cross(side, to);
            if (over.length() > 0.001f)
                turn = quat(math::asin(math::min(1.0f, over.length())) * ease(down > 1.0f ? 6.0f : 12.0f, dt), over) * turn;
        }
        turn = (quat(spin * dt, axis) * turn).normalized();
        still = settled > 0.8f;
        place();
        return struck;
    }

    void place()
    {
        what.transform.rotation = turn;
        what.transform.position = at - turn * middle;
    }
}

// The colour each kind's eye is lit in.
const array<vec3> KIND_EYES = {vec3(1), vec3(1.6f, 0.35f, 0.12f), vec3(1.6f, 0.35f, 0.12f), vec3(0.95f, 1.5f, 0.12f),
                               vec3(1.2f, 0.25f, 1.7f), vec3(1.3f, 1.3f, 1.5f)};

// A machine's entity, the parts of it that move, and what is left of it.
class MachineLook
{
    Body@ body;
    Entity whole;
    protected Entity hull;
    protected Entity lens;
    protected Entity eye;
    private Entity shield;
    private Entity core;
    private Entity coreGlow;
    private Entity blade;
    private Entity beam;            // over a magpie that has something
    private Entity[] carried;
    private Entity[] legs;
    private quat[] stands;
    protected float eyeSize = 0.9f;
    protected float stride = 0.0f;
    protected float rough = 0.0f;   // from the ground of the rules to the ground as drawn
    protected float kick = 0.0f;
    private float swing = 0.0f;
    private int held = -1;
    private float age = 0.0f;       // since it broke
    protected Piece@[] pieces;
    protected quat facing;
    protected vec3 glows;           // the colour its eye is lit in

    MachineLook(Body@ of, const Entity &in made)
    {
        @body = of;
        whole = made;
        hull = partOf(made, "Machine Hull");
        lens = partOf(made, "Machine Lens");
        eye = partOf(made, "Machine Eye");
        eyeSize = eye.sprite.size.x;
        legs = partsOf(made, "Machine Leg");
        for (uint i = 0; i < legs.length(); ++i)
            stands.insertLast(legs[i].transform.rotation);
        // Empty for a kind that has none.
        shield = partOf(made, "Walker Shield");
        core = partOf(made, "Walker Core");
        coreGlow = partOf(made, "Walker Glow");
        blade = partOf(made, "Scythe Blade");
        beam = partOf(made, "Magpie Beam");
        carried = partsOf(made, "Magpie Round");
        rough = drawnAt(of.up) - of.floor;
        glows = KIND_EYES[of.kind];
    }

    void fired() { kick = 1.0f; }

    void walk(float dt)
    {
        Body@ b = body;
        vec3 up = b.up;
        float w = b.warning;
        float pace = b.velocity.length();
        stride += pace * dt * (b.kind == TICK ? 6.0f : 3.4f);
        kick = math::max(0.0f, kick - dt * 4.0f);
        rough += (drawnAt(up) - b.floor - rough) * ease(10.0f, dt);
        // A model's own up is its -Y. A tick rears as it leaps, and crouches first.
        float rears = b.kind == TICK ? (b.standing() ? -0.25f * w : 0.55f * math::clamp(b.rise / TICK_SPRING, -0.6f, 1.0f)) : 0.22f * kick * kick;
        facing = math::lookRotation(b.ahead, -up) * quat(rears, vec3(1, 0, 0));
        Transform t = whole.transform;
        t.position = up * (RADIUS + rough + b.height + 0.03f * math::abs(math::sin(stride)) - (b.kind == TICK ? 0.10f * w : 0.0f));
        t.rotation = facing;

        // Each foot goes out, over and down in its turn.
        float effort = math::min(1.0f, pace / 2.0f);
        vec3 across = effort > 0.02f ? vec3(-dot(b.velocity, b.ahead), 0, dot(b.velocity, b.right())).normalized() : vec3(1, 0, 0);
        for (uint i = 0; i < legs.length(); ++i)
        {
            float turn = stride + 2.0f * math::PI * (legs.length() > 3 ? 0.5f * i : float(i) / legs.length());
            legs[i].transform.rotation = quat(0.34f * effort * math::sin(turn), across) * stands[i] *
                                         quat(-0.30f * effort * math::max(0.0f, math::cos(turn)), vec3(0, 0, 1));
        }
        vec3 lit = glows * (1.0f + 1.9f * w) + vec3(0.0f, 1.0f, 0.7f) * (w * w);
        eye.sprite.size = vec2(eyeSize * (1.0f + 1.7f * w * w));
        eye.sprite.tint = vec4(lit.x, lit.y, lit.z, 0.75f + 0.25f * w);

        if (b.kind == SCYTHE)
        {
            // Drawn back while it warns, and swept across as it fires.
            float drawn = w > 0.0f ? 0.9f * w : -0.9f * kick;
            swing += (drawn - swing) * ease(w > 0.0f ? 8.0f : 24.0f, dt);
            blade.transform.rotation = quat(swing + 0.08f * math::sin(stride), vec3(0, 1, 0));
        }
        if (b.kind == MAGPIE && held != b.gun)
            carry(b.gun);
    }

    private void carry(int count)
    {
        held = count;
        beam.visible = count > 0;
        for (uint i = 0; i < carried.length(); ++i)
            carried[i].visible = int(i) < count;
    }

    // It comes apart where it stands, and what it was made of flies.
    void shatter()
    {
        takeApart();
        vec3 from = whole.transform.position;
        whole.transform.position = vec3(0);
        whole.transform.rotation = quat();
        for (uint i = 0; i < pieces.length(); ++i)
        {
            pieces[i].fling(from, facing, body.blow);
            pieces[i].place();
        }
    }

    protected void takeApart()
    {
        // The models' own ways: up is -Y, and a leg reaches out along +X.
        vec3 lies = vec3(0.82f, 0.57f, 0);
        float high = 0.33f;
        vec3 knee = vec3(0.30f, 0.52f, 0);
        float lens_ = 0.16f;
        switch (body.kind)
        {
        case TICK: lies = vec3(0, 1, 0); high = 0.12f; knee = vec3(0.20f, 0.10f, 0); lens_ = 0.10f; break;
        case SCYTHE: lies = vec3(1, 0, 0); high = 0.17f; break;
        case MAGPIE: lies = vec3(0.82f, 0.57f, 0); high = 0.20f; lens_ = 0.11f; carry(0); break;
        }
        pieces.insertLast(Piece(hull, vec3(0), lies, high, 0.35f));
        for (uint i = 0; i < legs.length(); ++i)
            pieces.insertLast(Piece(legs[i], knee, vec3(0, 0, 1), body.kind == TICK ? 0.03f : 0.07f, 1.0f));
        pieces.insertLast(Piece(lens, vec3(0), vec3(0, 1, 0), lens_, 1.2f));
        if (shield.valid)
        {
            pieces.insertLast(Piece(shield, vec3(0, -1.15f, -0.62f), vec3(0, 0, 1), 0.16f, 0.6f));
            core.visible = false;
            coreGlow.visible = false;
        }
        if (blade.valid)
            pieces.insertLast(Piece(blade, vec3(0, 0, -0.70f), vec3(0, 1, 0), 0.05f, 0.8f));
    }

    // Returns where a part came down hard, and how hard, for the dust and the noise.
    float fall(float dt, const vec3 &in from, vec3 &out where)
    {
        float hardest = 0.0f;
        age += dt;
        for (uint i = 0; i < pieces.length(); ++i)
        {
            if (pieces[i].still)
                continue;
            float hard = pieces[i].step(dt);
            if (hard <= hardest)
                continue;
            hardest = hard;
            where = pieces[i].at;
        }
        // The eye goes out as it lies there.
        const float dies = 2.6f;
        bool alight = age < dies;
        if (eye.visible != alight)
        {
            eye.visible = alight;
            lens.visible = alight;
        }
        if (alight)
        {
            vec3 at = lens.transform.position;
            eye.transform.position = at + (from - at).normalized() * 0.3f;
            float left = (1.0f - age / dies) * (random::chance(0.25f) ? 0.3f : 1.0f);
            vec3 lit = glows;
            eye.sprite.size = vec2(eyeSize * (0.55f + 0.55f * left));
            eye.sprite.tint = vec4(lit.x, lit.y, lit.z, 0.8f * left);
        }
        return hardest;
    }
}
