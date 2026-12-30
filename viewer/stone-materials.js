import * as THREE from 'three';

export const stonePresets = {
  clay: { label: 'Architectural clay' },
  basalt: {
    label: 'Black basalt',
    note: 'Black basalt is present in the surviving architectural remains at Bijamaṇḍal.',
    surface: 'basalt', tile: .91, bump: .29, roughness: [.76, .91], variation: .075, sky: 1,
  },
  weathered: {
    label: 'Weathered dark sandstone',
    note: 'Colour and patina informed by photographs of the Bijamaṇḍal remains.',
    surface: 'sandstone', tile: 1.36, bump: .24, roughness: [.78, .96], variation: .14, sky: 1,
  },
  fresh: {
    label: 'Freshly carved sandstone',
    surface: 'sandstone', tile: .80, bump: .18, roughness: [.75, .90], variation: .055, sky: .79,
  },
};

const assets = import.meta.glob('./materials/*.{webp,ktx2,hdr}', { eager: true, query: '?url', import: 'default' });
const asset = name => assets[`./materials/${name}`];

const worldPosition = `
  vec4 stoneVertex = vec4(transformed, 1.0);
  #ifdef USE_BATCHING
    stoneVertex = batchingMatrix * stoneVertex;
  #endif
  #ifdef USE_INSTANCING
    stoneVertex = instanceMatrix * stoneVertex;
  #endif
  vStonePosition = (modelMatrix * stoneVertex).xyz;
`;

const stoneUniforms = `
  varying vec3 vStonePosition;
  uniform sampler2D stoneAlbedo;
  uniform sampler2D stoneSurface;
  uniform float stoneTile;
  uniform float stoneBump;
  uniform vec2 stoneRoughness;
  uniform float stoneVariation;
`;

const sampleStone = `
  vec3 stoneNormal = inverseTransformDirection(normal, viewMatrix);
  vec3 blend = pow(abs(stoneNormal), vec3(5.0));
  blend /= max(dot(blend, vec3(1.0)), 0.0001);
  vec3 signAxis = mix(vec3(-1.0), vec3(1.0), step(0.0, stoneNormal));

  // Coordinates include each instance's transform. Metre-scale distortion
  // breaks up the texture repeat across tiers and larger wall fields.
  vec3 metres = vStonePosition;
  vec3 warp = sin(metres.yzx * vec3(1.49, 1.01, 1.24) + metres.zxy * .78);
  vec3 samplePoint = metres / stoneTile + .105 * warp;
  vec2 xyX = samplePoint.yz * vec2(signAxis.x, 1.0);
  vec2 xyY = samplePoint.zx * vec2(signAxis.y, 1.0);
  vec2 xyZ = samplePoint.xy * vec2(signAxis.z, 1.0);
  vec3 albedo = blend.x * texture2D(stoneAlbedo, xyX).rgb
              + blend.y * texture2D(stoneAlbedo, xyY).rgb
              + blend.z * texture2D(stoneAlbedo, xyZ).rgb;
  float slowTone = .56 * sin(dot(metres, vec3(.28, .36, .22)))
                 + .29 * sin(dot(metres, vec3(-.63, .25, .51)) + .73 * warp.x)
                 + .15 * sin(dot(metres, vec3(.12, -.76, .92)));
  diffuseColor.rgb *= albedo * (1.0 + stoneVariation * slowTone);

  // Tangent XY is a surface slope in each plane's right-handed basis.
  // The alpha channel carries linear roughness; it does not control opacity.
  vec4 detailX = texture2D(stoneSurface, xyX);
  vec4 detailY = texture2D(stoneSurface, xyY);
  vec4 detailZ = texture2D(stoneSurface, xyZ);
  vec2 slopeX = (detailX.rg * 2.0 - 1.0) * vec2(1.0, -1.0) / max(detailX.b * 2.0 - 1.0, .34);
  vec2 slopeY = (detailY.rg * 2.0 - 1.0) * vec2(1.0, -1.0) / max(detailY.b * 2.0 - 1.0, .34);
  vec2 slopeZ = (detailZ.rg * 2.0 - 1.0) * vec2(1.0, -1.0) / max(detailZ.b * 2.0 - 1.0, .34);
  vec3 slope = blend.x * vec3(0.0, slopeX.x * signAxis.x, slopeX.y)
             + blend.y * vec3(slopeY.y, 0.0, slopeY.x * signAxis.y)
             + blend.z * vec3(slopeZ.x * signAxis.z, slopeZ.y, 0.0);
  slope -= stoneNormal * dot(stoneNormal, slope);
  normal = normalize(normal + stoneBump * mat3(viewMatrix) * slope);
  roughnessFactor *= mix(stoneRoughness.x, stoneRoughness.y,
    dot(blend, vec3(detailX.a, detailY.a, detailZ.a)));
`;

// Bench diagnostics are selected only by the separate review fixture.
const cutAtDetail = sampleStone.indexOf('  // Tangent XY');
const albedoOnly = sampleStone.slice(0, cutAtDetail);
const coordinates = '  vec3 albedo = blend.x';
const gradient = `
  vec2 dxX=dFdx(xyX), dyX=dFdy(xyX);
  vec2 dxY=dFdx(xyY), dyY=dFdy(xyY);
  vec2 dxZ=dFdx(xyZ), dyZ=dFdy(xyZ);
  blend *= step(vec3(.035), blend);
  blend /= dot(blend, vec3(1.0));
`;
let axisBudget = sampleStone.replace(coordinates, gradient + coordinates);
for (const axis of ['x','y','z']) {
  const upper=axis.toUpperCase();
  for (const map of ['stoneAlbedo','stoneSurface']) {
    const call='texture2D('+map+', xy'+upper+')';
    const fetch='textureGrad('+map+', xy'+upper+', dx'+upper+', dy'+upper+')';
    axisBudget=axisBudget.replace(call,'(blend.'+axis+' > 0.0 ? '+fetch+' : vec4(0.0))');
  }
}
const shaderStudies={reference:sampleStone, albedoOnly, axisBudget};

function materialFor(preset, albedo, surface, flatShading, shaderStudy) {
  const material = new THREE.MeshStandardMaterial({
    name: preset.label, color: 0xffffff, metalness: 0, roughness: 1,
    side: THREE.DoubleSide, shadowSide: THREE.DoubleSide, clipShadows: true, flatShading,
  });
  material.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, {
      stoneAlbedo: { value: albedo }, stoneSurface: { value: surface },
      stoneTile: { value: preset.tile }, stoneBump: { value: preset.bump },
      stoneRoughness: { value: new THREE.Vector2(...preset.roughness) },
      stoneVariation: { value: preset.variation },
    });
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vStonePosition;')
      .replace('#include <project_vertex>', `#include <project_vertex>\n${worldPosition}`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n${stoneUniforms}`)
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>\n${shaderStudies[shaderStudy]}`);
  };
  material.customProgramCacheKey = () => 'bijamandal-stone-triplanar-' + shaderStudy;
  return material;
}

function remember(cache, key, load) {
  if (!cache.has(key)) {
    cache.set(key, load().catch(error => {
      cache.delete(key);
      throw error;
    }));
  }
  return cache.get(key);
}

export function createStoneLibrary(renderer, { preferCompressed, useEnvironment, shaderStudy = 'reference' }) {
  const textures = new Map();
  const materials = new Map();
  const environment = new Map();
  let ktxLoader;
  const canCompress = preferCompressed && [
    'WEBGL_compressed_texture_astc', 'EXT_texture_compression_bptc',
    'WEBGL_compressed_texture_etc', 'WEBGL_compressed_texture_s3tc',
  ].some(extension => renderer.extensions.has(extension));

  async function compressedLoader() {
    ktxLoader ??= Promise.all([
      import('three/addons/loaders/KTX2Loader.js'),
      import('three/addons/libs/basis/basis_transcoder.js?url'),
      import('three/addons/libs/basis/basis_transcoder.wasm?url'),
    ]).then(([{ KTX2Loader }, js, wasm]) => {
      const manager = new THREE.LoadingManager();
      manager.setURLModifier(url => url.endsWith('basis_transcoder.js') ? js.default
        : url.endsWith('basis_transcoder.wasm') ? wasm.default : url);
      return new KTX2Loader(manager).detectSupport(renderer).setWorkerLimit(2);
    });
    return ktxLoader;
  }

  function loadTexture(stem, colorSpace) {
    return remember(textures, stem, async () => {
      const compressed = asset(`${stem}.ktx2`);
      let texture;
      if (canCompress && compressed) {
        try {
          texture = await (await compressedLoader()).loadAsync(compressed);
        } catch {
          // WebP uses the same maps when transcoding is unavailable.
        }
      }
      texture ??= await new THREE.TextureLoader().loadAsync(asset(`${stem}.webp`));
      texture.flipY = false;
      texture.colorSpace = colorSpace;
      texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
      texture.minFilter = THREE.LinearMipmapLinearFilter;
      texture.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
      texture.needsUpdate = true;
      return texture;
    });
  }

  function daylight() {
    return remember(environment, 'daylight', async () => {
      const { HDRLoader } = await import('three/addons/loaders/HDRLoader.js');
      const hdri = await new HDRLoader().loadAsync(asset('daylight.hdr'));
      const pmrem = new THREE.PMREMGenerator(renderer);
      try {
        return pmrem.fromEquirectangular(hdri);
      } finally {
        hdri.dispose();
        pmrem.dispose();
      }
    });
  }

  return {
    get(id) {
      if (!Object.hasOwn(stonePresets, id) || id === 'clay') throw new Error('Unknown stone preset.');
      return remember(materials, id, async () => {
        const preset = stonePresets[id];
        const [albedo, surface, sky] = await Promise.all([
          loadTexture(`${id}-albedo`, THREE.SRGBColorSpace),
          loadTexture(`${preset.surface}-surface`, THREE.NoColorSpace),
          useEnvironment ? daylight() : null,
        ]);
        return {
          smooth: materialFor(preset, albedo, surface, false, shaderStudy),
          flat: materialFor(preset, albedo, surface, true, shaderStudy),
          environment: sky?.texture,
          sky: preset.sky,
          maps: [albedo, surface],
        };
      });
    },
  };
}
