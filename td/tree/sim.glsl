// Fingertips act like the mouse on Gather: nearby points are pushed aside and swirl, then spring back home.
// Same radial + axial force as the Force Radial POP example, inside the Feedback POP example's loop.
vec3 push(vec3 p, vec4 cursor, float down) {                       // cursor = x, y, speed, active
    if (cursor.w < .5) return vec3(0.);
    vec2 d = p.xy * EYE / (EYE - p.z) - cursor.xy;                 // as seen on screen
    float radius = mix(.62, 1.35, down);
    float near = exp(-dot(d, d) / (radius * radius));
    vec2 away = d / (length(d) + .08);
    float strength = 3. + .7 * min(cursor.z, 12.) + 34. * down;
    vec2 swirl = vec2(-away.y, away.x);
    return near * strength * vec3(away + .75 * swirl, .7 * (fract(p.x * 7.3 + p.y * 3.1) - .5));
}

void main() {
    uint id = TDIndex();
    if (id >= TDNumElements()) return;
    vec4 info = TDIn_Info();
    vec3 off = TDIn_Off(), vel = TDIn_Vel();
    vec3 p = place(TDIn_P(), info, uClock.x, uClock.y, uPose, uRot.xyz) + off;
    vec3 force = push(p, uRight, uDown.x) + push(p, uLeft, uDown.y);
    // displaced points drift on a smooth noise flow, so the swirl breaks up like smoke
    float loose = min(length(off), 1.);
    vec3 q = p * .9 + uClock.x * .25;
    force += 5. * loose * vec3(sin(q.y * 2.1 + q.z) - cos(q.z * 1.7), sin(q.z * 1.9 + q.x) - cos(q.x * 2.3), sin(q.x * 2. + q.y) - cos(q.y * 1.8));
    float stiff = mix(10., 20., info.y);                           // each point returns at its own pace
    vel += (force - stiff * off) * uClock.z;
    vel *= exp(-4.2 * uClock.z);
    off += vel * uClock.z;
    Off[id] = clamp(off, -6., 6.);
    Vel[id] = clamp(vel, -60., 60.);
}
