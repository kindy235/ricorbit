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
    Kind kind = PERSON;             // kinds.as fills in the rest from it
    bool person = false;            // its gun runs out, and its rounds stay on the moon
    int seat = 0;                   // which of those in a deathmatch it is
    vec3 up = vec3(0, -1, 0);       // where it is on the ground
    vec3 ahead = vec3(0, 0, 1);     // where it faces, along the ground
    float pitch = 0.0f;
    float height = 0.0f;            // of its feet, above the ball
    float floor = 0.0f;             // and of the ground under them: less in a crater
    float rise = 0.0f;
    float tall = TALL;
    float stands = TALL;            // how tall it is when it does not crouch
    float speed = RUN;
    float spring = JUMP;
    float lunge = 0.0f;             // how fast a jump throws it ahead, and then it hurts who it meets
    vec3 velocity;                  // along the ground
    int health = 1;
    int hurts = 0;                  // times it was hurt
    bool shielded = false;          // from what comes at its face
    bool frail = false;             // small enough to be broken by hand
    bool seized = false;            // and was
    bool low = false;               // fires along the ground, at the knee
    int gun = 0;                    // rounds in it
    int holds = 0;                  // and how many it has room for
    float roundSpeed = 0.0f;
    float sinceFired = 10.0f;
    float sinceGrasp = 10.0f;
    float sinceLeapt = 10.0f;
    float safe = 0.0f;
    Body@ brokenBy;                 // whose round was the last it took
    vec3 blow;                      // and how it was flying
    float warning = 0.0f;           // 0 to 1, how near a machine is to firing

    vec3 right() { return cross(ahead, up); }
    vec3 look() { return ahead * math::cos(pitch) + up * math::sin(pitch); }
    vec3 at(float above) { return up * (RADIUS + height + above); }
    vec3 eye() { return at(tall - EYE_BELOW_TOP); }
    vec3 chest() { return at(tall * 0.62f); }
    vec3 muzzle() { return low ? at(KNEE) : eye() - up * 0.08f; }
    // What to aim at: the chest, or the head of somebody whose chest is down a hole.
    vec3 mark() { return at(math::max(tall * 0.62f, math::min(tall - 0.25f, 0.1f - height))); }
    bool standing() { return height <= floor && rise <= 0.0f; }
    // Whether a round at that height goes by over its head, standing up.
    bool under(float above) { return above - ROUND_SIZE > height + stands; }
    bool crouching() { return tall < 0.5f * (TALL + CROUCHED); }
    bool grasping() { return sinceGrasp < CATCH_LASTS; }

    void step(Command@ c, float dt, Events@ events)
    {
        sinceFired += dt;
        sinceGrasp += dt;
        sinceLeapt += dt;
        safe = math::max(0.0f, safe - dt);

        ahead = (ahead * math::cos(c.turn) + right() * math::sin(c.turn)).normalized();
        pitch = math::clamp(pitch + c.tilt, -1.45f, 1.45f);
        tall = math::lerp(tall, c.crouch ? CROUCHED : stands, ease(16.0f, dt));

        vec3 wish = right() * c.move.x + ahead * c.move.y;
        if (wish.length() > 1.0f)
            wish = wish.normalized();
        wish = wish * (c.crouch ? math::min(speed, CROUCHED_RUN) : speed);
        velocity = velocity + (wish - velocity) * ease(standing() ? 12.0f : 2.5f, dt);

        bool stood = standing();
        if (c.jump && stood)
        {
            stood = false;
            rise = spring;
            sinceLeapt = 0.0f;
            if (lunge > 0.0f)
                velocity = ahead * lunge;
            events.add(JUMPED, at(0.0f), this);
        }
        float pace = velocity.length();
        if (pace * dt > 0.00001f)
        {
            quat turn = rolled(up, velocity * (1.0f / pace), pace * dt / RADIUS);
            up = (turn * up).normalized();
            velocity = alongGround(turn * velocity, up);
            ahead = alongGround(turn * ahead, up).normalized();
        }
        floor = ground(up);
        if (stood)
        {
            height = floor;         // feet keep to the ground, down a crater's wall too
            return;
        }
        // Half of the change before the move and half after, so a jump is as
        // high at 20 frames a second as at 144.
        rise -= GRAVITY * dt * 0.5f;
        height += rise * dt;
        rise -= GRAVITY * dt * 0.5f;
        if (height <= floor)
        {
            if (rise < -2.0f)
                events.add(TOUCHED, at(floor - height), this, null, -rise);
            height = floor;
            rise = 0.0f;
        }
    }

    // Whole again, and somewhere else.
    void appear(const vec3 &in at, const vec3 &in facing)
    {
        up = at;
        ahead = facing;
        floor = ground(up);
        height = floor;
        pitch = 0.0f;
        rise = 0.0f;
        warning = 0.0f;
        velocity = vec3(0);
        tall = stands;
        health = PLAYER_HEALTH;
        safe = SAFE_AT_FIRST;
        sinceFired = 10.0f;
        sinceGrasp = 10.0f;
        sinceLeapt = 10.0f;
    }

    // Elsewhere on the ground, by a little: what it stood in is there.
    void shift(const vec3 &in to)
    {
        up = to;
        velocity = alongGround(velocity, up);
        ahead = alongGround(ahead, up).normalized();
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
        shift((rolled(post, way, room / RADIUS) * post).normalized());
    }

    // A hit, whatever it was. False when it is too soon after the last.
    bool hurt(Body@ by, const vec3 &in how)
    {
        if (safe > 0.0f || health <= 0)
            return false;
        health -= 1;
        hurts += 1;
        safe = SAFE_SECONDS;
        @brokenBy = by;
        blow = how;
        return true;
    }

    // Whether the two are in the same place.
    bool meets(Body@ other)
    {
        return walk(up, other.up) < 2.0f * GIRTH + 0.1f && height < other.height + other.tall &&
               other.height < height + tall;
    }

    // Whether it has its hand out to something `where` it can reach and see.
    bool reachesFor(const vec3 &in where, const vec3 &in from)
    {
        return grasping() && (where - chest()).length() < CATCH_REACH &&
               dot((from - eye()).normalized(), look()) > CATCH_FACING;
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
