const int TOLD = 4;                     // of the last hits
const array<string> HEADS = {"", "POINTS", "HITS", "FAR", "OWN", "CAUGHT", "DOWN", "FARTHEST"};

// A deathmatch in words: how many points each has, what the last hits were, and at the
// end how everybody stood. And the light over whoever leads.
class Standings
{
    private Entity[] points;        // a row for each, whoever has most at the top
    private Entity[] names;
    private Entity[] lines;         // the last hits, the newest first
    private string[] told;
    private int[] whose;
    private float[] age;
    private Entity tally;           // what the player just did, or had done to them
    private float tallied = 0.0f;
    private Entity board;
    private Entity[] columns;
    private Entity light;

    void prepare()
    {
        for (int i = 1; i <= FIGHTERS; ++i)
        {
            points.insertLast(scene::find("Points " + i));
            names.insertLast(scene::find("Name " + i));
        }
        for (int i = 1; i <= TOLD; ++i)
            lines.insertLast(scene::find("Told " + i));
        told.resize(lines.length());
        whose.resize(lines.length());
        age.resize(lines.length());
        tally = scene::find("Tally");
        board = scene::find("Board");
        for (uint i = 1; i <= HEADS.length(); ++i)
            columns.insertLast(scene::find("Column " + i));
        light = scene::find("Lead Light");
        begin();
    }

    void begin()
    {
        for (uint i = 0; i < told.length(); ++i)
            told[i] = "";
        tallied = 0.0f;
        board.visible = false;
        for (uint i = 0; i < columns.length(); ++i)
            columns[i].text.content = "";
    }

    void scored(Event@ e, Body@ me)
    {
        int won = worth(e.who is e.by, e.amount);
        string from = won == NEAR_POINTS ? "" : ", FROM " + int(e.amount) + " M";
        string gained = (won > 0 ? "+" : "") + won;
        for (int i = int(told.length()) - 1; i > 0; --i)
        {
            told[i] = told[i - 1];
            whose[i] = whose[i - 1];
            age[i] = age[i - 1];
        }
        told[0] = NAMES[e.who.seat] + (e.who is e.by ? ", BY THEIR OWN" : " HIT " + NAMES[e.by.seat]) + from + "   " + gained;
        if (e.who is e.by && e.who is me)
            told[0] = "YOU, BY YOUR OWN" + from + "   " + gained;
        whose[0] = e.who.seat;
        age[0] = 0.0f;
        if (!(e.who is me) && !(e.by is me))
            return;
        tallied = 2.0f;
        tally.text.content = e.who is e.by ? "YOUR OWN" + from + "   " + gained : e.who is me ? NAMES[e.by.seat] + from + "   " + gained : NAMES[e.who.seat] + from;
        tally.text.color = e.by is me ? vec4(1.0f, 0.32f, 0.22f, 1.0f) : vec4(1.0f, 0.86f, 0.50f, 1.0f);
    }

    // `match` is null in a match of any other kind, and then there is nothing of this.
    void show(Deathmatch@ match, float dt)
    {
        tallied = math::max(0.0f, tallied - dt);
        fade(tally, tallied * 1.5f);
        for (uint i = 0; i < lines.length(); ++i)
        {
            age[i] += dt;
            vec3 c = SEATS[whose[i]];
            lines[i].text.content = match is null || match.over || age[i] > 7.0f ? "" : told[i];
            lines[i].text.color = vec4(c.x, c.y, c.z, math::clamp(7.0f - age[i], 0.0f, 0.75f));
        }
        for (uint i = 0; i < names.length(); ++i)
        {
            Fighter@ f = match is null ? null : match.order[i];
            points[i].text.content = f is null ? "" : "" + f.points;
            names[i].text.content = f is null ? "" : f.name;
            if (f is null)
                continue;
            vec3 c = SEATS[f.body.seat];
            float lit = f.body.health > 0 ? 1.0f : 0.35f;
            points[i].text.color = vec4(c.x, c.y, c.z, lit);
            names[i].text.color = vec4(c.x, c.y, c.z, lit);
        }
        Fighter@ lead = match is null || match.over ? null : match.leader();
        light.visible = lead !is null && lead.body.health > 0;
        if (light.visible)
        {
            vec3 up = lead.body.up;
            light.transform.position = lead.body.at(2.4f + 0.5f * LEAD_TALL);
            light.transform.rotation = math::lookRotation(anyWay(up), up);
        }
        if (match !is null && match.over && !board.visible)
            sum(match);
    }

    private void fade(Entity what, float by)
    {
        vec4 tint = what.text.color;
        tint.w = math::clamp(by, 0.0f, 1.0f);
        what.text.color = tint;
    }

    private void sum(Deathmatch@ match)
    {
        board.visible = true;
        for (uint i = 0; i < columns.length(); ++i)
        {
            string all = HEADS[i];
            for (uint k = 0; k < match.order.length(); ++k)
                all += "\n" + cell(match.order[k], i);
            columns[i].text.content = all;
        }
    }

    private string cell(Fighter@ f, uint column)
    {
        switch (column)
        {
        case 0: return f.name;
        case 1: return "" + f.points;
        case 2: return "" + f.hits;
        case 3: return "" + f.far;
        case 4: return "" + f.own;
        case 5: return "" + f.caught;
        case 6: return "" + f.downs;
        }
        return f.hits > 0 ? int(f.farthest) + " M" : "";
    }
}

// Minutes and seconds.
string clockOf(float seconds)
{
    int left = int(math::max(0.0f, seconds) + 0.99f);
    return left / 60 + ":" + (left % 60 < 10 ? "0" : "") + left % 60;
}
