import { createScanComposer, type ScanRequest } from './scans.ts';

// Prepares and composes the scanned finishes away from the page: about 0.3 s per Corten stage.
const compose = createScanComposer();
self.onmessage = (event: MessageEvent<ScanRequest>) => {
  const reply = compose(event.data);
  self.postMessage(
    reply,
    reply.maps ? { transfer: [reply.maps.color.buffer, reply.maps.orm.buffer, reply.maps.normal.buffer] } : {},
  );
};
