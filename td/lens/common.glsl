// Shared by both lens shaders: the window between the hands, in pixels with y up.
uniform vec4 uC01, uC23;                                        // corners 0-1 and 2-3 as x, y, x, y; 0..1 with y down
uniform vec4 uState;                                            // how open the window is 0..1, effect 0-3, seconds, webcam brightness
out vec4 fragColor;
const vec2 RES = vec2(1280., 720.);

void corners(out vec2 q[4]) {                                   // the window grows out of its own centre
    q = vec2[4](uC01.xy, uC01.zw, uC23.xy, uC23.zw);
    for (int i = 0; i < 4; i++) q[i] = vec2(q[i].x, 1. - q[i].y) * RES;
    vec2 middle = (q[0] + q[1] + q[2] + q[3]) / 4.;
    for (int i = 0; i < 4; i++) q[i] = mix(middle, q[i], uState.x);
}

float toLine(vec2 p, vec2 a, vec2 b) {                          // distance to the segment a-b
    vec2 d = b - a;
    return length(p - a - d * clamp(dot(p - a, d) / max(dot(d, d), 1e-6), 0., 1.));
}

float window(vec2 p, vec2 q[4]) {                               // distance to the outline, negative inside
    float nearest = 1e9;
    bool inside = false;
    for (int i = 0; i < 4; i++) {
        vec2 a = q[i], b = q[(i + 1) % 4];
        nearest = min(nearest, toLine(p, a, b));
        if ((a.y > p.y) != (b.y > p.y) && p.x < a.x + (b.x - a.x) * (p.y - a.y) / (b.y - a.y)) inside = !inside;
    }
    return inside ? -nearest : nearest;
}
