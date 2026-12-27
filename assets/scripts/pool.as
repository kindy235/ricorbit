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

    // No two are quite alike, or a gun sounds like a recording of one.
    void sound(const vec3 &in at, float volume, float pitch, float strays = 0.05f)
    {
        if (members.length() == 0)
            return;
        Entity one = members[next++ % members.length()];
        one.transform.position = at;
        AudioSource voice = one.audioSource;
        voice.volume = volume;
        voice.pitch = pitch * random::range(1.0f - strays, 1.0f + strays);
        voice.play();
    }

    // An emitter out of sight drops its burst, so the next one waits in view.
    void wait(const vec3 &in at)
    {
        if (members.length() > 0)
            members[next % members.length()].transform.position = at;
    }
}

// Those of this name that hang from `whole`.
Entity[] partsOf(const Entity &in whole, const string &in name)
{
    Entity[] all = scene::findAll(name);
    for (int i = int(all.length()) - 1; i >= 0; --i)
        if (all[uint(i)].parent != whole)
            all.removeAt(uint(i));
    return all;
}

Entity partOf(const Entity &in whole, const string &in name)
{
    Entity[] parts = partsOf(whole, name);
    return parts.length() > 0 ? parts[0] : Entity();
}
