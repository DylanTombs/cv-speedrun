// Final position, brightness and size of every point.
void main() {
    uint id = TDIndex();
    if (id >= TDNumElements()) return;
    vec4 info = TDIn_Info();
    vec3 off = TDIn_Off(), col = TDIn_Tint().rgb;
    float time = uClock.x, kind = info.x, seed = info.y, t = info.z;
    vec3 rest = TDIn_P(), h = rnd(id, 21u);
    vec3 p = place(rest, info, time, uClock.y, uPose, uRot.xyz) + off;

    float twinkle = .5 + .5 * sin(time * (1.2 + 3.5 * h.x) + h.y * TAU);
    float share = min(uDown.w, 1.), solo = step(rnd(id, 33u).x, share);   // keeps snow and big sparkles the same at any point count
    float glint = solo * pow(h.z, 220.);                                   // about 1 in 200 points is a bright, bigger sparkle
    float size = .75 + .5 * h.y, glow = 1.;
    if (kind == KIND_NEEDLE) { glow = (.5 + .7 * twinkle) * (1. + 9. * glint / share); size += 2.6 * glint; }
    if (kind == KIND_GARLAND) {
        float bead = .5 + .5 * sin(time * 2.2 + info.w * TAU);
        glow = .5 + 1.7 * bead; size = 1.3;
    }
    if (kind == KIND_BAUBLE) { glow = 2.6; size = 1.; }
    if (kind == KIND_STAR) { glow = 1.1 + .25 * sin(time * 1.7) + 1.2 * glint / share; size = .95; }
    if (kind == KIND_SPARK) { float big = solo * step(.985, seed); glow = (.4 + 1.8 * twinkle * twinkle) * (1. + (12. * glint + 2. * big) / share); size = .9 + 5. * glint + 2.5 * big; }
    if (kind == KIND_SNOW) {                                        // thin: most of these points stay dark
        float keep = step(h.x, .07 * share) / share;
        glow = keep * (1.2 + 2.5 * seed); size = 1.4 + 2.2 * seed;
    }

    // left pinch: a band of light climbs the tree, then the star flares
    float since = uDown.z, front = since * .85 - .1;
    if (kind < KIND_SPARK) {
        float band = exp(-pow((t - front) / .09, 2.)), after = exp(-max(front - t, 0.) * 2.2) * step(t, front);
        float on = kind == KIND_STAR ? 0. : 1.;
        glow *= 1. + on * (2.6 * band + .7 * after);
        col = mix(col, vec3(1., .82, .5), on * .55 * band);
        if (kind == KIND_STAR) glow *= 1. + 3.2 * smoothstep(1., 1.15, front) * exp(-max(front - 1.15, 0.) * 1.6);
    }
    // not built yet: faint, or thousands of points in one place turn into a white blob
    float built = kind == KIND_SNOW ? 1. : smoothstep(0., 1., clamp((uClock.y * 1.45 - t) / .45, 0., 1.));
    glow *= mix(.03, 1., built * built);
    // moving points light up a little; far side of the tree is dimmer
    glow *= 1. + .5 * min(length(TDIn_Vel()) * .12, 1.);
    if (kind < KIND_STAR) glow *= mix(.35, 1.15, smoothstep(-2.2, 2.2, p.z - 0.));

    P[id] = p;
    Color[id] = vec4(col * glow * uDown.w, 1.);
    PointScale[id] = size;
}
