// Turns the trails into thin ribbons that always face the camera. Input 0 = a 2-row grid, input 1 = the simulation.
// Columns: trail, gap, gap, twin, gap, gap, link (2). Gaps have no width and hide the joins.
uniform vec4 uPose, uRot;
uniform vec4 uLook;                                                          // held 0..1
const int COLUMNS = TRAIL + TWIN + 6;

vec3 at(int i) { return place(inBox(TDIn_P(1, uint(i))), uPose, uRot.xyz); }

void main() {
    uint id = TDIndex();
    if (id >= TDNumElements()) return;
    int col = int(id) % COLUMNS, side = int(id) / COLUMNS;
    float age = TDIn_State(1, 0u).y;
    float alive = smoothstep(TWIN_LIFE, TWIN_LIFE - 2., age);
    int i, first, last;
    float visible = 1.;
    vec3 colour;
    float width;
    if (col <= TRAIL) {
        first = 0; last = TRAIL - 1; i = min(col, last);
        visible = float(col < TRAIL);
        float t = float(i) / float(last);
        colour = mix(OLD, NEW, t) * (.16 + .84 * t * t) * (1. + .25 * uLook.x);
        width = mix(.9, 1.25, t);
    } else if (col <= TRAIL + TWIN + 2) {
        int k = col - TRAIL - 2;
        first = TRAIL; last = TRAIL + TWIN - 1; i = clamp(first + k, first, last);
        visible = float(k >= 0 && k < TWIN);
        float t = float(i - first) / float(TWIN - 1);
        colour = mix(TWIN_OLD, TWIN_NEW, t) * (.1 + .9 * t) * 1.5 * alive;
        width = mix(.9, 1.35, t);
    } else {
        first = last = i = (col == COLUMNS - 1) ? TRAIL + TWIN - 1 : TRAIL - 1;
        visible = float(col > COLUMNS - 3);
        colour = vec3(.5) * alive;
        width = .8;
    }
    vec3 p = at(i);
    vec2 along;
    if (first == last) along = onScreen(at(TRAIL + TWIN - 1)) - onScreen(at(TRAIL - 1));
    else along = onScreen(at(min(i + 1, last))) - onScreen(at(max(i - 1, first)));
    float len = length(along);
    vec2 across = len > 1e-6 ? vec2(-along.y, along.x) / len : vec2(0., 1.);
    if (col > TRAIL) visible *= step(.004, alive);
    float reach = visible * width * LINE_PIXELS * PIXEL * (EYE - p.z) / EYE;           // same thickness at any distance; hidden = no area
    float depth = spin(inBox(TDIn_P(1, uint(i))), uRot.xyz).z;
    p.xy += across * reach * (side == 0 ? -1. : 1.);
    P[id] = p;
    Color[id] = vec4(colour * visible * mix(.55, 1.15, smoothstep(-1.1, 1.1, depth)), 1.);
    Tex[id] = vec3(.5, float(side), 0.);
}
