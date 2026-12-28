// What every kind of match has: who stands on the moon, what flies round it, and
// what happened. survival.as and deathmatch.as say who comes and when it is over.
abstract class Match
{
    Body@ player;           // whose eyes it is seen through
    Body@[] bodies;         // who is on the moon now, and not broken
    Rounds rounds;
    Events events;
    bool over = false;
    float overFor = 0.0f;

    void step(Command@ asked, float dt) {}

    protected void act(Body@ b, Command@ c, float dt)
    {
        b.step(c, dt, events);
        rounds.moon.keepOut(b);
        if (c.grasp && b.sinceGrasp >= CATCH_AGAIN)
        {
            b.sinceGrasp = 0.0f;
            events.add(GRASPED, b.chest(), b);
        }
        if (!c.fire || b.sinceFired < FIRE_EVERY)
            return;
        if (b.person && b.gun <= 0)
        {
            events.add(EMPTY, b.eye(), b);
            return;
        }
        if (rounds.fire(b, b.look(), events))
        {
            b.sinceFired = 0.0f;
            if (b.person)
                b.gun -= 1;
        }
    }
}
