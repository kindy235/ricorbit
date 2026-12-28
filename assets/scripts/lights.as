// A light that comes on at once and goes out by itself.
class Flash
{
    Entity lamp;
    float strength = 0.0f;
    float seconds = 1.0f;
    float left = 0.0f;
}

// The light that what happens throws on the ground. A scene holds ten lights
// that have a place, so these are few and go to what is nearest.
class Lights
{
    private Flash@[] flashes;
    private uint next = 0;
    private Entity[] glows;         // under the nearest rounds in flight
    private Round@[] glowing;
    private float[] lit;
    private Entity sun;             // it, its disc and its glare turn together about the moon's middle
    private Entity lamp;            // the player's own
    private Entity[] pools;         // what each beacon lights of the ground
    private float lampful = 0.0f;

    void prepare()
    {
        sun = scene::find("Sun");
        lamp = scene::find("Lantern");
        lampful = lamp.light.intensity;
        pools = scene::findAll("Beacon Light");
        Entity[] found = scene::findAll("Flash Light");
        for (uint i = 0; i < found.length(); ++i)
        {
            Flash f;
            f.lamp = found[i];
            flashes.insertLast(f);
        }
        glows = scene::findAll("Round Light");
        glowing.resize(glows.length());
        lit.resize(glows.length());
    }

    void flash(const vec3 &in at, const vec3 &in colour, float strength, float seconds)
    {
        if (flashes.length() == 0)
            return;
        Flash@ f = flashes[next++ % flashes.length()];
        f.lamp.transform.position = at;
        f.lamp.light.color = colour;
        f.strength = strength;
        f.seconds = seconds;
        f.left = seconds;
    }

    // The sun where the rules have it, and what is lit for want of it.
    void showDay(Moon@ moon, const vec3 &in up)
    {
        sun.transform.rotation = moon.turn;
        lamp.light.intensity = lampful * smooth((0.12f - dot(up, moon.sun)) / 0.20f);
        for (uint i = 0; i < pools.length(); ++i)
        {
            bool on = dot(pools[i].transform.worldPosition.normalized(), moon.sun) < 0.10f;
            if (pools[i].visible != on)
                pools[i].visible = on;
        }
    }

    void show(Rounds@ rounds, Body@ me, float dt)
    {
        vec3 eye = me.eye();
        for (uint i = 0; i < flashes.length(); ++i)
        {
            Flash@ f = flashes[i];
            float share = math::max(0.0f, f.left / f.seconds);
            f.lamp.light.intensity = f.strength * share * share;
            f.lamp.visible = f.left > 0.0f;
            f.left -= dt;
        }
        for (uint i = 0; i < glows.length(); ++i)
        {
            Round@ r = glowing[i];
            float far = r is null || !r.flying() ? 40.0f : (r.at - eye).length();
            Round@ nearer = nearestRound(rounds, eye, far * 0.7f, glowing);
            if (nearer !is null)
            {
                @r = nearer;
                lit[i] = 0.0f;      // a light that jumped would be seen to
            }
            bool on = r !is null && r.flying();
            @glowing[i] = on ? r : null;
            glows[i].visible = on;
            if (!on)
                continue;
            lit[i] = math::min(1.0f, lit[i] + dt * 5.0f);
            glows[i].transform.position = r.at;
            glows[i].light.color = colourOf(r, me);
            glows[i].light.intensity = 7.0f * lit[i];
        }
    }
}

// Gold for the player's, red for anybody else's, and violet for one to jump.
vec3 colourOf(Round@ r, Body@ me)
{
    return r.owner is me ? vec3(1.0f, 0.62f, 0.22f) : r.low ? vec3(0.75f, 0.16f, 1.0f) : vec3(1.0f, 0.16f, 0.07f);
}

// The nearest round in flight within `reach` that is not one of `taken`.
Round@ nearestRound(Rounds@ rounds, const vec3 &in to, float reach, Round@[]@ taken)
{
    Round@ found = null;
    float least = reach;
    for (uint i = 0; i < rounds.all.length(); ++i)
    {
        Round@ r = rounds.all[i];
        if (!r.flying())
            continue;
        float far = (r.at - to).length();
        if (far >= least || taken.findByRef(r) >= 0)
            continue;
        least = far;
        @found = r;
    }
    return found;
}
