import * as THREE from 'three';
import { FullScreenQuad } from 'three/addons/postprocessing/Pass.js';

export const daylight = {
  diffuse: { azimuth: -38, elevation: 43, intensity: 1.65, sky: .84, bounce: .98 },
  oblique: { azimuth: 24, elevation: 22, intensity: 2.75, sky: .62, bounce: .67 },
};

export function placeSun(light, bounds, azimuth, elevation) {
  const bearing = THREE.MathUtils.degToRad(azimuth);
  const altitude = THREE.MathUtils.degToRad(elevation);
  const direction = new THREE.Vector3(
    Math.sin(bearing) * Math.cos(altitude), Math.sin(altitude), Math.cos(bearing) * Math.cos(altitude),
  );
  const { center, radius } = bounds.getBoundingSphere(new THREE.Sphere());
  const halfSpan = (radius || 1) * 1.04;
  light.target.position.copy(center);
  light.position.copy(center).addScaledVector(direction, 2 * halfSpan);
  const camera = light.shadow.camera;
  camera.left = camera.bottom = -halfSpan;
  camera.right = camera.top = halfSpan;
  camera.near = halfSpan;
  camera.far = 3 * halfSpan;
  camera.updateProjectionMatrix();
  light.shadow.normalBias = halfSpan * .00022;
}

const occlusionFragment = /* glsl */`
  varying vec2 uvScreen;
  uniform sampler2D stoneColour;
  uniform sampler2D stoneDepth;
  uniform vec2 texel;
  uniform vec2 screenProjection;
  uniform mat4 inverseProjection;
  uniform float farPlane;
  uniform bool perspectiveCamera;

  float eyeDepth(vec2 uv) {
    float depth = texture2D(stoneDepth, uv).r;
    if (perspectiveCamera) return exp2(depth * log2(farPlane + 1.0)) - 1.0;
    return -(inverseProjection * vec4(0.0, 0.0, depth * 2.0 - 1.0, 1.0)).z;
  }

  vec3 positionAt(vec2 uv, float depth) {
    vec4 point = inverseProjection * vec4(uv * 2.0 - 1.0, 1.0, 1.0);
    vec3 view = point.xyz / point.w;
    return perspectiveCamera ? view * (depth / -view.z) : vec3(view.xy, -depth);
  }

  vec3 surfaceTangent(vec2 stepUV, vec3 centre) {
    vec2 next = uvScreen + stepUV;
    vec2 last = uvScreen - stepUV;
    vec3 forward = positionAt(next, eyeDepth(next)) - centre;
    vec3 backward = centre - positionAt(last, eyeDepth(last));
    return abs(forward.z) < abs(backward.z) ? forward : backward;
  }

  void main() {
    gl_FragColor = texture2D(stoneColour, uvScreen);
    if (gl_FragColor.a > 0.99) {
      float depth = eyeDepth(uvScreen);
      vec3 centre = positionAt(uvScreen, depth);
      vec3 normal = normalize(cross(surfaceTangent(vec2(texel.x, 0.0), centre),
                                    surfaceTangent(vec2(0.0, texel.y), centre)));
      vec2 projectedMetre = screenProjection / (perspectiveCamera ? depth : 1.0);
      float occlusion = 0.0;
      // Fixed directions avoid frame-to-frame grain. Alternating radii cover
      // tight carving and wider joints without darkening whole wall faces.
      for (int i = 0; i < 12; i++) {
        float angle = float(i) * 2.39996323;
        float reach = mix(.18, .56, mod(float(i), 2.0));
        vec2 offset = vec2(cos(angle), sin(angle)) * projectedMetre * reach;
        vec2 uv = uvScreen + offset;
        if (max(abs(offset.x) / texel.x, abs(offset.y) / texel.y) < 1.5
            || any(lessThan(uv, texel)) || any(greaterThan(uv, 1.0 - texel))) continue;
        vec3 delta = positionAt(uv, eyeDepth(uv)) - centre;
        float distance = length(delta);
        float horizon = dot(normal, delta) / max(distance, .001);
        occlusion += smoothstep(.12, .62, horizon) * (1.0 - smoothstep(reach, reach * 1.65, distance));
      }
      gl_FragColor.rgb *= 1.0 - min(.22, occlusion * .043);
    }
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

export function createStoneOcclusion(renderer) {
  if (!renderer.extensions.has('EXT_color_buffer_float')
      && !renderer.extensions.has('EXT_color_buffer_half_float')) return null;

  const gl = renderer.getContext();
  const colourSamples = gl.getInternalformatParameter(gl.RENDERBUFFER, gl.RGBA16F, gl.SAMPLES);
  const depthSamples = gl.getInternalformatParameter(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, gl.SAMPLES);
  const samples = colourSamples.find(count => count <= 4 && depthSamples.includes(count)) ?? 0;
  let target;
  let quad;
  const size = new THREE.Vector2();
  const uniforms = {
    stoneColour: { value: null }, stoneDepth: { value: null },
    texel: { value: new THREE.Vector2() }, screenProjection: { value: new THREE.Vector2() },
    inverseProjection: { value: null }, farPlane: { value: 1 }, perspectiveCamera: { value: true },
  };

  function render(scene, camera) {
    renderer.getDrawingBufferSize(size);
    if (!target) {
      target = new THREE.WebGLRenderTarget(size.x, size.y, {
        type: THREE.HalfFloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter,
        depthTexture: new THREE.DepthTexture(size.x, size.y, THREE.UnsignedIntType),
        samples,
      });
      quad = new FullScreenQuad(new THREE.ShaderMaterial({
        uniforms, depthTest: false, depthWrite: false, blending: THREE.NoBlending,
        vertexShader: `
          varying vec2 uvScreen;
          void main() {
            uvScreen = uv;
            gl_Position = vec4(position.xy, 0.0, 1.0);
          }
        `,
        fragmentShader: occlusionFragment,
      }));
      uniforms.stoneColour.value = target.texture;
      uniforms.stoneDepth.value = target.depthTexture;
    }
    target.setSize(size.x, size.y);
    uniforms.texel.value.set(1 / size.x, 1 / size.y);
    uniforms.screenProjection.value.set(camera.projectionMatrix.elements[0], camera.projectionMatrix.elements[5])
      .multiplyScalar(.5);
    uniforms.inverseProjection.value = camera.projectionMatrixInverse;
    uniforms.farPlane.value = camera.far;
    uniforms.perspectiveCamera.value = camera.isPerspectiveCamera === true;
    renderer.setRenderTarget(target);
    try {
      renderer.render(scene, camera);
    } finally {
      renderer.setRenderTarget(null);
    }
    // Preserve the visible model draw counts in the viewer.
    renderer.info.autoReset = false;
    try {
      quad.render(renderer);
    } finally {
      renderer.info.autoReset = true;
    }
  }

  return { render, release() {
    target?.dispose();
    target = undefined;
    if (quad) quad.material.dispose();
    quad = undefined;
  } };
}
