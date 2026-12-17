// A round point: solid inside, cut away outside.
out vec4 fragColor;
void main() { fragColor = TDOutputSwizzle(vec4(step(length(vUV.st - .5), .5))); }
