// What the player sees and hears of it. It reads the match and never changes it.

// How a round looks: gold where it is the player's or lies there to be had, red where
// it is anybody else's, and violet at the knee.
enum Dress { GOLD, RED, VIOLET }

// A round's entity, and the parts of it that come and go.
class RoundLook
{
    private Entity whole;
    private Entity[] body;
    private Entity beam;        // over one that lies
    private Prefab[]@ dresses;
    private Dress dress;
    private Flight was = SPARE;
    private bool known = false;

    RoundLook(Prefab[]@ dresses_, Dress first)
    {
        @dresses = dresses_;
        wear(first);
    }

    private void wear(Dress as_)
    {
        if (whole.valid)
            whole.destroy();
        dress = as_;
        whole = scene::spawn(dresses[dress], vec3(0));
        body.resize(0);
        body.insertLast(partOf(whole, "Round Core"));
        body.insertLast(partOf(whole, "Round Glow"));
        beam = partOf(whole, "Round Beam");
        known = false;
    }

    void show(Round@ r, Body@ me)
    {
        Dress fits = r.flying() ? (r.low ? VIOLET : r.owner is me ? GOLD : RED) : r.flight == LYING ? GOLD : dress;
        if (fits != dress)
            wear(fits);
        if (!known || was != r.flight)
        {
            known = true;
            was = r.flight;
            // Hiding an entity leaves what hangs from it, so each part is told.
            bool seen = was != SPARE && was != CARRIED;
            whole.visible = seen;
            for (uint i = 0; i < body.length(); ++i)
                body[i].visible = seen;
            if (beam.valid)
                beam.visible = was == LYING;
        }
        if (was == SPARE || was == CARRIED)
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
    private Entity crosshair;
    private Entity waveText;
    private Entity[] marks;
    private Entity[] lowMarks;
    private Entity[] chambers;
    private Entity[] hearts;
    private RoundLook@[] rounds;
    private MachineLook@[] machines;
    private MachineLook@[] wrecks;
    private Prefab[] kinds;
    private Prefab[] dresses;
    private Standings standings;
    private Gun gun;
    private Lights lights;
    private Voices voices;
    private Pool gold;
    private Pool red;
    private Pool dust;
    private Pool blue;
    private string[] soundNames = {"Fire", "Land", "Grasp", "Caught", "Stopped", "Empty", "Struck", "Broke", "Charging",
                                   "Wave", "Still", "Lost", "Fall", "Step", "Taken"};
    private float[] levels = {0.7f, 0.7f, 0.5f, 0.8f, 0.9f, 0.6f, 0.9f, 1.0f, 0.55f, 0.5f, 0.5f, 0.6f, 0.8f, 0.30f, 0.9f};
    private Pool@[] sounds;
    // What a kind that has not been met yet asks for.
    private string[] answers = {"", "", "ONE WALKS BEHIND A SHIELD.\nTURN YOUR BACK ON IT, AND FIRE.",
                                "TICKS RUN UNDER WHAT ORBITS.\nAIM LOW, AND STEP OUT OF THE LEAP.",
                                "A SCYTHE CUTS AT THE KNEE.\nDO NOT DUCK. JUMP.",
                                "A MAGPIE TAKES WHAT LIES ABOUT.\nFOLLOW THE LIGHT, AND CATCH IT."};
    private bool[] told;
    // And what the moon itself does, each said once.
    private bool toldStone = false;
    private bool toldHole = false;
    private bool toldNight = false;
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
    private Entity[] stoneGlows;        // over the faces of the monoliths, lit as they turn a round
    private float[] ringing;
    private Settings@ settings;
    private float circled = 0.0f;       // round the moon, behind the title

    // `kinds_` has the prefab of each kind of machine at its number, and a rival's first.
    void prepare(const Prefab &in mine, const Prefab &in theirs, const Prefab &in low, Prefab[]@ kinds_, Settings@ with)
    {
        @settings = with;
        kinds = kinds_;
        told.resize(KINDS);
        camera = scene::find("Camera");
        glass = scene::find("Glass");
        message = scene::find("Message");
        hurt = scene::find("Hurt");
        hit = scene::find("Hit");
        crosshair = scene::find("Crosshair");
        stoneGlows = scene::findAll("Stone Glow");
        ringing.resize(stoneGlows.length());
        waveText = scene::find("Wave Text");
        dresses.insertLast(mine);
        dresses.insertLast(theirs);
        dresses.insertLast(low);
        for (int i = 0; i < ROUND_SLOTS; ++i)
            rounds.insertLast(RoundLook(dresses, i < PLAYER_SLOTS ? GOLD : RED));
        marks = scene::findAll("Arrowhead");
        lowMarks = scene::findAll("Low Mark");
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
        standings.prepare();
    }

    // A frame of the match's own time. A hit that matters holds it for a moment,
    // which is what makes it land.
    float slowed(float dt)
    {
        held -= dt;
        return held > 0.0f ? dt * HELD_PACE : dt;
    }

    // `dt` is the player's time, and `slow` the match's. `outside` is behind the title: the
    // moon from above it, and those on it at play by themselves.
    void show(Match@ match, float dt, float slow, bool outside = false)
    {
        normal = math::radians(settings.wide);
        if (outside)
        {
            showOutside(match, dt, slow);
            return;
        }
        for (uint i = 0; i < match.events.list.length(); ++i)
            tell(match, match.events.list[i]);
        look(match, dt);
        for (uint i = 0; i < rounds.length(); ++i)
            rounds[i].show(match.rounds.all[i], match.player);
        showMachines(match, slow);
        showWrecks(match.player, slow);
        showMarks(match);
        showCounts(match.player);
        steps(match.player, dt);
        gun.show(match.player, dt);
        showPlace(match, dt);
        lights.showDay(match.rounds.moon, match.player.up);
        lights.show(match.rounds, match.player, dt);
        voices.show(match.rounds, match.player, dt);
        voices.showFeet(match.bodies, match.player, dt);
        standings.show(cast<Deathmatch>(match), dt);
        Deathmatch@ duel = cast<Deathmatch>(match);
        if (duel !is null)
            waveText.text.content = clockOf(duel.left) + "   TO " + POINTS_TO_WIN;

        messageFor -= dt;
        vec4 tint = message.text.color;
        tint.w = math::clamp(messageFor * 1.5f, 0.0f, 1.0f);
        message.text.color = tint;
    }

    // As wide as the settings have it, while everything else is held still.
    void widen()
    {
        normal = math::radians(settings.wide);
        camera::fieldOfView = normal;
        glass.transform.position = vec3(0);
    }

    // Only what is seen from there: nobody's gun, nor anything that hangs before an eye.
    private void showOutside(Match@ match, float dt, float slow)
    {
        for (uint i = 0; i < match.events.list.length(); ++i)
        {
            Event@ e = match.events.list[i];
            if (e.what == RUN_BEGAN)
                clean();
            else if (e.what == FIRED || e.what == STRUCK || e.what == DIED)
                lights.flash(e.at, vec3(1.0f, 0.55f, 0.25f), e.what == FIRED ? 30.0f : 90.0f, 0.35f);
            if (e.what == DIED)
                red.burst(e.at, 60);
        }
        circled += dt * TITLE_TURNS;
        // About an axis that leans, so the ground's night side comes round too.
        vec3 axis = vec3(0.25f, -1.0f, 0.10f).normalized();
        vec3 from = quat(circled, axis) * vec3(0.0f, -0.35f, 1.0f).normalized();
        vec3 eye = from * (RADIUS * TITLE_FROM);
        vec3 right = cross(-from, axis).normalized();
        // Looking past its left side leaves that half of the picture to the words.
        camera.transform.position = eye;
        camera.transform.rotation = math::lookRotation((right * (-RADIUS * TITLE_ASIDE) - eye).normalized(), axis);
        camera::fieldOfView = math::radians(TITLE_WIDE);
        gun.away();
        hideMarks();
        for (uint i = 0; i < rounds.length(); ++i)
            rounds[i].show(match.rounds.all[i], match.player);
        showMachines(match, slow, true);
        showWrecks(match.player, slow);
        lights.showDay(match.rounds.moon, match.player.up);
        lights.show(match.rounds, match.player, dt);
        voices.hush();
    }

    private void clean()
    {
        for (uint i = 0; i < wrecks.length(); ++i)
            wrecks[i].whole.destroy();
        wrecks.resize(0);
    }

    private void hideMarks()
    {
        crosshair.sprite.tint = vec4(0);
        hit.visible = false;
        for (uint i = 0; i < marks.length(); ++i)
            marks[i].sprite.tint = vec4(0);
        for (uint i = 0; i < lowMarks.length(); ++i)
            lowMarks[i].sprite.tint = vec4(0);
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
        if (settings.rumbles && input::usingGamepad)
            input::gamepad.rumble(low, high, seconds);
    }

    private void hold(float seconds) { held = math::max(held, seconds); }

    // How loud what happened to somebody else is, of a sound that has no place.
    private float near(const vec3 &in at, Body@ me) { return math::min(1.0f, 5.0f / math::max(1.0f, (at - me.eye()).length())); }

    private void marked(const vec3 &in tint)
    {
        hitFor = 0.28f;
        hitTint = tint;
    }

    private void tell(Match@ match, Event@ e)
    {
        Body@ p = match.player;
        bool mine = e.who is p;
        bool byMe = e.by is p;
        Survival@ waves = cast<Survival>(match);
        Deathmatch@ duel = cast<Deathmatch>(match);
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
                play("Fire", e.at, 1.0f, e.who.low ? 0.55f : e.who.person ? 0.92f : 0.78f);
                lights.flash(e.at, e.who.low ? vec3(0.75f, 0.2f, 1.0f) : vec3(1.0f, 0.25f, 0.10f), 14.0f, 0.12f);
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
            if (mine)
                shake = math::max(shake, 0.32f * (1.0f - e.amount / 2.5f));
            break;
        case GRASPED:
            if (!mine)
                break;
            play("Grasp", e.at);
            gun.reached();
            break;
        case CAUGHT:
            play("Caught", e.at, mine ? 1.0f : near(e.at, p));
            gold.burst(e.at, 26);
            lights.flash(e.at, vec3(1.0f, 0.72f, 0.30f), 14.0f, 0.25f);
            if (!mine)
                break;
            gun.reached();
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
        case TURNED:
            // The same plate struck, an octave and more lower: something large.
            play("Stopped", e.at, 0.9f, 0.40f);
            blue.burst(e.at, 8);
            lights.flash(e.at, byMe ? vec3(1.0f, 0.66f, 0.28f) : vec3(1.0f, 0.3f, 0.15f), 26.0f, 0.35f);
            for (uint i = 0; i < stoneGlows.length(); ++i)
                if ((stoneGlows[i].transform.worldPosition - e.at).length() < STONE_TALL)
                    ringing[i] = 1.0f;
            if (byMe && !toldStone)
            {
                toldStone = true;
                say("STONE TURNS A ROUND.\nIT WILL BE BACK AT THE STONE.", 4.0f);
            }
            break;
        case FETCHED: play("Caught", e.at, mine ? 0.4f : 0.3f * near(e.at, p), 1.5f); break;
        case EMPTY:
            if (mine)
                play("Empty", e.at);
            break;
        case TAKEN:
            play("Taken", e.at);
            gold.burst(e.at, 10);
            break;
        case SEIZED:
            play("Caught", e.at);
            gun.reached();
            break;
        case CHARGING: play("Charging", e.at, 1.0f, whine(e.who.kind)); break;
        case TOUCHED:
            if (!mine)
            {
                dust.burst(e.at, 8);
                break;
            }
            play("Step", e.at, 2.2f, 0.65f);
            gun.landed(e.amount);
            dip = math::min(1.0f, e.amount / 8.0f);
            break;
        case STRUCK:
            if (!mine)
            {
                // Hit, and still standing: the sound of one that breaks, cut short and higher.
                play("Broke", e.at, 0.45f, 1.7f);
                red.burst(e.at, 30);
                lights.flash(e.at, vec3(1.0f, 0.45f, 0.20f), 26.0f, 0.20f);
                if (byMe)
                {
                    hold(CATCH_HOLDS);
                    marked(vec3(2.2f, 1.6f, 0.5f));
                }
                break;
            }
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
            play("Broke", e.at, 1.0f, e.who.shielded ? 0.82f : e.who.frail ? 1.35f : 1.0f);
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
            else if (waves !is null)
                say("SHOT BY THEIR OWN", 1.6f);
            break;
        case WAVE_CAME:
            play("Wave", e.at * RADIUS, 1.0f, 1.0f);
            waveText.text.content = "WAVE " + waves.wave;
            {
                uint newest = uint(e.amount);
                if (answers[newest].length() > 0 && !told[newest])
                    say(answers[newest], 6.0f);
                told[newest] = true;
            }
            break;
        case WAVE_GONE:
            play("Still", e.at * RADIUS);
            say("STILL.   YOURS ARE NOT.", 2.2f);
            break;
        case RUN_BEGAN:
            waveText.text.content = "";
            standings.begin();
            clean();
            say(duel is null ? "TWELVE ROUNDS.\nTHEY COME BACK." : "SIX OF YOU, EIGHT ROUNDS EACH.\nFROM BEYOND THE HORIZON, A HIT IS TWO.",
                duel is null ? 3.5f : 5.0f);
            break;
        case RUN_LOST:
            play("Lost", e.at * RADIUS);
            say("", 0.0f);
            break;
        case SCORED:
            standings.scored(e, p);
            break;
        case LED:
            if (mine)
            {
                play("Wave", e.at * RADIUS);
                say("YOU LEAD.\nTHEY SEE YOUR LIGHT.", 2.5f);
            }
            break;
        case RETURNED:
            if (mine)
            {
                play("Still", e.at * RADIUS, 0.7f);
                say("", 0.0f);
            }
            break;
        case MATCH_OVER:
            play(e.who is p ? "Still" : "Lost", e.at * RADIUS);
            say("", 0.0f);
            break;
        }
    }

    // What the place the player is in does for them, and the stones that ring.
    private void showPlace(Match@ match, float dt)
    {
        Body@ p = match.player;
        bool dark = match.rounds.moon.dark(p.up);
        bool hidden = dark && p.sinceFired > SHOWN_FOR;
        crosshair.sprite.tint = match.over ? vec4(0.0f) : hidden ? vec4(0.30f, 0.60f, 1.0f, 0.55f) : vec4(1.0f, 0.95f, 0.85f, 0.9f);
        if (dark && !toldNight && messageFor <= 0.0f)
        {
            toldNight = true;
            say("NIGHT.   THEY SEE HALF AS FAR,\nUNTIL YOU FIRE.", 4.5f);
        }
        if (p.under(ORBIT_HEIGHT) && p.standing() && !toldHole && messageFor <= 0.0f)
        {
            toldHole = true;
            say("DOWN HERE, WHAT ORBITS PASSES OVER.\nWHAT FALLS IN, STAYS IN.", 4.0f);
        }
        for (uint i = 0; i < stoneGlows.length(); ++i)
        {
            ringing[i] = math::max(0.0f, ringing[i] - dt * 0.8f);
            float lit = ringing[i] * ringing[i];
            stoneGlows[i].visible = lit > 0.0f;
            stoneGlows[i].sprite.tint = vec4(2.2f, 1.25f, 0.45f, 0.85f * lit);
        }
    }

    // How high each kind's warning is: a tick's is short, and a scythe's is slow.
    private float whine(Kind kind)
    {
        return kind == WALKER ? 0.7f : kind == TICK ? 1.8f : kind == SCYTHE ? 0.5f : 1.0f;
    }

    private void look(Match@ match, float dt)
    {
        Body@ p = match.player;
        bool down = p.health <= 0;
        shake = math::max(0.0f, shake - dt * 2.6f);
        pain = math::max(down ? 0.35f : 0.0f, pain - dt * 1.8f);
        dip = math::max(0.0f, dip - dt * 4.0f);
        hitFor = math::max(0.0f, hitFor - dt);
        hurt.sprite.tint = vec4(0.7f, 0.03f, 0.02f, 0.45f * pain);
        float shown = hitFor / 0.28f;
        hit.visible = shown > 0.0f;
        hit.sprite.tint = vec4(hitTint.x, hitTint.y, hitTint.z, math::min(1.0f, shown * 1.6f));
        hit.sprite.size = vec2(0.060f + 0.035f * shown * shown);
        fallen = down ? math::min(1.0f, fallen + dt * 1.6f) : 0.0f;
        vec3 jolt = vec3(random::range(-1.0f, 1.0f), random::range(-1.0f, 1.0f), random::range(-1.0f, 1.0f)) *
                    (settings.shakes ? shake * shake * 0.08f : 0.0f);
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

    // `all` when it is seen through nobody's eyes.
    private void showMachines(Match@ match, float dt, bool all = false)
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
        {
            if (match.bodies[i] is match.player && !all)
                continue;
            MachineLook@ m = lookOf(match.bodies[i]);
            m.walk(dt);
            Figure@ figure = cast<Figure>(m);
            // The table names everybody once it is over, and a name shows through it.
            if (figure !is null)
                figure.nameTo(match.over || all ? null : match.player, match.rounds.moon);
        }
    }

    private MachineLook@ lookOf(Body@ b)
    {
        for (uint i = 0; i < machines.length(); ++i)
            if (machines[i].body is b)
                return machines[i];
        Entity whole = scene::spawn(kinds[b.kind], b.at(0.0f));
        machines.insertLast(b.person ? Figure(b, whole) : MachineLook(b, whole));
        return machines[machines.length() - 1];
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
    // ahead, down is behind. One with a bar under it is a round to jump.
    private void showMarks(Match@ match)
    {
        Body@ p = match.player;
        bool blind = match.over || p.health <= 0;
        uint used = 0;
        uint usedLow = 0;
        for (uint i = 0; i < match.rounds.all.length(); ++i)
        {
            Round@ r = match.rounds.all[i];
            float due = blind || p.under(r.height) ? -1.0f : match.rounds.passes(r, p.up, 1.6f, 1.5f);
            if (due < 0.0f)
                continue;
            float near = 1.0f - due / 1.5f;
            if (r.low && usedLow < lowMarks.length())
                point(lowMarks[usedLow++], p, r.at, near, vec3(0.85f, 0.35f, 1.3f));
            else if (!r.low && used < marks.length())
                point(marks[used++], p, r.at, near, r.owner is p ? vec3(1.0f, 0.78f, 0.35f) : vec3(1.0f, 0.25f, 0.15f));
        }
        for (uint i = 0; i < match.bodies.length() && used < marks.length() && !blind; ++i)
        {
            Body@ b = match.bodies[i];
            float far = b.kind == TICK ? walk(b.up, p.up) : 100.0f;
            if (far < TICK_WARNS && dot((b.chest() - p.eye()).normalized(), p.look()) < 0.75f)
                point(marks[used++], p, b.chest(), 1.0f - far / TICK_WARNS, vec3(0.75f, 1.2f, 0.15f));
        }
        for (uint i = used; i < marks.length(); ++i)
            marks[i].sprite.tint = vec4(0);
        for (uint i = usedLow; i < lowMarks.length(); ++i)
            lowMarks[i].sprite.tint = vec4(0);
    }

    private void point(Entity mark, Body@ p, const vec3 &in at, float near, const vec3 &in tint)
    {
        vec3 to = at - p.eye();
        float angle = math::atan2(dot(to, p.right()), dot(to, p.ahead));
        mark.transform.position = vec3(math::sin(angle), math::cos(angle), 0) * (0.17f - 0.05f * near) + vec3(0, 0, -1);
        mark.transform.rotation = quat(-angle, vec3(0, 0, 1));
        mark.sprite.tint = vec4(tint.x, tint.y, tint.z, 0.25f + 0.75f * near);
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
