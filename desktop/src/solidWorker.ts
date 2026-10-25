import { tiledSolidBuffers, unpackSolidInput, type PackedSolidInput } from './tiledSolid.ts';

// Builds the plate solid away from the page, so dense motifs never freeze the interface.
self.onmessage = (event: MessageEvent<{ id: number; input: PackedSolidInput }>) => {
  const { id, input } = event.data;
  try {
    const buffers = tiledSolidBuffers(unpackSolidInput(input));
    self.postMessage(
      { id, buffers },
      { transfer: [buffers.positions.buffer, buffers.normals.buffer, buffers.index.buffer] },
    );
  } catch (error) {
    self.postMessage({ id, error: error instanceof Error ? error.message : String(error) });
  }
};
