// The words over the cloud, with a soft shadow so they stay readable on bright points. Inputs: 0 cloud, 1 words, 2 words blurred.
out vec4 fragColor;
void main() {
    vec2 uv = vUV.st;
    vec4 words = texture(sTD2DInputs[1], uv);
    vec3 c = texture(sTD2DInputs[0], uv).rgb * (1. - .82 * smoothstep(0., .16, texture(sTD2DInputs[2], uv).a));
    fragColor = TDOutputSwizzle(vec4(c * (1. - words.a) + words.rgb, 1.));
}
