// Which screen is up, what is written on it, and what the player asked for there. What
// they look like is tools/make_screens.py's, and game.as does what was asked.
enum Wish { NOTHING, WAVES, DEATHMATCH, AGAIN, TITLE, LEAVE }

class Screens
{
    private Entity title;
    private Entity stopped;         // the pause
    private Entity ending;
    private Entity hud;
    private Entity up;              // whichever of them it is
    private Entity keys;
    private Entity options;
    private Entity[] asides;        // the controls, the settings and the credits, from the title or the pause
    private Entity aside;           // and which of those is in its place, if one is
    private Settings@ settings;
    private Controls@ controls;
    private InputAction stop = input::action("pause");

    void prepare(Settings@ with, Controls@ pressed)
    {
        @settings = with;
        @controls = pressed;
        title = scene::find("Title");
        stopped = scene::find("Pause");
        ending = scene::find("Ending");
        hud = scene::find("Screen");
        keys = scene::find("Controls");
        options = scene::find("Settings");
        asides.insertLast(keys);
        asides.insertLast(options);
        asides.insertLast(scene::find("Credits"));
        for (uint i = 0; i < asides.length(); ++i)
            asides[i].visible = false;
        play();
    }

    bool atTitle { get const { return up == title; } }
    bool paused { get const { return up == stopped; } }
    bool setting { get const { return aside.valid && aside == options; } }

    // The game, with nothing over it.
    void play()
    {
        only(hud);
        input::cursorMode = CursorMode::Locked;
    }

    void showTitle()
    {
        only(title);
        int wave = save::getInt("best wave");
        title.child("Best").text.content = wave == 0 ? "" : "BEST RUN   WAVE " + wave + ",  " + save::getInt("best broken") + " BROKEN";
    }

    void end(Match@ match)
    {
        if (ending.visible)
            return;
        Survival@ waves = cast<Survival>(match);
        Deathmatch@ duel = cast<Deathmatch>(match);
        only(ending);
        ending.child("Body/Board").visible = duel !is null;
        if (duel !is null)
        {
            Fighter@ won = duel.order[0];
            write(won.body is match.player ? "YOU WIN" : won.name + " WINS", "" + won.points + " POINTS");
            return;
        }
        int before = save::getInt("best wave");
        bool best = waves.wave > before || (waves.wave == before && waves.broken > save::getInt("best broken"));
        if (best)
        {
            save::setInt("best wave", waves.wave);
            save::setInt("best broken", waves.broken);
        }
        write("WAVE " + waves.wave, "" + waves.broken + (waves.broken == 1 ? " MACHINE BROKEN" : " MACHINES BROKEN") + (best && before > 0 ? ".  YOUR BEST" : ""));
    }

    // Asked once a frame.
    Wish asked()
    {
        if (aside.valid)
        {
            if (aside == options)
                settings.read(options.child("Rows"));
            else if (aside == keys)
                controls.write();
            if (ui::wasChosen("done"))
            {
                aside.visible = false;
                up.visible = true;
                ui::focused = up.child("Choices/To " + aside.name);     // where they came from
                aside = Entity();
            }
            return NOTHING;
        }
        for (uint i = 0; i < asides.length(); ++i)
        {
            if (!ui::wasChosen(asides[i].name))
                continue;
            // In place of it and not over it: what is set is seen in the picture behind.
            aside = asides[i];
            settings.write(options.child("Rows"));
            controls.write();
            aside.visible = true;
            up.visible = false;
            return NOTHING;
        }
        if (ui::wasChosen("go on"))
            play();
        else if (hud.visible && stop.wasPressed())
            only(stopped);
        return ui::wasChosen("waves") ? WAVES : ui::wasChosen("deathmatch") ? DEATHMATCH : ui::wasChosen("again") ? AGAIN :
               ui::wasChosen("title") ? TITLE : ui::wasChosen("leave") ? LEAVE : NOTHING;
    }

    private void write(const string &in what, const string &in more)
    {
        ending.child("What").text.content = what;
        ending.child("More").text.content = more;
    }

    // A screen comes up with the keys on its first choice, by itself.
    private void only(const Entity &in screen)
    {
        up = screen;
        title.visible = title == screen;
        stopped.visible = stopped == screen;
        ending.visible = ending == screen;
        hud.visible = hud == screen;
        input::cursorMode = CursorMode::Normal;
    }
}
