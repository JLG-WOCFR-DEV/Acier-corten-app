import type {Plugin} from 'vite';
import {readFileSync} from 'node:fs';
import {compactCatalog, validateCatalog} from './src/motifCatalog.ts';

/** Checks the motif catalogue while building and ships only what the interface reads (see `expandCatalog`). */
export function motifCatalogPlugin(): Plugin {
  return {
    name: 'acier-motif-catalog',
    enforce: 'pre',
    load(id) {
      if (!/[\\/]data[\\/]motifs[\\/]catalog\.json$/.test(id)) return null;
      return JSON.stringify(compactCatalog(validateCatalog(JSON.parse(readFileSync(id, 'utf8')))));
    },
  };
}

const THREE = /[\\/]node_modules[\\/]three[\\/](?:build|examples)[\\/]/;
// Top-level `KeyframeTrack.prototype.x = …;` and `PropertyBinding.x = …;`: the bundler keeps them, and with them the
// whole animation system, although nothing imports it.
const ANIMATION =
  /^(?:\w*KeyframeTrack|PropertyBinding)\.(?:prototype\.)?\w+ = (?:[^\n]*;|[^\n]*\n(?:[\t ][^\n]*\n|\n)*\S[^\n]*;)$/gm;

export function trimThree(code: string) {
  // Shader sources are template strings: their indentation reaches the bundle, GLSL ignores it.
  return code.replace(/\r\n/g, '\n').replace(ANIMATION, '').replace(/\n[\t ]+/g, '\n');
}

/** Leaves out of the build what three keeps without use. The build stops if the animation system becomes used. */
export function threePlugin(): Plugin {
  return {
    name: 'acier-trim-three',
    apply: 'build',
    transform(code, id) {
      if (!THREE.test(id)) return null;
      return {code: trimThree(code), map: null};
    },
    generateBundle(_, bundle) {
      for (const chunk of Object.values(bundle)) {
        if (chunk.type !== 'chunk') continue;
        for (const [id, module] of Object.entries(chunk.modules)) {
          if (!THREE.test(id)) continue;
          const used = module.renderedExports.filter((name) => /^(?:\w*KeyframeTrack|Animation\w+|PropertyBinding)$/.test(name));
          if (used.length)
            this.error(`three : ${used.join(', ')} est utilisé. Retirez ANIMATION de bundlePlugins.ts avant de livrer.`);
        }
      }
    },
  };
}
