// One light: a bright core with a soft halo that reaches zero at the edge.
out vec4 fragColor;
void main() {
    float r = length(vUV.st - .5) * 2.;
    float a = (exp(-r * r * 9.) + .12 * exp(-r * r * 2.5)) * smoothstep(1., .6, r);
    fragColor = TDOutputSwizzle(vec4(a));
}
