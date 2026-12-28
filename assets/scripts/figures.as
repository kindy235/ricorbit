// The colour of whoever has each seat in a deathmatch, the player's gold first. None is
// red: what is red is coming at you.
const array<vec3> SEATS = {vec3(1.0f, 0.74f, 0.32f), vec3(0.30f, 0.85f, 1.0f), vec3(0.45f, 1.0f, 0.40f), vec3(1.0f, 0.42f, 0.86f),
                           vec3(0.92f, 0.94f, 1.0f), vec3(0.58f, 0.52f, 1.0f)};

const float HIP = 0.84f;                // above the feet, standing
const float HIP_CROUCHED = 0.27f;
const float BONE = 0.43f;               // of a leg, of which it has two
const float STEP = 0.40f;               // how far a foot goes ahead of the hip, at a run

// The turn that takes one direction to another by the shortest way.
quat between(const vec3 &in from, const vec3 &in to)
{
    vec3 axis = cross(from, to);
    return axis.length() < 0.0001f ? quat() : quat(math::atan2(axis.length(), dot(from, to)), axis);
}

// Somebody else in a deathmatch: a suit, posed by what its body does. It crouches as low
// as the rules have it, looks where it aims, and puts out a hand when it tries to catch.
// A model's up is its -Y and ahead its -Z, so a place in it is (left, down, back).
class Figure : MachineLook
{
    private Entity head;
    private Entity aim;             // the arm with the gun
    private Entity hand;            // and the one that catches
    private Entity lamp;            // on its back
    private Entity name;
    private Entity[] thighs;
    private Entity[] shins;
    private float reach = 0.0f;
    private float strode = 0.0f;    // how much of a run it is at
    private vec3 going = vec3(0, 0, -1);

    Figure(Body@ of, const Entity &in made)
    {
        super(of, made);
        head = partOf(made, "Figure Head");
        aim = partOf(made, "Figure Aim");
        hand = partOf(made, "Figure Hand");
        lamp = partOf(made, "Figure Lamp");
        name = partOf(made, "Figure Name");
        thighs = partsOf(made, "Figure Thigh");
        shins = partsOf(made, "Figure Shin");
        glows = SEATS[of.seat] * 1.5f;
        name.text.content = NAMES[of.seat];
        name.text.color = vec4(SEATS[of.seat].x, SEATS[of.seat].y, SEATS[of.seat].z, 0.9f);
        eye.sprite.tint = vec4(glows.x, glows.y, glows.z, 0.8f);
        lamp.sprite.tint = vec4(glows.x, glows.y, glows.z, 0.8f);
    }

    void walk(float dt) override
    {
        Body@ b = body;
        float pace = b.velocity.length();
        kick = math::max(0.0f, kick - dt * 6.0f);
        rough += (drawnAt(b.up) - b.floor - rough) * ease(10.0f, dt);
        facing = math::lookRotation(b.ahead, -b.up);
        whole.transform.position = b.up * (RADIUS + rough + b.height);
        whole.transform.rotation = facing;

        // Bent at the hip as it goes down, and leaning a little into a run.
        float low = 1.0f - math::clamp((b.tall - CROUCHED) / (TALL - CROUCHED), 0.0f, 1.0f);
        strode += ((b.standing() ? math::min(1.0f, pace / RUN) : 0.0f) - strode) * ease(10.0f, dt);
        if (pace > 0.3f)
            going = vec3(-dot(b.velocity, b.right()), 0, -dot(b.velocity, b.ahead)) * (1.0f / pace);
        stride += pace * dt * 0.5f * math::PI / STEP;
        float high = math::lerp(HIP, HIP_CROUCHED, low) - 0.05f * strode + 0.03f * strode * math::abs(math::cos(stride));
        vec3 hip = vec3(0, -high, 0.27f * low);
        quat bent = quat(0.95f * low + 0.16f * strode * math::max(0.0f, -going.z), vec3(1, 0, 0));
        hull.transform.position = hip;
        hull.transform.rotation = bent;
        quat looks = quat(-b.pitch, vec3(1, 0, 0));
        vec3 neck = hip + bent * vec3(0, -0.66f, 0);
        head.transform.position = neck;
        head.transform.rotation = quat(-0.8f * b.pitch, vec3(1, 0, 0));
        lens.transform.position = neck + head.transform.rotation * vec3(0, -0.14f, -0.07f);
        lens.transform.rotation = head.transform.rotation;
        eye.transform.position = neck + head.transform.rotation * vec3(0, -0.14f, -0.24f);
        lamp.transform.position = hip + bent * vec3(0, -0.46f, 0.36f);
        aim.transform.position = hip + bent * vec3(-0.25f, -0.52f, 0) + looks * vec3(0, 0, 0.12f * kick * kick);
        aim.transform.rotation = quat(-b.pitch - 0.25f * kick * kick, vec3(1, 0, 0));
        // It hangs across to the gun, and goes out ahead with the fingers wide.
        reach += ((b.grasping() ? 1.0f : 0.0f) - reach) * ease(b.grasping() ? 30.0f : 7.0f, dt);
        hand.transform.position = hip + bent * vec3(0.25f, -0.52f, 0);
        hand.transform.rotation = looks * quat(math::lerp(0.55f, -0.30f, reach), vec3(1, 0, 0)) * quat(math::lerp(0.62f, 0.0f, reach), vec3(0, 1, 0));

        for (uint i = 0; i < thighs.length(); ++i)
        {
            float out_ = i == 0 ? 0.13f : -0.13f;
            float turn = stride + math::PI * i;
            // Back along the ground, and up and over to where it began.
            vec3 foot = going * (STEP * strode * math::cos(turn)) + vec3(out_, -0.20f * strode * math::max(0.0f, -math::sin(turn)), 0);
            if (!b.standing())
                foot = vec3(out_, -0.22f - 0.10f * i, 0.16f - 0.30f * i);
            foot = foot + vec3(0.10f * (i == 0 ? low : -low), 0, -0.10f * low);
            leg(i, hip + vec3(out_, 0, 0), foot);
        }
        name.transform.position = vec3(0, -(b.tall + 0.34f), 0);
    }

    // Two bones from the hip to the foot, with the knee ahead of them.
    private void leg(uint i, const vec3 &in from, const vec3 &in foot)
    {
        vec3 way = foot - from;
        float far = math::clamp(way.length(), 0.05f, 1.99f * BONE);
        way = way.normalized();
        vec3 ahead = vec3(0, 0, -1);
        ahead = (ahead - way * dot(ahead, way)).normalized();
        vec3 knee = from + way * (0.5f * far) + ahead * math::sqrt(BONE * BONE - 0.25f * far * far);
        const vec3 hangs = vec3(0, 1, 0);
        thighs[i].transform.position = from;
        thighs[i].transform.rotation = between(hangs, (knee - from).normalized());
        shins[i].transform.position = knee;
        shins[i].transform.rotation = between(hangs, (from + way * far - knee).normalized());
    }

    // Text is drawn over whatever stands before it, so a name is shown only to somebody
    // who can see whose it is, or it would tell where everybody is through the moon.
    void nameTo(Body@ me, Moon@ moon)
    {
        bool seen = me !is null && me.health > 0 && moon.shows(body, me, FOE_SEES);
        if (name.visible != seen)
            name.visible = seen;
    }

    protected void takeApart() override
    {
        name.visible = false;
        lamp.visible = false;
        pieces.insertLast(Piece(hull, vec3(0, -0.33f, 0), vec3(0, 0, 1), 0.17f, 0.35f));
        pieces.insertLast(Piece(head, vec3(0, -0.13f, 0), vec3(1, 0, 0), 0.17f, 1.0f));
        pieces.insertLast(Piece(aim, vec3(0, 0, -0.45f), vec3(1, 0, 0), 0.06f, 0.9f));
        pieces.insertLast(Piece(hand, vec3(0, 0, -0.30f), vec3(1, 0, 0), 0.06f, 1.1f));
        for (uint i = 0; i < thighs.length(); ++i)
        {
            pieces.insertLast(Piece(thighs[i], vec3(0, 0.2f, 0), vec3(0, 0, 1), 0.09f, 0.8f));
            pieces.insertLast(Piece(shins[i], vec3(0, 0.2f, 0), vec3(0, 0, 1), 0.08f, 1.0f));
        }
        pieces.insertLast(Piece(lens, vec3(0), vec3(0, 1, 0), 0.13f, 1.2f));
    }
}
