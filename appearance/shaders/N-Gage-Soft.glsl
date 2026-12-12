#pragma parameter NGAGE_SOFTNESS "Edge Softness (%)" 85.0 0.0 100.0 5.0
#if defined(VERTEX)
attribute vec4 VertexCoord;
attribute vec4 TexCoord;
uniform mat4 MVPMatrix;
varying vec2 uv;
void main() {
    gl_Position = MVPMatrix * VertexCoord;
    uv = TexCoord.xy;
}
#elif defined(FRAGMENT)
#ifdef GL_ES
precision highp float;
#endif
uniform sampler2D Texture;
uniform vec2 TextureSize;
uniform vec2 InputSize;
uniform vec2 OutputSize;
#ifdef PARAMETER_UNIFORM
uniform float NGAGE_SOFTNESS;
#else
#define NGAGE_SOFTNESS 85.0
#endif
varying vec2 uv;
void main() {
    vec2 point = uv * TextureSize - 0.5;
    vec2 fraction = fract(point);
    vec2 scale = max(OutputSize / InputSize, vec2(1.0));
    vec2 slope = mix(scale, vec2(1.0), NGAGE_SOFTNESS * 0.01);
    vec2 weight = clamp((fraction - 0.5) * slope + 0.5, 0.0, 1.0);
    gl_FragColor = texture2D(Texture, (floor(point) + weight + 0.5) / TextureSize);
}
#endif
