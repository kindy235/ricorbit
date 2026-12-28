// What happened this frame. The rules write it, and the modes and the view read
// it: the rules never know who is listening.
enum Happening
{
    FIRED, LANDED, LAPPED, PASSED, STRUCK, DIED, CAUGHT, GRASPED, STOPPED, TURNED, FETCHED, TAKEN, SEIZED, EMPTY, CHARGING, JUMPED, TOUCHED,
    WAVE_CAME, WAVE_GONE, RUN_BEGAN, RUN_LOST, SCORED, LED, RETURNED, MATCH_OVER
}

class Event
{
    Happening what;
    vec3 at;
    Body@ who;          // whom it happened to
    Body@ by;           // whose round it was
    float amount = 0.0f;
}

class Events
{
    Event@[] list;

    void add(Happening what, const vec3 &in at, Body@ who = null, Body@ by = null, float amount = 0.0f)
    {
        Event e;
        e.what = what;
        e.at = at;
        @e.who = who;
        @e.by = by;
        e.amount = amount;
        list.insertLast(e);
    }

    void clear() { list.resize(0); }
}
