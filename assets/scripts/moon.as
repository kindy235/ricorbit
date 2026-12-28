// The moon: how high its ground is, what stands on it, and where the sun is.
// map.as has the craters, written there with the model of the ground.

// What is near each place, by its number, so that nothing has to ask all there
// is. Space is cut into cubes of an eighth of the moon's radius, 6 m.
class Near
{
    private int[][] cells;

    Near() { cells.resize(17 * 17 * 17); }

    private int cell(int x, int y, int z) { return (x * 17 + y) * 17 + z; }

    private int cube(float v)
    {
        int c = int((v + 1.0f) * 8.0f);
        return c < 0 ? 0 : c > 16 ? 16 : c;
    }

    int[]@ to(const vec3 &in up) { return cells[cell(cube(up.x), cube(up.y), cube(up.z))]; }

    // Every place within `reach` metres of `at` is near `what`.
    void add(int what, const vec3 &in at, float reach)
    {
        float r = reach / RADIUS;
        for (int x = cube(at.x - r); x <= cube(at.x + r); ++x)
            for (int y = cube(at.y - r); y <= cube(at.y + r); ++y)
                for (int z = cube(at.z - r); z <= cube(at.z + r); ++z)
                    cells[cell(x, y, z)].insertLast(what);
    }
}

Near@ cratersNear;

// The crater `up` is in or on the rim of, or -1.
int craterAt(const vec3 &in up)
{
    int[]@ near = cratersNear.to(up);
    for (uint i = 0; i < near.length(); ++i)
        if (dot(up, CRATER_AT[near[i]]) > CRATER_EDGE[near[i]])
            return near[i];
    return -1;
}

// How far the ground is above the ball of RADIUS at `up`: below it in a crater,
// and a hand above on a rim. tools/moon_map.py has the same shape.
float ground(const vec3 &in up)
{
    int i = craterAt(up);
    if (i < 0)
        return 0.0f;
    float d = walk(up, CRATER_AT[i]) / CRATER_REACH[i];
    return d < 1.0f ? (CRATER_DEPTH[i] + RIM) * smooth((d - 0.25f) / 0.75f) - CRATER_DEPTH[i]
                    : RIM * (1.0f - smooth((d - 1.0f) / (RIM_ENDS - 1.0f)));
}

float smooth(float t)
{
    t = math::clamp(t, 0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}

// Down a crater's wall by as much as `far`, to where its floor begins. The wall is
// all that is inside the crest, some of which is higher than the ball.
vec3 rolledDown(const vec3 &in up, float far)
{
    int i = craterAt(up);
    float off = i < 0 ? 0.0f : walk(up, CRATER_AT[i]);
    far = i < 0 || off > CRATER_REACH[i] ? 0.0f : math::min(far, off - 0.25f * CRATER_REACH[i]);
    return far > 0.0f ? (rolled(up, bearing(up, CRATER_AT[i]), far / RADIUS) * up).normalized() : up;
}

// A monolith. Its two faces turn a round, as a mirror does light, and at its
// middle, which is a plane through the middle of the moon: every way round from a
// point on it comes back to that point, so a round it turned returns to its other
// side, and is turned back to the way it had.
class Stone
{
    vec3 up;
    vec3 face;              // the way one of its faces looks, along the ground
    vec3 side;
}

class Moon
{
    vec3[] posts;           // where a beacon stands and stops what flies into it
    Stone@[] stones;
    Near postsNear;         // within 7 m or so, further than a round flies in a frame
    private Near stonesNear;
    private int[] every;    // the number of each stone
    vec3 sun = SUN;         // the way to it
    quat turn;              // and how far that is from where a run finds it

    void begin(float hour)
    {
        if (cratersNear is null)
        {
            @cratersNear = Near();
            for (uint i = 0; i < CRATER_AT.length(); ++i)
                cratersNear.add(i, CRATER_AT[i], RIM_ENDS * CRATER_REACH[i]);
        }
        clock = hour;
        shine(0.0f);
    }

    void shine(float dt)
    {
        clock += dt;
        turn = quat(2.0f * math::PI * clock / DAY, SUN_AXIS);
        sun = turn * SUN;
    }

    private float clock = 0.0f;

    void standPost(const vec3 &in at)
    {
        postsNear.add(posts.length(), at.normalized(), 7.0f);
        posts.insertLast(at.normalized());
    }

    void standStone(const vec3 &in at, const vec3 &in face)
    {
        Stone s;
        s.up = at.normalized();
        s.face = alongGround(face, s.up).normalized();
        s.side = cross(s.face, s.up);
        stonesNear.add(stones.length(), s.up, 0.5f * STONE_WIDE + 7.0f);
        every.insertLast(stones.length());
        stones.insertLast(s);
    }

    // Out of the sun, and of what a beacon lights.
    bool dark(const vec3 &in up)
    {
        if (dot(up, sun) > -DUSK)
            return false;
        for (uint i = 0; i < posts.length(); ++i)
            if (walk(up, posts[i]) < POST_LIGHTS)
                return false;
        return true;
    }

    // How far along a -> b a stone is met, from 0 to 1, or 2 where none is.
    // `out_` is the way back off the face that was.
    float meets(const vec3 &in a, const vec3 &in b, float size, vec3 &out out_)
    {
        return meetsOf(stonesNear.to(a.normalized()), a, b, size, out_);
    }

    private float meetsOf(int[]@ those, const vec3 &in a, const vec3 &in b, float size, vec3 &out out_)
    {
        float first = 2.0f;
        for (uint i = 0; i < those.length(); ++i)
        {
            Stone@ s = stones[those[i]];
            float before = dot(a, s.face), after = dot(b, s.face);
            if (before * after >= 0.0f || dot(a, s.up) < 0.0f)
                continue;
            float t = before / (before - after);
            vec3 p = a + (b - a) * t;
            if (t >= first || math::abs(dot(p, s.side)) > 0.5f * STONE_WIDE + size || p.length() > RADIUS + STONE_TALL)
                continue;
            first = t;
            out_ = before > 0.0f ? s.face : -s.face;
        }
        return first;
    }

    // The same for one that goes round from `up` along `way`: how many radians off
    // the first stone or beacon is, or 10. `by` is the stone, if it is one.
    float ahead(const vec3 &in up, const vec3 &in way, float most, Stone@ &out by)
    {
        float first = 10.0f;
        vec3 axis = cross(up, way);
        for (uint i = 0; i < stones.length(); ++i)
        {
            Stone@ s = stones[i];
            float angle = math::atan2(-dot(up, s.face), dot(way, s.face));
            if (angle <= 0.0001f)
                angle += math::PI;
            if (angle >= first || angle > most)
                continue;
            vec3 p = up * math::cos(angle) + way * math::sin(angle);
            if (dot(p, s.up) < 0.0f || math::abs(dot(p, s.side)) * RADIUS > 0.5f * STONE_WIDE + ROUND_SIZE)
                continue;
            first = angle;
            @by = s;
        }
        for (uint i = 0; i < posts.length(); ++i)
        {
            if (math::abs(dot(posts[i], axis)) * RADIUS > POST_GIRTH)
                continue;
            float angle = math::atan2(dot(posts[i], way), dot(posts[i], up));
            if (angle <= 0.0f || angle >= first)
                continue;
            first = angle;
            @by = null;
        }
        return first;
    }

    // Whether what is at `b` can be seen from `a`: past the stones, and over the
    // ground and the rims on it.
    bool clear(const vec3 &in a, const vec3 &in b)
    {
        vec3 out_;
        if (meetsOf(every, a, b, 0.0f, out_) <= 1.0f)
            return false;
        for (float t = 0.125f; t < 1.0f; t += 0.125f)
        {
            vec3 p = a + (b - a) * t;
            float high = p.length() - RADIUS;
            if (high < RIM + ROUND_SIZE && high < ground(p.normalized()) + ROUND_SIZE)
                return false;
        }
        return true;
    }

    // Whether `to` can see `whom`, who is seen as far as `reach` in the light, and half as
    // far in the dark until they fire.
    bool shows(Body@ whom, Body@ to, float reach)
    {
        float far = walk(to.up, whom.up);
        return far < reach * (whom.sinceFired > SHOWN_FOR && dark(whom.up) ? NIGHT_SIGHT : 1.0f) && clear(to.eye(), whom.mark());
    }

    // Out of any stone it is in, by the nearer side.
    void keepOut(Body@ b)
    {
        int[]@ near = postsNear.to(b.up);
        for (uint i = 0; i < near.length(); ++i)
            b.keepOff(posts[near[i]], POST_GIRTH);
        @near = stonesNear.to(b.up);
        for (uint i = 0; i < near.length(); ++i)
        {
            Stone@ s = stones[near[i]];
            float x = dot(b.up, s.side) * RADIUS, z = dot(b.up, s.face) * RADIUS;
            float overX = 0.5f * STONE_WIDE + GIRTH - math::abs(x), overZ = 0.5f * STONE_THICK + GIRTH - math::abs(z);
            if (overX <= 0.0f || overZ <= 0.0f)
                continue;
            vec3 out_ = overZ <= overX ? s.face * (z < 0.0f ? -overZ : overZ) : s.side * (x < 0.0f ? -overX : overX);
            b.shift((b.up + out_ * (1.0f / RADIUS)).normalized());
        }
    }

    // `way`, bent round what stands in it from `up`.
    vec3 round(const vec3 &in up, vec3 way)
    {
        float pace = way.length();
        if (pace < 0.01f)
            return way;
        int[]@ near = postsNear.to(up);
        for (uint i = 0; i < near.length(); ++i)
        {
            vec3 post = posts[near[i]];
            if (dot(up, post) < 0.995f)        // 5 m
                continue;
            vec3 to = bearing(up, post);
            if (dot(way, to) < 0.7f * pace)
                continue;
            // On the side it is nearer to already.
            vec3 over = cross(to, up);
            float aside = dot(way, over) / pace;
            way = (way + over * (1.2f * pace * (math::abs(aside) < 0.03f ? 1.0f : aside < 0.0f ? -1.0f : 1.0f))).normalized() * pace;
        }
        const float room = 0.5f * STONE_WIDE + GIRTH + 0.3f;
        @near = stonesNear.to(up);
        for (uint i = 0; i < near.length(); ++i)
        {
            Stone@ s = stones[near[i]];
            if (dot(up, s.up) < 0.995f)
                continue;
            // To the end it would pass nearer to, along the face it is at, and once
            // there on to the other face, or it would stand at the corner.
            float z = dot(up, s.face) * RADIUS, toward = dot(way, s.face);
            if (z * toward >= 0.0f)
                continue;
            float x = dot(up, s.side) * RADIUS;
            float crosses = x - z * dot(way, s.side) / toward;
            if (math::abs(crosses) > room)
                continue;
            float end = crosses >= 0.0f ? room + 0.3f : -room - 0.3f;
            bool there = x * end > 0.0f && math::abs(x) > 0.5f * STONE_WIDE + GIRTH + 0.1f;
            float stands = ((z > 0.0f) == there ? -1.0f : 1.0f) * (0.5f * STONE_THICK + GIRTH);
            way = (s.side * (end - x) + s.face * (stands - z)).normalized() * pace;
        }
        return way;
    }
}
