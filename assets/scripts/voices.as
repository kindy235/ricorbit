// The rounds, heard. Speakers put a sound to the left or the right, and further
// or nearer, and have no way to say ahead from behind. So a round has two voices
// that go round together and never stop, one as it is and one dull, as what is
// behind a head sounds, and how much there is of each says which it is.
class Voices
{
    private Entity[] clear;
    private Entity[] dull;
    private Round@[] heard;
    private float[] swell;          // 0 to 1. One cut off, or started, at once clicks
    private float[] warning;
    private Entity skitter;         // the feet of the nearest tick
    private float running = 0.0f;

    void prepare()
    {
        clear = scene::findAll("Hum");
        dull = scene::findAll("Hum Behind");
        heard.resize(clear.length());
        swell.resize(clear.length());
        warning.resize(clear.length());
        skitter = scene::find("Skitter");
    }

    // Heard from nowhere on the moon.
    void hush()
    {
        for (uint v = 0; v < clear.length(); ++v)
        {
            swell[v] = 0.0f;
            clear[v].audioSource.volume = 0.0f;
            dull[v].audioSource.volume = 0.0f;
        }
        running = 0.0f;
        skitter.audioSource.volume = 0.0f;
    }

    void showFeet(Body@[]@ bodies, Body@ ear, float dt)
    {
        Body@ nearest = null;
        for (uint i = 0; i < bodies.length(); ++i)
            if (bodies[i].kind == TICK && (nearest is null || dot(bodies[i].up, ear.up) > dot(nearest.up, ear.up)))
                @nearest = bodies[i];
        float pace = nearest is null || !nearest.standing() ? 0.0f : math::min(1.0f, nearest.velocity.length() / TICK_RUN);
        running += (pace - running) * ease(14.0f, dt);
        AudioSource feet = skitter.audioSource;
        feet.volume = 0.9f * running;
        if (nearest is null)
            return;
        skitter.transform.position = nearest.chest();
        feet.pitch = 0.75f + 0.35f * running;
    }

    void show(Rounds@ rounds, Body@ ear, float dt)
    {
        vec3 eye = ear.eye();
        for (uint v = 0; v < clear.length(); ++v)
        {
            Round@ r = heard[v];
            bool gone = r is null || !r.flying();
            // One is given up for a round much nearer, not for every one nearer.
            Round@ next = nearestRound(rounds, eye, gone ? HEARD : (r.at - eye).length() * 0.6f, heard);
            bool stays = !gone && next is null;
            swell[v] = math::clamp(swell[v] + (stays ? 20.0f : -20.0f) * dt, 0.0f, 1.0f);
            if (!stays && swell[v] <= 0.0f)
            {
                @r = next;
                @heard[v] = r;
                warning[v] = 0.0f;
            }
            AudioSource a = clear[v].audioSource;
            AudioSource b = dull[v].audioSource;
            if (r is null)
            {
                a.volume = 0.0f;
                b.volume = 0.0f;
                continue;
            }
            clear[v].transform.position = r.at;
            dull[v].transform.position = r.at;

            vec3 to = r.at - eye;
            float ahead = to.length() > 0.01f ? dot(to.normalized(), ear.look()) : 1.0f;
            float front = math::clamp(0.5f + ahead * 1.2f, 0.0f, 1.0f);
            // About to be here: it climbs, and falls away as it goes by.
            float due = rounds.passes(r, ear.up, 2.0f, WARNS);
            float near = due >= 0.0f && due < WARNS ? 1.0f - due / WARNS : 0.0f;
            warning[v] += (near - warning[v]) * ease(25.0f, dt);
            float loud = HUM_LOUD * swell[v] * (1.0f + warning[v]);
            // Straight, not by equal power: the two are in step, so they add up
            // as one sound, and half of each would be louder than all of either.
            a.volume = loud * front;
            b.volume = loud * (1.0f - front);
            float pitch = (r.owner is ear ? 1.0f : r.low ? 0.60f : 0.80f) * (1.0f + 0.30f * warning[v] * warning[v]);
            a.pitch = pitch;
            b.pitch = pitch;
        }
    }
}
