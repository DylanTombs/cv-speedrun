// Axis box like a matplotlib 3D plot: the 12 edges, and grid lines only on the three panes behind the curve.
uniform vec4 uPose, uRot, uLook;                                             // uLook.x = held 0..1
void main() {
    uint id = TDIndex();
    if (id >= TDNumElements()) return;
    vec3 p = TDIn_P(), face = TDIn_Face();
    vec3 colour = mix(EDGE, HELD, uLook.x);
    if (dot(face, face) > .5) {                                              // a grid line: which way does its pane look?
        vec3 centre = place(face, uPose, uRot.xyz);
        float toward = dot(spin(face, uRot.xyz), normalize(vec3(0., 0., EYE) - centre));
        colour = GRID * smoothstep(.02, -.10, toward);
    }
    P[id] = place(p, uPose, uRot.xyz);
    Color[id] = vec4(colour, 1.);
}
