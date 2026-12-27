// What the player sees and hears of it. It reads the match and never changes it.

// A round's entity, and the parts of it that come and go.
class RoundLook
{
    Entity whole;
    Entity[] body;
    Entity beam;                // over one of the player's, while it lies
    Flight was = SPARE;
    bool known = false;

    void show(Round@ r)
    {
        if (!known || was != r.flight)
        {
            known = true;
            was = r.flight;
            // Hiding an entity leaves what hangs from it, so each part is told.
            whole.visible = was != SPARE;
            for (uint i = 0; i < body.length(); ++i)
                body[i].visible = was != SPARE;
            if (beam.valid)
                beam.visible = was == LYING;
        }
        if (was == SPARE)
            return;
        Transform t = whole.transform;
        t.position = r.at;
        vec3 up = r.at.normalized();
        vec3 way = r.way;
        if (was == LYING || math::abs(dot(way, up)) > 0.98f)
            way = anyWay(up);
        t.rotation = math::lookRotation(way, up);
        t.scale = vec3(1.0f, 1.0f, was == LYING ? 0.2f : 1.0f);
    }
}

class View
{
    private Entity camera;
    private Entity glass;               // what hangs before the eye: it stays put as the view widens
    private Entity message;
    private Entity hurt;
    private Entity hit;
    private Entity waveText;
    private Entity[] marks;
    private Entity[] chambers;
    private Entity[] hearts;
    private RoundLook@[] rounds;
    private MachineLook@[] machines;
    private MachineLook@[] wrecks;
    private Prefab machine;
    private Prefab walker;
    private Gun gun;
    private Lights lights;
    private Voices voices;
    private Pool gold;
    private Pool red;
    private Pool dust;
    private Pool blue;
    private string[] soundNames = {"Fire", "Land", "Grasp", "Caught", "Stopped", "Empty", "Struck", "Broke", "Charging",
                                   "Wave", "Still", "Lost", "Fall", "Step"};
    private float[] levels = {0.7f, 0.7f, 0.5f, 0.8f, 0.9f, 0.6f, 0.9f, 1.0f, 0.55f, 0.5f, 0.5f, 0.6f, 0.8f, 0.30f};
    private Pool@[] sounds;
    private bool toldOfWalkers = false;
    private float normal = 0.0f;        // how wide the view is when nothing happens
    private float rush = 0.0f;
    private float shake = 0.0f;
    private float pain = 0.0f;
    private float dip = 0.0f;
    private float hitFor = 0.0f;
    private vec3 hitTint;
    private float held = 0.0f;
    private float walked = 0.0f;
    private float messageFor = 0.0f;
    private float fallen = 0.0f;

    void prepare(const Prefab &in mine, const Prefab &in theirs, const Prefab &in machine_, const Prefab &in walker_)
    {
        machine = machine_;
        walker = walker_;
        camera = scene::find("Camera");
        glass = scene::find("Glass");
        message = scene::find("Message");
        hurt = scene::find("Hurt");
        hit = scene::find("Hit");
        waveText = scene::find("Wave Text");
        normal = camera::fieldOfView;
        for (int i = 0; i < ROUND_SLOTS; ++i)
        {
            RoundLook look;
            look.whole = scene::spawn(i < PLAYER_SLOTS ? mine : theirs, vec3(0));
            look.body.insertLast(partOf(look.whole, "Round Core"));
            look.body.insertLast(partOf(look.whole, "Round Glow"));
            look.beam = partOf(look.whole, "Round Beam");
            rounds.insertLast(look);
        }
        marks = scene::findAll("Mark");
        for (int i = 1; i <= MAGAZINE; ++i)
            chambers.insertLast(scene::find("Chamber " + i));
        for (int i = 1; i <= PLAYER_HEALTH; ++i)
            hearts.insertLast(scene::find("Heart " + i));
        gold = Pool("Gold Sparks");
        red = Pool("Red Sparks");
        dust = Pool("Dust");
        blue = Pool("Blue Sparks");
        for (uint i = 0; i < soundNames.length(); ++i)
            sounds.insertLast(Pool(soundNames[i] + " Sound"));
        gun.prepare();
        lights.prepare();
        voices.prepare();
    }

    // A frame of the match's own time. A hit that matters holds it for a moment,
    // which is what makes it land.
    float slowed(float dt)
    {
        held -= dt;
        return held > 0.0f ? dt * HELD_PACE : dt;
    }

    // `dt` is the player's time, and `slow` the match's.
    void show(Survival@ match, float dt, float slow)
    {
        for (uint i = 0; i < match.events.list.length(); ++i)
            tell(match, match.events.list[i]);
        look(match, dt);
        for (uint i = 0; i < rounds.length(); ++i)
            rounds[i].show(match.rounds.all[i]);
        showMachines(match, slow);
        showWrecks(match.player, slow);
        showMarks(match);
        showCounts(match.player);
        steps(match.player, dt);
        gun.show(match.player, dt);
        lights.show(match.rounds, match.player.eye(), dt);
        voices.show(match.rounds, match.player, dt);

        messageFor -= dt;
        vec4 tint = message.text.color;
        tint.w = math::clamp(messageFor * 1.5f, 0.0f, 1.0f);
        message.text.color = tint;
    }

    private void play(const string &in name, const vec3 &in at, float loud = 1.0f, float pitch = 1.0f)
    {
        uint i = uint(soundNames.find(name));
        sounds[i].sound(at, levels[i] * loud, pitch);
    }

    private void say(const string &in words, float seconds)
    {
        message.text.content = words;
        messageFor = seconds;
    }

    private void rumble(float low, float high, float seconds)
    {
        if (input::usingGamepad)
            input::gamepad.rumble(low, high, seconds);
    }

    private void hold(float seconds) { held = math::max(held, seconds); }

    private void marked(const vec3 &in tint)
    {
        hitFor = 0.28f;
        hitTint = tint;
    }

    private void tell(Survival@ match, Event@ e)
    {
        Body@ p = match.player;
        bool mine = e.who !is null && e.who.person;
        bool byMe = e.by !is null && e.by.person;
        switch (e.what)
        {
        case FIRED:
            if (mine)
            {
                play("Fire", e.at);
                gun.fired();
                shake = math::max(shake, 0.20f);
                lights.flash(p.eye() + p.right() * 0.28f - p.up * 0.15f + p.look() * 1.1f, vec3(1.0f, 0.68f, 0.32f), 16.0f, 0.09f);
                rumble(0.35f, 0.7f, 0.08f);
            }
            else
            {
                play("Fire", e.at, 1.0f, 0.78f);
                lights.flash(e.at, vec3(1.0f, 0.25f, 0.10f), 14.0f, 0.12f);
                for (uint i = 0; i < machines.length(); ++i)
                    if (machines[i].body is e.who)
                        machines[i].fired();
            }
            break;
        case LANDED:
            play("Land", e.at);
            dust.burst(e.at, 14);
            break;
        case PASSED:
            shake = math::max(shake, 0.32f * (1.0f - e.amount / 2.5f));
            break;
        case GRASPED:
            play("Grasp", e.at);
            gun.reached();
            break;
        case CAUGHT:
            play("Caught", e.at);
            gold.burst(e.at, 26);
            gun.reached();
            lights.flash(e.at, vec3(1.0f, 0.72f, 0.30f), 14.0f, 0.25f);
            hold(CATCH_HOLDS);
            shake = math::max(shake, 0.35f);
            rumble(0.5f, 0.2f, 0.10f);
            break;
        case STOPPED:
            play("Stopped", e.at);
            blue.burst(e.at, 24);
            lights.flash(e.at, vec3(0.25f, 0.6f, 1.0f), 22.0f, 0.18f);
            if (byMe)
                marked(vec3(0.3f, 0.8f, 1.4f));
            break;
        case FETCHED: play("Caught", e.at, 0.4f, 1.5f); break;
        case EMPTY: play("Empty", e.at); break;
        case CHARGING: play("Charging", e.at, 1.0f, e.who.shielded ? 0.7f : 1.0f); break;
        case TOUCHED:
            if (!mine)
                break;
            play("Step", e.at, 2.2f, 0.65f);
            gun.landed(e.amount);
            dip = math::min(1.0f, e.amount / 8.0f);
            break;
        case STRUCK:
            play("Struck", e.at);
            pain = 1.0f;
            shake = 1.0f;
            hold(HURT_HOLDS);
            rumble(1.0f, 1.0f, 0.30f);
            break;
        case DIED:
            if (mine)
            {
                // Sparks at one's own eyes are discs as wide as the screen.
                play("Struck", e.at);
                pain = 1.0f;
                shake = 1.0f;
                hold(HURT_HOLDS);
                rumble(1.0f, 1.0f, 0.5f);
                break;
            }
            play("Broke", e.at, 1.0f, e.who.shielded ? 0.82f : 1.0f);
            gold.burst(e.at, 40);
            red.burst(e.at, 60);
            if (e.who.shielded)
                blue.burst(e.at, 40);
            lights.flash(e.at + e.who.up * 0.4f, vec3(1.0f, 0.55f, 0.22f), 70.0f, 0.35f);
            shake = math::max(shake, 0.75f * math::clamp(1.2f - (e.at - p.eye()).length() / 25.0f, 0.2f, 1.0f));
            rumble(0.8f, 0.4f, 0.18f);
            if (byMe)
            {
                hold(KILL_HOLDS);
                marked(vec3(2.6f, 0.55f, 0.20f));
            }
            else
                say("SHOT BY THEIR OWN", 1.6f);
            break;
        case WAVE_CAME:
            play("Wave", e.at * RADIUS, 1.0f, 1.0f);
            waveText.text.content = "WAVE " + match.wave;
            if (e.amount > 0.0f && !toldOfWalkers)
            {
                toldOfWalkers = true;
                say("ONE WALKS BEHIND A SHIELD.\nTURN YOUR BACK ON IT, AND FIRE.", 6.0f);
            }
            break;
        case WAVE_GONE:
            play("Still", e.at * RADIUS);
            say("STILL.   YOURS ARE NOT.", 2.2f);
            break;
        case RUN_BEGAN:
            waveText.text.content = "";
            fallen = 0.0f;
            for (uint i = 0; i < wrecks.length(); ++i)
                wrecks[i].whole.destroy();
            wrecks.resize(0);
            say("TWELVE ROUNDS.\nTHEY COME BACK.", 3.5f);
            break;
        case RUN_LOST:
            play("Lost", e.at * RADIUS);
            say("WAVE " + match.wave + ", " + match.broken + " BROKEN\nFIRE TO GO AGAIN", 600.0f);
            break;
        }
    }

    private void look(Survival@ match, float dt)
    {
        Body@ p = match.player;
        shake = math::max(0.0f, shake - dt * 2.6f);
        pain = math::max(match.over ? 0.35f : 0.0f, pain - dt * 1.8f);
        dip = math::max(0.0f, dip - dt * 4.0f);
        hitFor = math::max(0.0f, hitFor - dt);
        hurt.sprite.tint = vec4(0.7f, 0.03f, 0.02f, 0.45f * pain);
        float shown = hitFor / 0.28f;
        hit.visible = shown > 0.0f;
        hit.sprite.tint = vec4(hitTint.x, hitTint.y, hitTint.z, math::min(1.0f, shown * 1.6f));
        hit.sprite.size = vec2(0.060f + 0.035f * shown * shown);
        if (match.over)
            fallen = math::min(1.0f, fallen + dt * 1.6f);
        vec3 jolt = vec3(random::range(-1.0f, 1.0f), random::range(-1.0f, 1.0f), random::range(-1.0f, 1.0f)) *
                    (shake * shake * 0.08f);
        vec3 eye = p.eye() - p.up * (fallen * fallen * (p.tall - 0.45f) + 0.09f * math::sin(dip * math::PI));
        camera.transform.position = eye + jolt;
        camera.transform.rotation = math::lookRotation(p.look(), (p.up + p.right() * (fallen * 0.6f)).normalized());

        // Wider at a run and as the gun goes off. What hangs before the eye is
        // brought nearer by as much, so it looks as it did.
        rush += ((p.crouching() ? 0.0f : p.velocity.length() / RUN) - rush) * ease(6.0f, dt);
        float kick = gun.kicking();
        float wide = normal + math::radians(RUN_DEGREES * rush + KICK_DEGREES * kick * kick);
        if (normal > 0.0f)
        {
            camera::fieldOfView = wide;
            glass.transform.position = vec3(0, 0, 1.0f - math::tan(normal * 0.5f) / math::tan(wide * 0.5f));
        }
        vec3 ahead = eye + p.look() * 6.0f;
        gold.wait(ahead);
        red.wait(ahead);
        dust.wait(ahead);
        blue.wait(ahead);
    }

    private void showMachines(Survival@ match, float dt)
    {
        for (int i = int(machines.length()) - 1; i >= 0; --i)
        {
            MachineLook@ m = machines[i];
            if (match.bodies.findByRef(m.body) >= 0)
                continue;
            machines.removeAt(uint(i));
            if (m.body.health > 0)
            {
                m.whole.destroy();      // the run was begun again
                continue;
            }
            m.shatter();
            wrecks.insertLast(m);
            if (int(wrecks.length()) > WRECKS_KEPT)
            {
                wrecks[0].whole.destroy();
                wrecks.removeAt(0);
            }
        }
        for (uint i = 0; i < match.bodies.length(); ++i)
            if (!match.bodies[i].person)
                lookOf(match.bodies[i]).walk(dt);
    }

    private MachineLook@ lookOf(Body@ b)
    {
        for (uint i = 0; i < machines.length(); ++i)
            if (machines[i].body is b)
                return machines[i];
        MachineLook made(b, scene::spawn(b.shielded ? walker : machine, b.at(0.0f)));
        machines.insertLast(made);
        return made;
    }

    private void showWrecks(Body@ p, float dt)
    {
        for (uint i = 0; i < wrecks.length(); ++i)
        {
            vec3 where;
            float hard = wrecks[i].fall(dt, p.eye(), where);
            if (hard < 1.4f)
                continue;
            dust.burst(where, int(math::min(12.0f, 2.0f * hard)));
            play("Fall", where, math::min(1.0f, hard / 5.0f), random::range(0.8f, 1.35f));
        }
    }

    // Arrowheads round the crosshair for what is about to arrive unseen: up is
    // ahead, down is behind.
    private void showMarks(Survival@ match)
    {
        Body@ p = match.player;
        uint used = 0;
        for (uint i = 0; i < match.rounds.all.length() && used < marks.length(); ++i)
        {
            Round@ r = match.rounds.all[i];
            float due = match.rounds.passes(r, p.up, 1.6f);
            if (due < 0.0f || due > 1.5f || match.over)
                continue;
            vec3 to = r.at - p.eye();
            float angle = math::atan2(dot(to, p.right()), dot(to, p.ahead));
            float near = 1.0f - due / 1.5f;
            Entity mark = marks[used++];
            mark.transform.position = vec3(math::sin(angle), math::cos(angle), 0) * (0.17f - 0.05f * near) + vec3(0, 0, -1);
            mark.transform.rotation = quat(-angle, vec3(0, 0, 1));
            mark.sprite.tint = r.owner.person ? vec4(1.0f, 0.78f, 0.35f, 0.25f + 0.75f * near)
                                              : vec4(1.0f, 0.25f, 0.15f, 0.25f + 0.75f * near);
        }
        for (uint i = used; i < marks.length(); ++i)
            marks[i].sprite.tint = vec4(0);
    }

    private void showCounts(Body@ p)
    {
        for (uint i = 0; i < chambers.length(); ++i)
            chambers[i].sprite.tint = int(i) < p.gun ? vec4(2.4f, 1.5f, 0.5f, 1.0f) : vec4(0.10f, 0.10f, 0.12f, 0.8f);
        for (uint i = 0; i < hearts.length(); ++i)
            hearts[i].sprite.tint = int(i) < p.health ? vec4(0.5f, 1.7f, 2.0f, 1.0f) : vec4(0.12f, 0.05f, 0.05f, 0.8f);
    }

    // The player's own feet.
    private void steps(Body@ p, float dt)
    {
        float pace = p.velocity.length();
        if (!p.standing() || p.health <= 0)
            return;
        walked += pace * dt;
        if (walked < (p.crouching() ? 1.3f : 2.4f))
            return;
        walked = 0.0f;
        play("Step", p.at(0.0f), 0.3f + 0.7f * pace / RUN, 1.0f);
    }
}
