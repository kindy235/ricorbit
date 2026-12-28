// What the player chose once for every game. The engine keeps it from one to the next.
class Settings
{
    float volume = 0.8f;
    float look = 1.0f;              // times the ordinary
    float wide = 78.0f;             // the view, from its bottom to its top, in degrees
    bool upsideDown = false;
    bool shakes = true;
    bool rumbles = true;

    void load()
    {
        volume = save::getFloat("volume", volume);
        look = save::getFloat("look", look);
        wide = save::getFloat("wide", wide);
        upsideDown = save::getBool("upside down", upsideDown);
        shakes = save::getBool("shakes", shakes);
        rumbles = save::getBool("rumbles", rumbles);
        audio::volume = volume;
    }

    // What the screen shows as it opens. A row is a name and, in it, what is set.
    void write(const Entity &in rows)
    {
        rows.child("Volume/Set").range.value = volume;
        rows.child("Look/Set").range.value = look;
        rows.child("Wide/Set").range.value = wide;
        rows.child("Upside Down/Set").toggle.on = upsideDown;
        rows.child("Shakes/Set").toggle.on = shakes;
        rows.child("Rumbles/Set").toggle.on = rumbles;
        say(rows);
    }

    // Heard and seen as it is moved, so there is nothing to accept.
    void read(const Entity &in rows)
    {
        if (!ui::wasChosen("set"))
            return;
        volume = rows.child("Volume/Set").range.value;
        look = rows.child("Look/Set").range.value;
        wide = rows.child("Wide/Set").range.value;
        upsideDown = rows.child("Upside Down/Set").toggle.on;
        shakes = rows.child("Shakes/Set").toggle.on;
        rumbles = rows.child("Rumbles/Set").toggle.on;
        audio::volume = volume;
        save::setFloat("volume", volume);
        save::setFloat("look", look);
        save::setFloat("wide", wide);
        save::setBool("upside down", upsideDown);
        save::setBool("shakes", shakes);
        save::setBool("rumbles", rumbles);
        say(rows);
    }

    private void say(const Entity &in rows)
    {
        rows.child("Volume/Says").text.content = "" + int(volume * 100.0f + 0.5f);
        rows.child("Look/Says").text.content = "" + int(look * 100.0f + 0.5f);
        rows.child("Wide/Says").text.content = "" + int(wide + 0.5f);
    }
}
