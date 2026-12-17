// The bright points: trail head, twin head, tracers. Info feeds the readouts: divergence, twin age, label position.
uniform vec4 uPose, uRot;
void main() {
    uint id = TDIndex();
    if (id >= TDNumElements()) return;
    int i = int(id);
    vec3 a = TDIn_P(1, uint(TRAIL - 1)), b = TDIn_P(1, uint(TRAIL + TWIN - 1));
    vec3 data = i == 0 ? a : i == 1 ? b : TDIn_P(1, uint(TRAIL + TWIN + i - 2));
    float age = TDIn_State(1, 0u).y, alive = smoothstep(TWIN_LIFE, TWIN_LIFE - 2., age);
    P[id] = place(inBox(data), uPose, uRot.xyz);
    vec3 colour = i == 0 ? vec3(1., .72, 1.) * 1.6 : i == 1 ? TWIN_NEW * 1.8 * alive : vec3(.45, .80, 1.) * .9;
    Color[id] = vec4(colour, 1.);
    PointScale[id] = i < 2 ? 1. : .6;
    vec2 middle = (onScreen(place(inBox(a), uPose, uRot.xyz)) + onScreen(place(inBox(b), uPose, uRot.xyz))) / 2.;
    Info[id] = vec4(length(a - b), age, middle);
}
