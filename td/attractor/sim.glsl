// One frame of time. Points 0..TRAIL-1 are the trail (last = newest), then the twin's trail, then the tracers.
// Every trail moves along by n steps and the newest n points are integrated from the old head.
uniform vec4 uStep;                                                          // RK4 steps this frame, rho, seconds, pinch count
void main() {
    uint id = TDIndex();
    if (id >= TDNumElements()) return;
    int i = int(id);
    vec4 state = TDIn_State(0, id);
    state.x += uStep.x;
    int n = min(int(state.x), MAX_STEPS);
    state.x = fract(state.x);
    bool spawn = state.z >= 0. && uStep.w != state.z;
    state.y = spawn ? 0. : min(state.y + uStep.z, NO_TWIN);
    state.z = uStep.w;

    vec3 p;
    if (i < TRAIL) {
        int from = i + n;
        p = from < TRAIL ? TDIn_P(0, uint(from)) : advance(TDIn_P(0, uint(TRAIL - 1)), from - TRAIL + 1, uStep.y);
    } else if (i < TRAIL + TWIN) {
        int from = i - TRAIL + n;
        vec3 head = spawn ? TDIn_P(0, uint(TRAIL - 1)) + vec3(TWIN_OFFSET, 0., 0.) : TDIn_P(0, uint(TRAIL + TWIN - 1));
        if (from >= TWIN) p = advance(head, from - TWIN + 1, uStep.y);
        else p = spawn ? head : TDIn_P(0, uint(TRAIL + from));
    } else {
        p = advance(TDIn_P(0, id), n, uStep.y);
    }
    P[id] = p;
    State[id] = state;
}
