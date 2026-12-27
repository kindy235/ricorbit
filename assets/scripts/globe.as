// Arithmetic on a ball whose middle is the origin. A place on the ground is a
// unit vector out of the middle, which is also the way up from there.

vec3 alongGround(const vec3 &in v, const vec3 &in up) { return v - up * dot(v, up); }

// How far to walk from one place to another.
float walk(const vec3 &in a, const vec3 &in b)
{
    return math::atan2(cross(a, b).length(), dot(a, b)) * RADIUS;
}

// The way to set off from `a` to reach `b` soonest. Zero when there is none:
// the same place, or the far side of the moon.
vec3 bearing(const vec3 &in a, const vec3 &in b) { return alongGround(b, a).normalized(); }

// The turn that carries `up` along `way` by `angle`.
quat rolled(const vec3 &in up, const vec3 &in way, float angle) { return quat(angle, cross(up, way)); }

// Any way along the ground, for when there is no better one.
vec3 anyWay(const vec3 &in up)
{
    return alongGround(math::abs(up.x) < 0.9f ? vec3(1, 0, 0) : vec3(0, 0, 1), up).normalized();
}

// How far along a -> b, from 0 to 1, comes nearest to `p`.
float nearestOn(const vec3 &in p, const vec3 &in a, const vec3 &in b)
{
    vec3 line = b - a;
    float square = dot(line, line);
    return square > 0.0f ? math::clamp(dot(p - a, line) / square, 0.0f, 1.0f) : 0.0f;
}

float ease(float rate, float dt) { return math::min(1.0f, rate * dt); }
