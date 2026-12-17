// Shared by every tree shader: random numbers and where a point sits before the hands push it.
const float KIND_NEEDLE = 0., KIND_GARLAND = 1., KIND_BAUBLE = 2., KIND_STAR = 3., KIND_SPARK = 4., KIND_SNOW = 5.;
const float TAU = 6.2831853;
const float EYE = 24.;                       // camera distance; the z = 0 plane shows 16 x 9 units
const float TREE_SCALE = 3.1;

uvec3 pcg(uvec3 v) {                         // PCG 3D hash (Jarzynski and Olano, JCGT 2020)
    v = v * 1664525u + 1013904223u;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    v ^= v >> 16u;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    return v;
}
vec3 rnd(uint id, uint salt) { return vec3(pcg(uvec3(id, salt, 77u))) / 4294967295.; }
mat2 turn(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }

// info = (kind, seed, height 0..1, kind-specific)
vec3 place(vec3 rest, vec4 info, float time, float build, vec4 pose, vec3 rot) {
    float seed = info.y;
    if (info.x == KIND_SNOW) {               // falls in front of and behind the tree, ignores the right hand
        float fall = rest.y - time * (.25 + .45 * seed);
        vec3 p = vec3(rest.x + .35 * sin(time * .6 + seed * 40.), mod(fall + 5., 10.) - 5., rest.z);
        return p;
    }
    vec3 p = rest;
    if (info.x == KIND_SPARK) {
        float t = time * (.15 + .2 * seed);
        p += .07 * vec3(sin(t * 3. + seed * 50.), sin(t * 2.3 + seed * 90.), cos(t * 2.7 + seed * 70.));
    }
    // grows from the base up: each point spirals out of the trunk line once the build passes its height
    float k = smoothstep(0., 1., clamp((build * 1.45 - info.z) / .45, 0., 1.));
    p.xz = turn((1. - k) * 3.5) * p.xz * mix(.03, 1., k);
    p.y = mix(-1.05, p.y, k);
    if (info.x != KIND_STAR) p.xz = turn(radians(rot.y)) * p.xz;   // palm turn; the star always faces the camera
    p.yz = turn(radians(rot.x)) * p.yz;
    p *= TREE_SCALE * pose.w;
    p.xy = turn(radians(rot.z)) * p.xy;      // wrist twist
    return p + vec3(pose.xy, 0.);
}
