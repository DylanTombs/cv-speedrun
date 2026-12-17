// Shared by every attractor shader: the Lorenz system and the camera. build_attractor.py puts the constants above this.
vec3 lorenz(vec3 s, float rho) { return vec3(SIGMA * (s.y - s.x), s.x * (rho - s.z) - s.y, s.x * s.y - BETA * s.z); }

vec3 rk4(vec3 s, float rho) {
    vec3 a = lorenz(s, rho), b = lorenz(s + a * DT / 2., rho), c = lorenz(s + b * DT / 2., rho), d = lorenz(s + c * DT, rho);
    return s + (a + 2. * b + 2. * c + d) * DT / 6.;
}
vec3 advance(vec3 s, int steps, float rho) {
    for (int i = 0; i < steps; i++) s = rk4(s, rho);
    return s;
}

mat2 turn(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
vec3 inBox(vec3 data) { return (data - LOW) / (HIGH - LOW) * 2. - 1.; }      // data units -> -1..1

// box axes -> scene axes (data z points up, data y away from you), then the hand's yaw, pitch and roll (degrees)
vec3 spin(vec3 v, vec3 rot) {
    vec3 p = vec3(v.x, v.z, -v.y);
    p.xz = turn(-radians(rot.y)) * p.xz;                                     // + = to the right
    p.yz = turn(radians(rot.x)) * p.yz;
    p.xy = turn(radians(rot.z)) * p.xy;
    return p;
}
vec3 place(vec3 boxed, vec4 pose, vec3 rot) { return spin(boxed, rot) * SIZE * pose.w + vec3(pose.xy, 0.); }
vec2 onScreen(vec3 p) { return p.xy * EYE / (EYE - p.z); }                   // 16 x 9 units, centred
