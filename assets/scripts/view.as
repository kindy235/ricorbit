// What the player sees and hears of it. It reads the match and never changes it.

// Several emitters or voices of one name, used in turn, so one event does not
// cut the last short.
class Pool
{
    private Entity[] members;
    private uint next = 0;

    Pool() {}
    Pool(const string &in name) { members = scene::findAll(name); }

    void burst(const vec3 &in at, int count)
    {
        if (members.length() == 0)
            return;
        Entity one = members[next++ % members.length()];
        one.transform.position = at;
        one.particleEmitter.burst(count);
    }

    void sound(const vec3 &in at)
    {
        if (members.length() == 0)
            return;
        Entity one = members[next++ % members.length()];
        one.transform.position = at;
        one.audioSource.play();
    }

    // An emitter out of sight drops its burst, so the next one waits in view.
    void wait(const vec3 &in at)
    {
        if (members.length() > 0)
            members[next % members.length()].transform.position = at;
    }
}

// A machine's entity, and the parts of it that change.
class MachineLook
{
    Body@ body;
    Entity whole;
    Entity eye;
    float age = 0.0f;
}

class View
{
    private Entity camera;
    private Entity gun;
    private Entity message;
    private Entity hurt;
    private Entity waveText;
    private Entity[] rounds;
    private Entity[] beams;             // over each of the player's, while it lies
    private Entity[] marks;
    private Entity[] chambers;
    private Entity[] hearts;
    private Entity[] loaded;            // the rounds seen in the gun's drum
    private Entity[] hums;
    private Round@[] humming;
    private MachineLook@[] machines;
    private Prefab machine;
    private Prefab walker;
    private bool toldOfWalkers = false;
    private Pool gold;
    private Pool red;
    private Pool dust;
    private Pool blue;
    private string[] soundNames = {"Fire", "Land", "Grasp", "Caught", "Stopped", "Fetched", "Empty", "Struck", "Broke", "Charging",
                                   "Wave", "Still", "Lost"};
    private Pool@[] sounds;
    private float shake = 0.0f;
    private float pain = 0.0f;
    private float kick = 0.0f;
    private float reach = 0.0f;         // the hand going out to catch
    private float messageFor = 0.0f;
    private float fallen = 0.0f;

    void prepare(const Prefab &in mine, const Prefab &in theirs, const Prefab &in machine_, const Prefab &in walker_)
    {
        machine = machine_;
        walker = walker_;
        camera = scene::find("Camera");
        gun = scene::find("Gun");
        message = scene::find("Message");
        hurt = scene::find("Hurt");
        waveText = scene::find("Wave Text");
        for (int i = 0; i < ROUND_SLOTS; ++i)
            rounds.insertLast(scene::spawn(i < PLAYER_SLOTS ? mine : theirs, vec3(0)));
        Entity[] found = scene::findAll("Round Beam");
        for (int i = 0; i < PLAYER_SLOTS; ++i)
            for (uint k = 0; k < found.length(); ++k)
                if (found[k].parent == rounds[i])
                    beams.insertLast(found[k]);
        marks = scene::findAll("Mark");
        hums = scene::findAll("Hum");
        humming.resize(hums.length());
        for (int i = 1; i <= MAGAZINE; ++i)
        {
            chambers.insertLast(scene::find("Chamber " + i));
            loaded.insertLast(scene::find("Loaded " + i));
        }
        for (int i = 1; i <= PLAYER_HEALTH; ++i)
            hearts.insertLast(scene::find("Heart " + i));
        gold = Pool("Gold Sparks");
        red = Pool("Red Sparks");
        dust = Pool("Dust");
        blue = Pool("Blue Sparks");
        for (uint i = 0; i < soundNames.length(); ++i)
            sounds.insertLast(Pool(soundNames[i] + " Sound"));
    }

    void show(Survival@ match, float dt)
    {
        for (uint i = 0; i < match.events.list.length(); ++i)
            tell(match, match.events.list[i]);
        look(match, dt);
        showRounds(match);
        showMachines(match, dt);
        showMarks(match);
        showGun(match.player, dt);
        voice(match);

        messageFor -= dt;
        vec4 tint = message.text.color;
        tint.w = math::clamp(messageFor * 1.5f, 0.0f, 1.0f);
        message.text.color = tint;
    }

    private void play(const string &in name, const vec3 &in at)
    {
        sounds[uint(soundNames.find(name))].sound(at);
    }

    private void say(const string &in words, float seconds)
    {
        message.text.content = words;
        messageFor = seconds;
    }

    private void tell(Survival@ match, Event@ e)
    {
        bool mine = e.who !is null && e.who.person;
        switch (e.what)
        {
        case FIRED:
            play("Fire", e.at);
            if (mine)
            {
                kick = 1.0f;
                shake = math::max(shake, 0.15f);
            }
            break;
        case LANDED:
            play("Land", e.at);
            dust.burst(e.at, 14);
            break;
        case GRASPED:
            play("Grasp", e.at);
            reach = 1.0f;
            break;
        case CAUGHT:
            play("Caught", e.at);
            gold.burst(e.at, 26);
            reach = 1.0f;
            break;
        case STOPPED:
            play("Stopped", e.at);
            blue.burst(e.at, 24);
            break;
        case FETCHED: play("Fetched", e.at); break;
        case EMPTY: play("Empty", e.at); break;
        case CHARGING: play("Charging", e.at); break;
        case STRUCK:
            play("Struck", e.at);
            pain = 1.0f;
            shake = 1.0f;
            break;
        case DIED:
            play(mine ? "Struck" : "Broke", e.at);
            // Sparks at one's own eyes are discs as wide as the screen.
            if (mine)
                pain = 1.0f;
            else
            {
                gold.burst(e.at, 40);
                red.burst(e.at, 60);
            }
            shake = math::max(shake, mine ? 1.0f : 0.3f);
            if (!mine && e.by !is null && !e.by.person)
                say("SHOT BY THEIR OWN", 1.6f);
            break;
        case WAVE_CAME:
            play("Wave", e.at * RADIUS);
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
        shake = math::max(0.0f, shake - dt * 2.2f);
        pain = math::max(match.over ? 0.35f : 0.0f, pain - dt * 1.8f);
        hurt.sprite.tint = vec4(0.7f, 0.03f, 0.02f, 0.45f * pain);
        if (match.over)
            fallen = math::min(1.0f, fallen + dt * 1.6f);
        vec3 jolt = vec3(random::range(-1.0f, 1.0f), random::range(-1.0f, 1.0f), random::range(-1.0f, 1.0f)) *
                    (shake * shake * 0.09f);
        vec3 eye = p.eye() - p.up * (fallen * fallen * (p.tall - 0.45f));
        camera.transform.position = eye + jolt;
        camera.transform.rotation = math::lookRotation(p.look(), (p.up + p.right() * (fallen * 0.6f)).normalized());
        vec3 ahead = eye + p.look() * 6.0f;
        gold.wait(ahead);
        red.wait(ahead);
        dust.wait(ahead);
        blue.wait(ahead);
    }

    private void showRounds(Survival@ match)
    {
        for (uint i = 0; i < rounds.length(); ++i)
        {
            Round@ r = match.rounds.all[i];
            Transform t = rounds[i].transform;
            // One not in play is kept in the middle of the moon.
            if (r.flight == SPARE)
            {
                t.position = vec3(0);
                continue;
            }
            t.position = r.at;
            vec3 up = r.at.normalized();
            vec3 way = r.way;
            if (r.flight == LYING || math::abs(dot(way, up)) > 0.98f)
                way = anyWay(up);
            t.rotation = math::lookRotation(way, up);
            t.scale = vec3(1.0f, 1.0f, r.flight == LYING ? 0.2f : 1.0f);
            if (i < beams.length())
                beams[i].transform.scale = r.flight == LYING ? vec3(0.045f, BEAM_TALL * 0.5f, 0.225f) : vec3(0.0001f);
        }
    }

    private void showMachines(Survival@ match, float dt)
    {
        for (int i = int(machines.length()) - 1; i >= 0; --i)
        {
            if (match.bodies.findByRef(machines[i].body) >= 0)
                continue;
            machines[i].whole.destroy();
            machines.removeAt(uint(i));
        }
        for (uint i = 0; i < match.bodies.length(); ++i)
        {
            Body@ b = match.bodies[i];
            if (b.person)
                continue;
            MachineLook@ m = lookOf(b);
            m.age += dt;
            Transform t = m.whole.transform;
            t.position = b.at(0.05f + 0.04f * math::sin(m.age * 5.0f));
            // A model's own up is its -Y.
            t.rotation = math::lookRotation(b.ahead, -b.up) *
                         quat(math::sin(m.age * 7.0f) * 0.03f * math::min(1.0f, b.velocity.length()), vec3(0, 0, 1));
            if (m.eye.valid)
            {
                float w = b.warning;
                m.eye.sprite.size = vec2(0.9f + 1.5f * w * w);
                m.eye.sprite.tint = vec4(1.6f + 3.0f * w, 0.35f + 1.6f * w * w, 0.12f + 0.9f * w * w, 0.75f + 0.25f * w);
            }
        }
    }

    private MachineLook@ lookOf(Body@ b)
    {
        for (uint i = 0; i < machines.length(); ++i)
            if (machines[i].body is b)
                return machines[i];
        MachineLook made;
        @made.body = b;
        made.whole = scene::spawn(b.shielded ? walker : machine, b.at(0.0f));
        Entity[] eyes = scene::findAll("Machine Eye");
        for (uint i = 0; i < eyes.length(); ++i)
            if (eyes[i].parent == made.whole)
                made.eye = eyes[i];
        machines.insertLast(made);
        return made;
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

    private void showGun(Body@ p, float dt)
    {
        kick = math::max(0.0f, kick - dt * 7.0f);
        reach = math::max(0.0f, reach - dt * 4.0f);
        gun.transform.position = vec3(0.30f - 0.12f * reach, -0.23f + 0.10f * reach - 0.012f * p.velocity.length() / RUN,
                                      -0.62f + 0.10f * kick * kick);
        gun.transform.rotation = quat(0.22f * kick * kick, vec3(1, 0, 0)) * quat(0.05f + 0.5f * reach, vec3(0, 1, 0));
        for (uint i = 0; i < chambers.length(); ++i)
        {
            bool full = int(i) < p.gun;
            chambers[i].sprite.tint = full ? vec4(2.4f, 1.5f, 0.5f, 1.0f) : vec4(0.10f, 0.10f, 0.12f, 0.8f);
            loaded[i].transform.scale = vec3(full ? LOADED_SIZE : 0.0001f);
        }
        for (uint i = 0; i < hearts.length(); ++i)
            hearts[i].sprite.tint = int(i) < p.health ? vec4(0.5f, 1.7f, 2.0f, 1.0f) : vec4(0.12f, 0.05f, 0.05f, 0.8f);
    }

    // The nearest rounds in flight have the voices there are. One keeps its
    // voice until it stops flying: a voice that jumps is heard to.
    private void voice(Survival@ match)
    {
        vec3 ear = match.player.eye();
        for (uint v = 0; v < hums.length(); ++v)
        {
            Round@ r = humming[v];
            if (r is null || !r.flying())
            {
                @r = null;
                float least = 45.0f;
                for (uint i = 0; i < match.rounds.all.length(); ++i)
                {
                    Round@ other = match.rounds.all[i];
                    float far = (other.at - ear).length();
                    if (other.flying() && far < least && humming.findByRef(other) < 0)
                    {
                        least = far;
                        @r = other;
                    }
                }
                @humming[v] = r;
            }
            hums[v].transform.position = r is null ? vec3(0) : r.at;
        }
    }
}
