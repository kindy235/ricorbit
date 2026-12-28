// Which screen is up, what is written on it, and what the player asked for there. What
// they look like is tools/make_screens.py's, and game.as does what was asked.
enum Wish { NOTHING, WAVES, DEATHMATCH, AGAIN, TITLE, LEAVE }

class Screens
{
    private Entity title;
    private Entity stopped;         // the pause
    private Entity options;         // from the title or the pause
    private Entity credits;         // from the title
    private Entity ending;
    private Entity hud;
    private Entity up;              // whichever of them it is, with the settings or the credits in its place or not
    private Settings@ settings;
    private InputAction stop = input::action("pause");

    void prepare(Settings@ with)
    {
        @settings = with;
        title = scene::find("Title");
        stopped = scene::find("Pause");
        options = scene::find("Settings");
        credits = scene::find("Credits");
        ending = scene::find("Ending");
        hud = scene::find("Screen");
        options.visible = false;
        credits.visible = false;
        play();
    }

    bool atTitle { get const { return up == title; } }
    bool paused { get const { return up == stopped; } }
    bool setting { get const { return options.visible; } }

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
        if (options.visible || credits.visible)
        {
            if (options.visible)
                settings.read(options.child("Rows"));
            if (ui::wasChosen("done"))
            {
                string from = options.visible ? "Choices/To Settings" : "Choices/To Credits";
                options.visible = false;
                credits.visible = false;
                up.visible = true;
                ui::focused = up.child(from);   // where they came from
            }
            return NOTHING;
        }
        if (ui::wasChosen("credits"))
        {
            credits.visible = true;
            up.visible = false;
            return NOTHING;
        }
        if (ui::wasChosen("settings"))
        {
            // In place of it and not over it: what is set is seen in the picture behind.
            settings.write(options.child("Rows"));
            options.visible = true;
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
