// Runs once: the whole shape is already there on the first frame. State = (step remainder, twin age, pinch count, -).
void main() {
    uint id = TDIndex();
    if (id >= TDNumElements()) return;
    int i = int(id);
    vec3 start = vec3(1., 1., 20.);
    int steps = i < TRAIL ? i + 1 : TRAIL;
    if (i >= TRAIL + TWIN) steps = TRAIL / 3 * (i - TRAIL - TWIN + 1);       // tracers start spread along the trail
    P[id] = advance(start, steps, 28.);
    State[id] = vec4(0., NO_TWIN, -1., 0.);
}
