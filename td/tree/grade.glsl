// Background, optional webcam, and a soft roll-off so overlapping lights never clip to flat white.
out vec4 fragColor;
uniform vec4 uMix;                                                  // webcam amount, exposure, tree x, tree y (0..1)
void main() {
    vec2 uv = vUV.st, d = (uv - uMix.zw) * vec2(16. / 9., 1.);
    vec3 light = texture(sTD2DInputs[0], uv).rgb * uMix.y;
    vec3 back = mix(vec3(.0015, .0040, .0065), vec3(.003, .018, .010), smoothstep(0., 1.1, uv.y));
    back += vec3(.004, .020, .011) * exp(-dot(d, d) * 3.2);
    vec3 cam = texture(sTD2DInputs[1], uv).rgb;
    back = mix(back, cam * cam * .22, uMix.x);
    float peak = max(light.r, max(light.g, light.b));
    light *= (1. - exp(-peak)) / max(peak, 1e-4);                   // compress brightness, keep the hue
    light += .12 * vec3(max(peak - 1.6, 0.) / (1. + peak));
    vec3 c = pow(clamp(back + light, 0., 1.), vec3(1. / 2.2));
    c += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - .5) / 255.;   // hides banding
    fragColor = TDOutputSwizzle(vec4(c, 1.));
}
