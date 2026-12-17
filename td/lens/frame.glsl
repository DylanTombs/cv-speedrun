// Final picture: dimmed webcam, the window, light spilling out of it, a thin white frame, then the words.
// Inputs: 0 webcam, 1 effect, 2 the effect blurred (its glow), 3 words, 4 effect name.
void main() {
    vec2 uv = vUV.st, p = uv * RES, q[4];
    corners(q);
    float open = uState.x, d = window(p, q), seen = smoothstep(.02, .35, open);
    bool neon = uState.y > 2.5;
    vec3 room = texture(sTD2DInputs[0], uv).rgb * uState.w;
    vec4 effect = texture(sTD2DInputs[1], uv);
    vec3 glow = max(texture(sTD2DInputs[2], uv).rgb, 0.);
    vec3 lit = effect.rgb + (neon ? glow * 1.3 : vec3(0.));
    lit = min(lit, 1.) + .15 * max(lit - 1., 0.);
    vec3 spill = neon ? glow * 1.1 : glow * .16;
    vec3 c = mix(room + spill * (1. - effect.a), lit, effect.a);

    float mark = 1e9;                                           // short thicker strokes at each corner
    vec2 top = q[0];
    for (int i = 0; i < 4; i++) {
        for (int k = 1; k < 4; k += 2) {
            vec2 along = q[(i + k) % 4] - q[i];
            float len = length(along);
            mark = min(mark, toLine(p, q[i], q[i] + along / max(len, 1e-3) * min(18., len * .3)));
        }
        if (q[i].y > top.y) top = q[i];
    }
    float frame = max(smoothstep(1.5, .4, abs(d)) * .9, smoothstep(2.4, 1.2, mark));
    c = mix(c, vec3(1.), frame * seen);

    vec4 words = texture(sTD2DInputs[3], uv);
    c = c * (1. - words.a) + words.rgb;
    vec2 size = vec2(textureSize(sTD2DInputs[4], 0));
    top = clamp(top + vec2(0., 22.), vec2(size.x * .5, 0.), RES - size * .5);
    vec2 tag = (p - top) / size + .5;
    if (all(greaterThan(tag, vec2(0.))) && all(lessThan(tag, vec2(1.)))) c = mix(c, vec3(1.), texture(sTD2DInputs[4], tag).a * seen);
    fragColor = TDOutputSwizzle(vec4(c, 1.));
}
