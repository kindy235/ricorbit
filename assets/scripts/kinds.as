// What there is on the moon, and how each comes. How it thinks is brains.as's.
// Wave `n` of the first five brings kind `n` for the first time.
enum Kind { PERSON, LANTERN, WALKER, TICK, SCYTHE, MAGPIE }
const int KINDS = 6;

const array<string> KIND_NAMES = {"person", "lantern", "walker", "tick", "scythe", "magpie"};
// How hard one is to live with, beside a lantern, and how many of it may come at once.
const array<float> KIND_WEIGHS = {0.0f, 1.0f, 1.8f, 0.6f, 1.5f, 0.8f};
const array<int> KIND_MOST = {0, 5, 3, 5, 3, 2};

// A body of that kind, standing at `up`.
Body@ made(Kind kind, const vec3 &in up, const vec3 &in ahead)
{
    Body b;
    b.kind = kind;
    b.person = kind == PERSON;
    b.up = up.normalized();
    b.ahead = ahead;
    b.speed = MACHINE_RUN;
    b.roundSpeed = MACHINE_ROUND_SPEED;
    switch (kind)
    {
    case PERSON:
        b.health = PLAYER_HEALTH;
        b.gun = MAGAZINE;
        b.holds = MAGAZINE;
        b.speed = RUN;
        b.roundSpeed = 2.0f * math::PI * (RADIUS + ORBIT_HEIGHT) / LAP;
        break;
    case WALKER:
        b.speed = WALKER_RUN;
        b.shielded = true;
        break;
    case TICK:
        b.speed = TICK_RUN;
        b.stands = TICK_TALL;
        b.spring = TICK_SPRING;
        b.lunge = TICK_LUNGE;
        b.frail = true;
        break;
    case SCYTHE:
        b.low = true;
        b.roundSpeed = SCYTHE_ROUND_SPEED;
        break;
    case MAGPIE:
        b.speed = MAGPIE_RUN;
        b.holds = MAGPIE_HOLDS;
        b.frail = true;
        break;
    }
    b.tall = b.stands;
    b.floor = ground(b.up);
    b.height = b.floor;
    return b;
}
