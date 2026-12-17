// Runs once: gives every point a job (needle, garland, bauble, star, sparkle, snow), a resting place and a colour.
const float TIERS = 6.;
const float BAUBLES = 46.;

float tierEdge(float t) { return .98 * pow(1. - t, .88) + .02; }

// how far the boughs reach at height t and angle a: each tier flares out to separate tips
float boughs(float t, float a) {
    float f = t * TIERS, tier = floor(f), u = fract(f);            // u = 0 at the tier's tips, 1 at its top
    float outer = tierEdge(tier / TIERS);
    float tips = pow(.5 + .5 * cos(a * (8. + mod(tier, 3.)) + tier * 1.7), .7);
    float inner = tier > TIERS - 1.5 ? .04 : .34;                  // the last tier closes to a point
    return outer * mix(mix(.70, 1.06, tips), inner, pow(u, .58));
}

vec3 branch(float t, float a, float depth, float fuzz) {
    float outer = tierEdge(floor(t * TIERS) / TIERS);
    float r = boughs(t, a) * depth + fuzz;
    float droop = .12 * outer * pow(clamp(r / outer, 0., 1.3), 2.); // tips hang down
    return vec3(cos(a) * r, -.90 + 1.74 * t - droop, sin(a) * r);
}

void main() {
    uint id = TDIndex();
    if (id >= TDNumElements()) return;
    vec3 a = rnd(id, 1u), b = rnd(id, 2u), c = rnd(id, 3u);
    float pick = a.x, kind, extra = 0., t;
    vec3 p, col;
    if (pick < .70) {
        kind = KIND_NEEDLE;
        t = 1. - sqrt(1. - a.y * .9998);                           // even density: fewer points near the top
        float depth = pow(b.x, .30), angle = b.y * TAU;
        float fuzz = .02 * (c.x - .5) + .12 * pow(c.y, 24.);       // a few stray beyond the tips
        p = branch(t, angle, depth, fuzz);
        p.y += .02 * (c.z - .5);
        vec3 deep = vec3(.015, .20, .05), leaf = vec3(.10, .52, .10), lime = vec3(.62, .78, .12);
        col = mix(deep, leaf, depth * depth * (.4 + .6 * b.z));
        col = mix(col, lime, clamp(.10 + .75 * pow(t, 1.6) + .25 * (a.z - .5), 0., 1.) * depth);
        extra = depth;
    } else if (pick < .78) {
        kind = KIND_GARLAND;                                       // warm-gold lights wound round the tree
        const float LIGHTS = 330.;                                 // separate bulbs, evenly spaced along the spiral
        float bulb = floor(a.y * LIGHTS);
        t = 1. - sqrt(1. - (bulb + .5) / LIGHTS * .985);
        float angle = t * 6.5 * TAU, f = fract(t * TIERS);
        p = branch(t, angle, 1.0, .015);
        vec3 dir = normalize(b - .5 + 1e-4);
        p += dir * .011 * pow(c.x, .8);
        col = mix(vec3(1., .50, .10), vec3(1., .74, .30), fract(bulb * .618));
        extra = fract(bulb * .618);
    } else if (pick < .87) {
        kind = KIND_BAUBLE;
        float n = floor(a.y * BAUBLES), h = (n + .5) / BAUBLES;
        vec3 q = rnd(uint(n), 9u);
        float tier = floor(h * (TIERS - .6));
        t = (tier + .10 + .12 * q.x) / TIERS;
        vec3 centre = branch(t, n * 2.39996, .97, 0.) - vec3(0., .035, 0.);
        vec3 dir = normalize(vec3(b.x * 2. - 1., 0., 0.) + sqrt(max(1e-5, 1. - pow(b.x * 2. - 1., 2.))) * vec3(0., cos(b.y * TAU), sin(b.y * TAU)));
        p = centre + dir * mix(.030, .046, q.y) * mix(1.25, .9, t);
        float which = mod(n, 3.);
        col = which < 1. ? vec3(.95, .05, .05) : which < 2. ? vec3(1., .58, .10) : vec3(.22, .55, 1.);
        float lit = clamp(dot(dir, normalize(vec3(-.4, .75, .5))), 0., 1.);
        col = col * (.18 + .9 * lit) + vec3(1.) * .9 * pow(lit, 18.);
        extra = fract(n * .37);
    } else if (pick < .90) {
        kind = KIND_STAR;
        t = 1.;
        float angle = b.x * TAU, seg = TAU / 5.;                   // five points, slightly domed
        float w = abs(mod(angle + seg * .5, seg) - seg * .5) / (seg * .5);
        float edge = .052 / mix(.40, 1., pow(w, .62));
        float r = edge * sqrt(b.y);
        p = vec3(sin(angle) * r, .925 + cos(angle) * r, (c.x - .5) * .05 * (1. - r / edge));
        col = mix(vec3(1., .62, .16), vec3(1., .90, .52), 1. - r / edge);
        extra = r / edge;
    } else if (pick < .935) {
        kind = KIND_SPARK;                                         // loose glitter round the tree and spilling off its base
        bool spill = a.z < .5;
        t = spill ? 0. : b.x;
        float r = spill ? .95 * sqrt(b.y) : tierEdge(b.x) + .05 + .55 * pow(b.y, 1.8);
        float angle = b.z * TAU;
        p = vec3(cos(angle) * r, spill ? -1.0 - .38 * pow(c.x, 1.7) : -.95 + 2.1 * b.x, sin(angle) * r);
        col = mix(vec3(.55, .85, .25), vec3(1., .86, .45), c.y);
        if (c.z > .72) col = vec3(.55, .78, 1.);
    } else {
        kind = KIND_SNOW;
        t = 0.;
        p = vec3((b.x - .5) * 22., (b.y - .5) * 10., (b.z - .5) * 12.);
        col = vec3(.72, .84, 1.);
    }
    P[id] = p;
    Tint[id] = vec4(col, 1.);
    Info[id] = vec4(kind, a.z, t, extra);
    Off[id] = vec3(0.);
    Vel[id] = vec3(0.);
}
