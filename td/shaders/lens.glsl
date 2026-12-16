// Hand lens: the quad between both hands shows the camera through an effect.
// uC01 = corners 0,1 (x,y,x,y), uC23 = corners 2,3; 0..1 with y DOWN (as sent by ./run osc)
// uParams = (active, effect 0-3, time, unused). Effects: 0 acid, 1 dither, 2 glitch, 3 neon.
uniform vec4 uC01;
uniform vec4 uC23;
uniform vec4 uParams;
out vec4 fragColor;

float luma(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec3 hsv2rgb(vec3 c) {
    vec3 p = abs(fract(c.xxx + vec3(1.0, 2.0 / 3.0, 1.0 / 3.0)) * 6.0 - 3.0);
    return c.z * mix(vec3(1.0), clamp(p - 1.0, 0.0, 1.0), c.y);
}
float side(vec2 a, vec2 b, vec2 p) { return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x); }
float segDist(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a, ba = b - a;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-9), 0.0, 1.0);
    return length(pa - ba * h);
}
float edges(vec2 uv) {
    vec2 t = uTD2DInfos[0].res.xy;
    float tl = luma(texture(sTD2DInputs[0], uv + t * vec2(-1, 1)).rgb), tr = luma(texture(sTD2DInputs[0], uv + t * vec2(1, 1)).rgb);
    float bl = luma(texture(sTD2DInputs[0], uv + t * vec2(-1, -1)).rgb), br = luma(texture(sTD2DInputs[0], uv + t * vec2(1, -1)).rgb);
    float l = luma(texture(sTD2DInputs[0], uv + t * vec2(-1, 0)).rgb), r = luma(texture(sTD2DInputs[0], uv + t * vec2(1, 0)).rgb);
    float u = luma(texture(sTD2DInputs[0], uv + t * vec2(0, 1)).rgb), d = luma(texture(sTD2DInputs[0], uv + t * vec2(0, -1)).rgb);
    float gx = (tr + 2.0 * r + br) - (tl + 2.0 * l + bl);
    float gy = (tl + 2.0 * u + tr) - (bl + 2.0 * d + br);
    return length(vec2(gx, gy));
}

vec3 acid(vec2 uv, float time) {
    vec3 pal[6] = vec3[6](vec3(1.0, 0.16, 0.78), vec3(1.0, 0.47, 0.12), vec3(1.0, 0.9, 0.16),
                          vec3(0.24, 1.0, 0.31), vec3(0.16, 0.9, 1.0), vec3(0.16, 0.31, 1.0));
    vec2 px = uv * uTD2DInfos[0].res.zw;
    float l = luma(texture(sTD2DInputs[0], uv).rgb) + (hash(px + floor(time * 24.0)) - 0.5) * 0.12;
    int i = int(mod(floor(clamp(l, 0.0, 0.999) * 6.0) + floor(time * 2.5), 6.0));
    return edges(uv) > 0.35 ? vec3(0.04) : pal[i];
}

vec3 dither(vec2 uv) {
    float bayer[16] = float[16](0., 8., 2., 10., 12., 4., 14., 6., 3., 11., 1., 9., 15., 7., 13., 5.);
    vec3 pal[4] = vec3[4](vec3(0.12, 0.08, 0.24), vec3(0.86, 0.16, 0.67), vec3(1.0, 0.55, 0.16), vec3(1.0, 0.96, 0.78));
    vec2 cell = floor(uv * uTD2DInfos[0].res.zw / 4.0);
    vec2 cuv = (cell * 4.0 + 2.0) * uTD2DInfos[0].res.xy;
    float l = luma(texture(sTD2DInputs[0], cuv).rgb);
    int bi = int(mod(cell.x, 4.0)) + 4 * int(mod(cell.y, 4.0));
    float lv = clamp(floor(l * 3.0 + bayer[bi] / 16.0), 0.0, 3.0);
    return pal[int(lv)];
}

vec3 glitch(vec2 uv, float time) {
    float band = floor(uv.y * uTD2DInfos[0].res.w / 14.0);
    float h = hash(vec2(band, floor(time * 12.0)));
    vec2 g = uv + vec2(h > 0.82 ? (h - 0.82) * 0.5 : 0.0, 0.0);
    float off = (6.0 + 4.0 * sin(time * 9.0)) * uTD2DInfos[0].res.x;
    vec3 c = vec3(texture(sTD2DInputs[0], g + vec2(off, 0)).r, texture(sTD2DInputs[0], g).g, texture(sTD2DInputs[0], g - vec2(off, 0)).b);
    c = floor(c * 3.0 + 0.5) / 3.0 * 1.2;
    return c * (mod(floor(uv.y * uTD2DInfos[0].res.w), 3.0) < 1.0 ? 0.6 : 1.0);
}

vec3 neon(vec2 uv, float time) {
    float e = smoothstep(0.15, 0.6, edges(uv));
    vec3 hue = hsv2rgb(vec3(fract(uv.x + uv.y * 0.3 + time * 0.3), 1.0, 1.0));
    return hue * e * 1.6 + texture(sTD2DInputs[0], uv).rgb * 0.1;
}

void main() {
    vec2 uv = vUV.st;
    vec4 src = texture(sTD2DInputs[0], uv);
    vec2 res = uTD2DInfos[0].res.zw;
    vec2 p = vec2(uv.x, 1.0 - uv.y) * res;                 // pixels, y down (matches the corners)
    vec2 a = uC01.xy * res, b = uC01.zw * res, c = uC23.xy * res, d = uC23.zw * res;
    if (uParams.x < 0.5) { fragColor = TDOutputSwizzle(src); return; }
    float s1 = side(a, b, p), s2 = side(b, c, p), s3 = side(c, d, p), s4 = side(d, a, p);
    bool inside = !((s1 < 0.0 || s2 < 0.0 || s3 < 0.0 || s4 < 0.0) && (s1 > 0.0 || s2 > 0.0 || s3 > 0.0 || s4 > 0.0));
    float outline = min(min(segDist(p, a, b), segDist(p, b, c)), min(segDist(p, c, d), segDist(p, d, a)));
    vec3 col = src.rgb;
    if (inside) {
        int fx = int(uParams.y + 0.5);
        float t = uParams.z;
        col = fx == 0 ? acid(uv, t) : fx == 1 ? dither(uv) : fx == 2 ? glitch(uv, t) : neon(uv, t);
    }
    col = mix(col, vec3(1.0), 1.0 - smoothstep(0.6, 1.6, outline));   // thin white frame
    fragColor = TDOutputSwizzle(vec4(col, 1.0));
}
