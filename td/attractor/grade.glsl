// Final picture: dimmed webcam, soft roll-off for the light, tick labels that follow the box, then the text.
// Inputs: 0 light, 1 webcam, 2 text, 3 tick label sheet, 4 divergence label.
out vec4 fragColor;
uniform vec4 uPose, uRot;
uniform vec4 uMix;                                                           // webcam brightness, label x, label y, label alpha

float ink(vec2 pixel, float row) {                                // one row of the label sheet, centred on a pixel
    vec2 q = pixel + LABEL / 2.;
    if (any(lessThan(q, vec2(0.))) || any(greaterThan(q, LABEL))) return 0.;
    return texture(sTD2DInputs[3], vec2(q.x, (float(LABELS) - 1. - row) * LABEL.y + q.y) / vec2(LABEL.x, LABEL.y * float(LABELS))).a;
}

// the box edge that carries an axis' numbers: on the outline, and lowest (leftmost for the upright axis)
bool pickEdge(int axis, out vec3 edge) {
    int b = (axis + 1) % 3, c = (axis + 2) % 3;
    float best = 1e9;
    for (int k = 0; k < 4; k++) {
        vec3 fb = vec3(0.), fc = vec3(0.);
        fb[b] = (k & 1) == 0 ? -1. : 1.;
        fc[c] = (k & 2) == 0 ? -1. : 1.;
        vec3 eye = vec3(0., 0., EYE);
        bool seenB = dot(spin(fb, uRot.xyz), eye - place(fb, uPose, uRot.xyz)) > 0.;
        bool seenC = dot(spin(fc, uRot.xyz), eye - place(fc, uPose, uRot.xyz)) > 0.;
        if (seenB == seenC) continue;
        vec2 s = onScreen(place(fb + fc, uPose, uRot.xyz));
        float score = axis == 2 ? s.x : s.y;
        if (score < best) { best = score; edge = fb + fc; }
    }
    return best < 1e8;
}

float ticks(vec2 pixel) {
    float a = 0.;
    vec2 middle = onScreen(vec3(uPose.xy, 0.));
    for (int axis = 0; axis < 3; axis++) {
        vec3 edge;
        if (!pickEdge(axis, edge)) continue;
        vec3 dir = vec3(0.);
        dir[axis] = 1.;
        vec2 e0 = onScreen(place(edge - dir, uPose, uRot.xyz)), e1 = onScreen(place(edge + dir, uPose, uRot.xyz));
        vec2 span = e1 - e0;
        float len = length(span);
        float room = smoothstep(1.0, 1.8, len);                              // an axis seen end-on has no room for numbers
        vec2 away = vec2(-span.y, span.x) / max(len, 1e-4);
        if (dot(away, (e0 + e1) / 2. - middle) < 0.) away = -away;
        for (int i = 0; i < LABELS; i++) {
            if (int(TICKS[i].x) != axis) continue;
            vec2 at = onScreen(place(edge + dir * TICKS[i].y, uPose, uRot.xyz)) / PIXEL;
            vec2 d = pixel - at;
            a = max(a, room * .75 * ink(d - away * (TICKS[i].z + 7. * abs(away.x)), float(i)));
            if (TICKS[i].w > .5) {                                           // the small tick mark
                float s = clamp(dot(d, away), 0., 5.);
                a = max(a, room * .6 * smoothstep(1.1, .3, length(d - away * s)));
            }
        }
    }
    return a;
}

void main() {
    vec2 uv = vUV.st, pixel = (uv - .5) * vec2(1280., 720.);
    vec3 light = texture(sTD2DInputs[0], uv).rgb;
    vec3 cam = pow(texture(sTD2DInputs[1], uv).rgb * uMix.x, vec3(2.2));
    float peak = max(light.r, max(light.g, light.b));
    light *= (1. - exp(-peak)) / max(peak, 1e-4);                            // compress brightness, keep the hue
    vec3 back = vec3(.0030, .0033, .0042) + cam;
    vec3 c = pow(clamp(back * (1. - .6 * max(light.r, max(light.g, light.b))) + light, 0., 1.), vec3(1. / 2.2));
    c = mix(c, vec3(.86), ticks(pixel));
    vec4 words = texture(sTD2DInputs[2], uv);
    c = c * (1. - words.a) + words.rgb;
    vec2 tag = (pixel - uMix.yz / PIXEL - vec2(0., 20.)) / vec2(textureSize(sTD2DInputs[4], 0)) + .5;
    if (all(greaterThan(tag, vec2(0.))) && all(lessThan(tag, vec2(1.)))) c = mix(c, vec3(1.), texture(sTD2DInputs[4], tag).a * uMix.w);
    c += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - .5) / 255.;   // hides banding
    fragColor = TDOutputSwizzle(vec4(c, 1.));
}
