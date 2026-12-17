// One point per grid cell: colour from the video, height from its depth video (bright = near).
uniform vec4 uGrid;                                             // columns, rows, width / height of the clip, edge cut
uniform vec4 uPose;                                             // pitch, yaw, roll in degrees, zoom
uniform vec4 uLive;                                             // depth amount, seconds since the last burst, seconds
const float EYE = 24.;                                          // camera distance; the z = 0 plane shows 16 x 9 units
const vec2 ROOM = vec2(12.2, 7.);                               // the cloud fits inside this at zoom 1
const float TAU = 6.2831853;

uvec3 pcg(uvec3 v) {                                            // PCG 3D hash (Jarzynski and Olano, JCGT 2020)
    v = v * 1664525u + 1013904223u;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    v ^= v >> 16u;
    v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y;
    return v;
}
mat2 turn(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
float depthAt(vec2 uv) { return textureLod(uDepth, clamp(uv, .001, .999), 0.).r; }

void main() {
    uint id = TDIndex();
    if (id >= TDNumElements()) return;
    uint columns = uint(uGrid.x);
    vec2 uv = (vec2(id % columns, id / columns) + .5) / uGrid.xy;
    vec2 size = uGrid.z > ROOM.x / ROOM.y ? vec2(ROOM.x, ROOM.x / uGrid.z) : vec2(ROOM.y * uGrid.z, ROOM.y);

    float d = depthAt(uv);
    vec2 e = vec2(.004, .004 * uGrid.z);
    vec2 slope = vec2(depthAt(uv + vec2(e.x, 0.)) - depthAt(uv - vec2(e.x, 0.)), depthAt(uv + vec2(0., e.y)) - depthAt(uv - vec2(0., e.y)));
    float keep = 1. - smoothstep(uGrid.w * .6, uGrid.w, length(slope) * uLive.x);   // no curtain of points hanging off an outline
    vec3 p = vec3((uv - .5) * size, (d - .5) * uLive.x);

    // burst: fly out fast, drift on a little noise, settle back within about a second
    vec3 h = vec3(pcg(uvec3(id, 5u, 77u))) / 4294967295.;
    float t = uLive.y - .10 * h.y, out_ = smoothstep(0., .14, t) * (1. - smoothstep(.14, 1.15 + .25 * h.z, t));
    vec3 away = normalize(vec3(p.xy, p.z + 1.2) + .9 * (h - .5));
    p += away * out_ * (1.2 + 3.4 * h.x * h.x);
    p.xy = turn(out_ * (.25 + .5 * h.z)) * p.xy;
    p += out_ * .25 * sin(p.yzx * 2.3 + uLive.z * 2. + h * TAU);

    p *= uPose.w;
    p.xz = turn(-radians(uPose.y)) * p.xz;
    p.yz = turn(radians(uPose.x)) * p.yz;
    p.xy = turn(radians(uPose.z)) * p.xy;

    vec3 colour = textureLod(uColour, uv, 0.).rgb;
    colour *= mix(.45, 1.12, smoothstep(0., .8, d)) * (1. + .2 * out_);          // far things sit back
    float near = EYE / max(EYE - p.z, 1.);
    float spacing = size.x / uGrid.x * uPose.w * near * 80.;                      // pixels between neighbours (80 px per unit)
    P[id] = p;
    Color[id] = vec4(colour, 1.);
    PointScale[id] = max(spacing * 1.8, 1.3) * keep * step(p.z, EYE - 2.);        // just big enough to close the surface
}
