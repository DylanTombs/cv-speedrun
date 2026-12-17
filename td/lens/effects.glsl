// What you see through the window. Inputs: 0 webcam, 1 the same slightly blurred, 2 the same heavily blurred.
// Effects: 0 acid, 1 dither, 2 glitch, 3 neon. Outside the window this is transparent black.
float luma(vec3 c) { return dot(c, vec3(.299, .587, .114)); }
float hash(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * .1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

// brightness compared with its surroundings, so a dim room still uses every colour
float tone(vec2 uv) {
    float near = luma(texture(sTD2DInputs[1], uv).rgb), around = luma(texture(sTD2DInputs[2], uv).rgb);
    return clamp(.5 + (near - around) * 1.7 + (around - .42) * .7, 0., 1.);
}
vec2 slope(vec2 uv) {                                           // change in tone per pixel (Sobel)
    vec2 e = 1.5 / RES;
    float tl = tone(uv + e * vec2(-1., 1.)), t = tone(uv + e * vec2(0., 1.)), tr = tone(uv + e);
    float l = tone(uv + e * vec2(-1., 0.)), r = tone(uv + e * vec2(1., 0.));
    float bl = tone(uv - e), b = tone(uv + e * vec2(0., -1.)), br = tone(uv + e * vec2(1., -1.));
    return vec2(tr + 2. * r + br - tl - 2. * l - bl, tl + 2. * t + tr - bl - 2. * b - br) / 12.;
}

const vec3 ACID[6] = vec3[6](vec3(1., .10, .72), vec3(1., .40, .08), vec3(1., .88, .10),
                             vec3(.20, .95, .35), vec3(.08, .82, 1.), vec3(.28, .20, 1.));
vec3 acid(vec2 uv, float time) {                                // colour bands that keep climbing, like a contour map
    const float BANDS = 5.5;
    float steep = length(slope(uv)) * BANDS;
    float level = tone(uv) * BANDS - time * .8 + .18 * sin(uv.x * 7. + time) + 600.;
    float in_band = fract(level), soft = clamp(steep, .02, .5);
    vec3 c = mix(ACID[int(level) % 6], ACID[(int(level) + 1) % 6], smoothstep(1. - soft, 1., in_band));
    c *= .90 + .20 * hash(floor(uv * RES / 2.) + floor(time * 24.));
    return c * mix(1., .06, smoothstep(.28, .55, steep));       // ink where the picture has real edges
}

float bayer(ivec2 p) {                                          // 8 x 8 ordered pattern, built from its bits
    int v = 0, x = p.x ^ p.y;
    for (int i = 0; i < 3; i++) v |= ((x >> i) & 1) << (5 - 2 * i) | ((p.y >> i) & 1) << (4 - 2 * i);
    return (float(v) + .5) / 64.;
}
const vec3 INK[5] = vec3[5](vec3(.07, .04, .20), vec3(.42, .06, .62), vec3(.95, .16, .56), vec3(1., .56, .16), vec3(1., .95, .76));
vec3 dither(vec2 uv, float time) {
    const float CELL = 4.;
    vec2 cell = floor(uv * RES / CELL);
    float level = tone((cell + .5) * CELL / RES) * 4.2 - .1 + .35 * sin(cell.y * .035 - time * 1.6);
    return INK[clamp(int(floor(level + bayer(ivec2(cell) & 7))), 0, 4)];
}

vec3 glitch(vec2 uv, float time) {
    float beat = floor(time * 11.), burst = step(.62, hash(vec2(floor(time * 2.3), 5.)));
    float shift = 0.;
    for (int i = 0; i < 3; i++) {                               // slices of different heights jump sideways
        float row = floor(uv.y * RES.y / (9. + 26. * float(i)) + hash(vec2(beat, float(i))) * 8.);
        float pick = hash(vec2(row, beat + float(i) * 17.));
        shift += step(.90 - .16 * burst, pick) * (hash(vec2(row, beat + 3.)) - .5) * (.05 + .13 * burst);
    }
    float split = (7. + 4. * sin(time * 9.) + 13. * burst) / RES.x;
    vec2 p = uv + vec2(shift, 0.);
    vec3 c = vec3(texture(sTD2DInputs[0], p + vec2(split, 0.)).r, texture(sTD2DInputs[0], p).g, texture(sTD2DInputs[0], p - vec2(split, 0.)).b);
    float around = luma(texture(sTD2DInputs[2], uv).rgb);
    c = clamp((c - around) * 1.5 + .46, 0., 1.);                // centred on the local brightness, so bright walls keep colour
    c = mix(c, floor(c * 4. + .5) / 4., .75);
    c = mix(vec3(luma(c)), c, 1.9);                             // push the colours
    float grey = 1. - smoothstep(.05, .35, max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b)));
    c = mix(c, mix(vec3(.16, .05, .55), vec3(.35, 1., .95), clamp(luma(c), 0., 1.)), .6 * grey);   // plain walls turn violet to cyan
    vec2 block = floor(uv * RES / vec2(46., 12.));
    float swap = step(.975 - .05 * burst, hash(block + beat));  // a few blocks change colour completely
    c = mix(c, vec3(1. - c.g, c.r, 1. - c.b * .4), swap);
    c += (hash(uv * RES + beat) - .5) * .10;
    return clamp(c, 0., 1.) * (mod(floor(uv.y * RES.y), 3.) < 1. ? .62 : 1.06);
}

vec3 neon(vec2 uv, float time) {
    float line = smoothstep(.016, .060, length(slope(uv)));
    vec3 hue = .5 + .5 * cos(6.2832 * (uv.x * .9 + uv.y * .5 - time * .22 + vec3(0., .33, .67)));
    hue = mix(vec3(luma(hue)), hue, 1.5);
    vec3 dark = texture(sTD2DInputs[1], uv).rgb * vec3(.07, .06, .13);
    return dark + max(hue, 0.) * line * 2.4 + vec3(.5) * line * line * line;
}

void main() {
    vec2 uv = vUV.st, q[4];
    corners(q);
    float alpha = smoothstep(.7, -.7, window(uv * RES, q)) * step(.004, uState.x);
    vec3 c = vec3(0.);
    if (alpha > 0.) {
        int effect = int(uState.y + .5);
        float time = uState.z;
        c = effect == 0 ? acid(uv, time) : effect == 1 ? dither(uv, time) : effect == 2 ? glitch(uv, time) : neon(uv, time);
    }
    fragColor = vec4(c * alpha, alpha);
}
