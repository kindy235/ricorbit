// What the player presses for what. A key is called what is printed on it, and a button
// what their gamepad calls it, so the engine is asked each time one is shown: no key is
// named here, nor on the screens. What each is for is written on the screen, a row for
// each action of input.json by its name there, and the reminders say the same words.
class Controls
{
    private string[] names = {"move", "look", "fire", "catch", "jump", "crouch", "pause"};
    private InputAction[] actions;
    private bool[] known;           // has been done once, in this game or an earlier one
    private Entity rows;
    private Entity press;
    private Entity todo;

    void prepare()
    {
        rows = scene::find("Controls").child("Rows");
        press = scene::find("Press");
        todo = scene::find("To Do");
        for (uint i = 0; i < names.length(); ++i)
        {
            actions.insertLast(input::action(names[i]));
            // Nobody has to be told of the mouse, or of Escape.
            known.insertLast(names[i] == "look" || names[i] == "pause" || save::getBool("knows " + names[i]));
        }
    }

    // The screen of them. A gamepad may be plugged in while it is up.
    void write()
    {
        for (uint i = 0; i < names.length(); ++i)
        {
            rows.child(names[i] + "/Keys").text.content = pressedFor(actions[i], false);
            rows.child(names[i] + "/Buttons").text.content = pressedFor(actions[i], true);
        }
    }

    // In a corner of the game, what they have not done yet, on what they have in hand.
    void remind(Match@ match)
    {
        string left;
        string right;
        for (uint i = 0; i < names.length(); ++i)
        {
            if (!known[i] && isDone(i, match))
            {
                known[i] = true;
                save::setBool("knows " + names[i], true);
            }
            if (known[i])
                continue;
            string line = left.length() > 0 ? "\n" : "";
            left += line + pressedFor(actions[i], input::usingGamepad);
            right += line + rows.child(names[i] + "/Name").text.content;
        }
        press.text.content = left;
        todo.text.content = right;
    }

    // A hand put out when nothing is there has caught nothing, and is to be told again.
    private bool isDone(uint i, Match@ match)
    {
        if (names[i] != "catch")
            return actions[i].wasPressed();
        for (uint e = 0; e < match.events.list.length(); ++e)
            if (match.events.list[e].what == CAUGHT && match.events.list[e].who is match.player)
                return true;
        return false;
    }

    private string pressedFor(InputAction action, bool onGamepad)
    {
        string all;
        for (uint i = 0; i < action.bindingCount; ++i)
        {
            InputBinding one = action.binding(i);
            if (one.onGamepad != onGamepad)
                continue;
            if (all.length() > 0)
                all += one.direction.length() > 0 ? " " : " OR ";
            all += one.label;
        }
        for (uint i = 0; i < all.length(); ++i)
            if (all[i] >= 97 && all[i] <= 122)      // in capitals, as every word here
                all[i] -= 32;
        return all;
    }
}
