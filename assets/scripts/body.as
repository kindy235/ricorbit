// What a body is told to do for one frame. A person and a machine fill in the
// same one, so a machine can do nothing a person cannot.
class Command
{
    vec2 move;              // x to the right, y ahead, no longer than 1
    float turn = 0.0f;      // radians to the right, this frame
    float tilt = 0.0f;      // radians upward, this frame
    bool jump = false;
    bool crouch = false;
    bool fire = false;
    bool grasp = false;     // try to catch
}

// Somebody standing on the moon.
class Body
{
    bool person = false;
    vec3 up = vec3(0, -1, 0);       // where it is on the ground
    vec3 ahead = vec3(0, 0, 1);     // where it faces, along the ground
    float pitch = 0.0f;
    float height = 0.0f;            // of its feet
    float rise = 0.0f;
    float tall = TALL;
    float speed = RUN;
    vec3 velocity;                  // along the ground
    int health = 1;
    bool shielded = false;          // from what comes at its face
    int gun = 0;                    // rounds in it
    float roundSpeed = 0.0f;
    float sinceFired = 10.0f;
    float sinceGrasp = 10.0f;
    float safe = 0.0f;
    Body@ brokenBy;                 // whose round was the last it took
    vec3 blow;                      // and how it was flying
    float warning = 0.0f;           // 0 to 1, how near a machine is to firing

    vec3 right() { return cross(ahead, up); }
    vec3 look() { return ahead * math::cos(pitch) + up * math::sin(pitch); }
    vec3 at(float above) { return up * (RADIUS + height + above); }
    vec3 eye() { return at(tall - EYE_BELOW_TOP); }
    vec3 chest() { return at(tall * 0.62f); }
    bool standing() { return height <= 0.0f && rise <= 0.0f; }
    bool crouching() { return tall < 0.5f * (TALL + CROUCHED); }
    bool grasping() { return sinceGrasp < CATCH_LASTS; }

    void step(Command@ c, float dt, Events@ events)
    {
        sinceFired += dt;
        sinceGrasp += dt;
        safe = math::max(0.0f, safe - dt);

        ahead = (ahead * math::cos(c.turn) + right() * math::sin(c.turn)).normalized();
        pitch = math::clamp(pitch + c.tilt, -1.45f, 1.45f);
        tall = math::lerp(tall, c.crouch ? CROUCHED : TALL, ease(16.0f, dt));

        vec3 wish = right() * c.move.x + ahead * c.move.y;
        if (wish.length() > 1.0f)
            wish = wish.normalized();
        wish = wish * (c.crouch ? math::min(speed, CROUCHED_RUN) : speed);
        velocity = velocity + (wish - velocity) * ease(standing() ? 12.0f : 2.5f, dt);

        if (c.jump && standing())
        {
            rise = JUMP;
            events.add(JUMPED, at(0.0f), this);
        }
        // Half of the change before the move and half after, so a jump is as
        // high at 20 frames a second as at 144.
        rise -= GRAVITY * dt * 0.5f;
        height += rise * dt;
        rise -= GRAVITY * dt * 0.5f;
        if (height <= 0.0f)
        {
            if (rise < -2.0f)
                events.add(TOUCHED, at(0.0f), this, null, -rise);
            height = 0.0f;
            rise = 0.0f;
        }

        float pace = velocity.length();
        if (pace * dt < 0.00001f)
            return;
        quat turn = rolled(up, velocity * (1.0f / pace), pace * dt / RADIUS);
        up = (turn * up).normalized();
        velocity = alongGround(turn * velocity, up);
        ahead = alongGround(turn * ahead, up).normalized();
    }

    // Out of something round that stands at `post`.
    void keepOff(const vec3 &in post, float girth)
    {
        float room = girth + GIRTH;
        if (walk(up, post) >= room)
            return;
        vec3 way = bearing(post, up);
        if (way.length() < 0.5f)
            way = anyWay(post);
        up = (rolled(post, way, room / RADIUS) * post).normalized();
        velocity = alongGround(velocity, up);
        ahead = alongGround(ahead, up).normalized();
    }

    // How near a round that went from `a` to `b` came to it, less its girth:
    // below zero is a hit. Its height is walked in steps a girth apart.
    float missedBy(const vec3 &in a, const vec3 &in b)
    {
        float least = 1000.0f;
        float top = math::max(GIRTH, tall - GIRTH);
        for (float h = GIRTH; ; h = math::min(top, h + GIRTH))
        {
            vec3 p = at(h);
            least = math::min(least, (a + (b - a) * nearestOn(p, a, b) - p).length());
            if (h >= top)
                break;
        }
        return least - GIRTH - ROUND_SIZE;
    }
}
