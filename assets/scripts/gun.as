// The gun in the hand. It trails behind a turn, swings with a step, drops as you
// land, and its drum goes round to the next round there is.
class Gun
{
    private Entity whole;
    private Entity drum;
    private Entity flame;
    private Entity[] loaded;
    private vec3 faced;
    private vec2 lag;
    private float kick = 0.0f;
    private float reach = 0.0f;     // the hand going out to catch
    private float dip = 0.0f;
    private float blaze = 0.0f;
    private float stride = 0.0f;
    private float moving = 0.0f;
    private float turned = 0.0f;
    private int held = -1;

    void prepare()
    {
        whole = scene::find("Gun");
        drum = scene::find("Drum");
        flame = scene::find("Muzzle Flame");
        for (int i = 1; i <= MAGAZINE; ++i)
            loaded.insertLast(scene::find("Loaded " + i));
    }

    void fired()
    {
        kick = 1.0f;
        blaze = 0.05f;
        flame.transform.rotation = quat(random::range(0.0f, 2.0f * math::PI), vec3(0, 0, 1));
        flame.sprite.size = vec2(random::range(0.26f, 0.40f));
    }

    void reached() { reach = 1.0f; }
    void landed(float hard) { dip = math::min(1.0f, hard / 7.0f); }
    float kicking() { return kick; }

    // Behind the eye, where it is seen by nobody.
    void away()
    {
        whole.transform.position = vec3(0, 0, 5);
        flame.visible = false;
        faced = vec3(0);
    }

    void show(Body@ p, float dt)
    {
        kick = math::max(0.0f, kick - dt * 6.0f);
        reach = math::max(0.0f, reach - dt * 4.0f);
        dip = math::max(0.0f, dip - dt * 4.0f);
        blaze -= dt;
        flame.visible = blaze > 0.0f;

        vec3 look = p.look();
        if (faced.length() < 0.5f)
            faced = look;
        vec3 swung = look - faced;
        faced = look;
        lag = lag - vec2(dot(swung, p.right()), dot(swung, p.up)) * 0.35f;
        lag = lag * (1.0f - ease(9.0f, dt));
        lag = vec2(math::clamp(lag.x, -0.09f, 0.09f), math::clamp(lag.y, -0.07f, 0.07f));

        float pace = p.velocity.length();
        stride += pace * dt * 2.6f;
        moving += ((p.standing() ? pace / RUN : 0.0f) - moving) * ease(8.0f, dt);

        float back = kick * kick;
        float drop = math::sin(dip * math::PI) * 0.05f;
        whole.transform.position = vec3(0.30f - 0.12f * reach + 0.35f * lag.x + 0.009f * moving * math::sin(stride),
                                        -0.23f + 0.10f * reach + 0.35f * lag.y - 0.010f * moving * math::abs(math::cos(stride)) +
                                            0.03f * back - drop - 0.010f * moving,
                                        -0.62f + 0.13f * back);
        whole.transform.rotation = quat(0.30f * back + 1.1f * lag.y - 2.0f * drop, vec3(1, 0, 0)) *
                                   quat(0.05f + 0.5f * reach - 1.1f * lag.x, vec3(0, 1, 0)) *
                                   quat(-0.9f * lag.x + 0.12f * back, vec3(0, 0, 1));

        // The next round to go is the one at the top.
        turned += (float(p.gun) - turned) * ease(16.0f, dt);
        drum.transform.rotation = quat(turned * 2.0f * math::PI / MAGAZINE, vec3(0, 0, 1));
        if (p.gun == held)
            return;
        held = p.gun;
        for (uint i = 0; i < loaded.length(); ++i)
            loaded[i].visible = int(i) < held;
    }
}
